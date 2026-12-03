# Stage 5C InternImage Inference Failure Diagnostic

## Incident

The saved 2026-10-16 18:17 (China time) logs identify workflow `41`, asset `89`, job `c447729d806041b4b24eeb756ccbf6d2`, and the `INTERNIMAGE_RUNTIME_V1` validation endpoint. The trusted Definition check and segmentation dataset preflight both returned HTTP 200. The validation endpoint then returned HTTP 422 with the Runtime-owned reason code `INFERENCE_FAILED`; the signed failure callback was persisted by Java.

This is not a FastAPI request-schema 422: request-schema failures use FastAPI's validation-detail array, while the captured response carries the custom `detail.reasonCode` produced by `validate_weights()` catching `WeightsValidationError`. The Runtime log shows model construction, but the previous implementation logged only the reason code and did not retain an exception traceback.

## What The Old Code Proves

In the old `run_validation()` implementation, strict state loading and `.eval().cuda()` occurred before every branch that emitted `INFERENCE_FAILED`. Strict-load mismatches had the separate `STRICT_LOAD_FAILED` code, and dataset preflight had already passed. The response therefore proves the request passed those checks and reached a later inference/output/sample-encoding branch.

The old `INFERENCE_FAILED` code was shared by these branches:

- `model.simple_test(...)` raising any exception; its broad `except` discarded the traceback.
- A prediction result that was not a one-item list, or a prediction map whose dimensions did not match the original mask.
- Failed PNG or JPEG encoding for the sample artifacts.

Consequently, the captured evidence does **not** identify which branch failed or reveal the underlying exception. It does not prove CUDA OOM, a DCNv3 incompatibility, or an MMSeg API error. The later `nvidia-smi` snapshot and `OOMKilled=false` container state are not peak-memory evidence for the failed request.

## MMSeg API Audit

The current call is `model.simple_test(tensor, metadata, rescale=True)`. The trusted architecture is an MMSegmentation `EncoderDecoder` configured for whole-image inference. The pinned MMSegmentation 0.27.0 source declares `simple_test(self, img, img_meta, rescale=True)`, uses batched NCHW input and metadata entries including `img_shape`, `ori_shape`, and `flip`, rescales to `ori_shape`, and returns a list of NumPy label maps. The Runtime supplies these values and checks the returned map against the original GT dimensions. The failure was not a signature mismatch: the model builder had received a plain dictionary for `test_cfg`, while `EncoderDecoder.simple_test` reads `self.test_cfg.mode`. [Pinned MMSegmentation 0.27.0 EncoderDecoder source](https://raw.githubusercontent.com/open-mmlab/mmsegmentation/v0.27.0/mmseg/models/segmentors/encoder_decoder.py)

## Confirmed `test_cfg` Type Failure And Fix

`service-internimage-runtime/app/model_template.py` defined the trusted `MODEL_CONFIG["test_cfg"]` as a plain Python dictionary and passed the copied model config directly to `build_segmentor`. MMCV's `ConfigDict` conversion therefore never occurred at the application builder boundary; MMSegmentation retained the ordinary dictionary as `model.test_cfg`. This exactly matches the production traceback: `AttributeError: 'dict' object has no attribute 'mode'` at `EncoderDecoder.simple_test`.

The shared builder now reads `modelConfig` from the already-validated trusted Definition, verifies it is exactly the server's trusted template, converts only `test_cfg` to MMCV 1.6.2 `ConfigDict`, and verifies the constructed model retained attribute access plus the original mode and all mode parameters. Definition self-check, weights compatibility checking, and validation reconstruction all call this same builder. The trusted Definition currently selects `whole`; its mode and arguments are not replaced or defaulted. The inference call remains `simple_test(..., rescale=True)`, and third-party MMSegmentation code is unchanged.

## Changes

- Runtime phases now emit concise start/completion events with workflow ID, job ID, asset ID, runtime profile, and phase. Dataset sample logs use an index rather than a path.
- Unexpected exceptions in architecture rebuild, safe weights loading, strict loading, CUDA setup, preprocessing, forward, output decoding, metric calculation, and sample rendering now produce an internal `logger.exception()` traceback. The endpoint continues to return a safe reason code and fixed user-facing message; no request body, weight contents, credentials, or raw exception text is returned to the client.
- Runtime errors now distinguish `MODEL_REBUILD_FAILED`, `WEIGHTS_LOAD_FAILED`, `STRICT_LOAD_FAILED`, `CUDA_SETUP_FAILED`, `CUDA_OUT_OF_MEMORY`, `CUDA_INFERENCE_FAILED`, `MODEL_FORWARD_FAILED`, `INPUT_PREPROCESS_FAILED`, `OUTPUT_DECODE_FAILED`, `METRICS_FAILED`, and `SAMPLE_RENDER_FAILED` where the failing stage/type establishes that classification. Existing `INFERENCE_FAILED` remains mapped for compatibility.
- CUDA is synchronized immediately after each model forward so asynchronous kernel errors are attributed to `MODEL_FORWARD` instead of surfacing in later CPU-side handling.
- The `test_cfg` MMCV `ConfigDict` regression is covered with the current trusted Definition and a builder/EncoderDecoder contract fixture whose `simple_test` reads `.mode`. A real MMSegmentation + GPU smoke test is included as an opt-in test for the Runtime image.
- The Runtime Client maps these codes to safe Chinese messages and discards Runtime response text that could contain internal details.
- `torch.load(..., weights_only=True)` and `load_state_dict(..., strict=True)` remain unchanged. No base/pretrained checkpoint fallback was added.

## Verification

- `service-internimage-runtime/tests`: **54 passed, 1 skipped**, one existing pynvml deprecation warning. The skip is the opt-in real MMSegmentation/GPU inference smoke test; this Windows host does not have `mmcv` or `mmseg` installed.
- `service-python/tests/test_weights_validation_v1.py`: **15 passed**, one existing pynvml deprecation warning.
- `service-yolo-runtime/tests`: **17 passed**, three subtests passed, one existing pynvml deprecation warning.
- Python bytecode compilation and `git diff --check`: pass.
- Tests use fake models and mocked CUDA; they do not certify a physical GPU forward or the real 59M-parameter global weights.
- Docker, SQL, database updates, and real workflow retries were not run.

## Remaining Evidence

The `test_cfg` root cause is now confirmed and fixed in source. A real Runtime image rebuild and GPU retry are still required to certify the fix. Rebuild only `internimage-runtime`, then use the existing SERVER **重新验证** action once for workflow `41`. This reuses its formal global asset `89` and current dataset; do not upload weights or rerun FedAvg.

On a failed retry, inspect the InternImage Runtime log for the new `validation phase crashed` record and traceback, including `stage=MODEL_FORWARD`, `OUTPUT_DECODE`, `METRICS_COMPUTE`, or `SAMPLE_RENDER`. The client-facing callback remains limited to a safe reason code/message. On success, confirm strict-load evidence, `checkpointUsed=false`, `baseCheckpointUsed=false`, `pretrainedUsed=false`, GPU execution, real GT metrics, and the completed persisted result before declaring Stage 5C FINAL.

## Windows CMD Deployment And Retry

```bat
cd /d D:\workspace\workflow-platform
docker compose --env-file .env.local-server --profile model-runtime build --progress=plain internimage-runtime
docker compose --env-file .env.local-server --profile model-runtime up -d --no-deps internimage-runtime
docker compose --env-file .env.local-server --profile model-runtime exec internimage-runtime python -c "import json,urllib.request; d=json.load(urllib.request.urlopen('http://127.0.0.1:8020/internal/runtime/health',timeout=15)); print(json.dumps({k:d.get(k) for k in ['runtimeProfileId','runtimeReady','cudaAvailable','gpuName','dcnv3SelfCheckPassed','minimalForwardCheckPassed']})); raise SystemExit(0 if d.get('runtimeReady') is True else 1)"
docker compose --env-file .env.local-server --profile model-runtime up -d --no-deps service-python
docker compose --env-file .env.local-server --profile model-runtime exec service-python curl -fsS http://127.0.0.1:8000/internal/ping
docker compose --env-file .env.local-server --profile model-runtime logs --since=10m internimage-runtime service-python
```

After both health checks pass, open the SERVER workflow progress view for workflow `41` and invoke **重新验证** once. Do not repeat A/B uploads or aggregation. Then inspect the new job's Runtime log and callback/result page. A failed retry is now expected to include an internal phase and full traceback; retain those lines for the next root-cause fix.

**Status:** source fix and CPU-side regression tests are ready. The opt-in real MMSegmentation/GPU smoke test, deployment, workflow `41` retry, successful semantic metrics, and Stage 5C FINAL remain pending.
