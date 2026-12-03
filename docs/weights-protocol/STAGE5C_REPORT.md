# Stage 5C Report: InternImage Ground-Truth Validation

## Scope And Readiness

Code/config readiness: **PASS**. Real Docker validation of workflow 38 / global asset 80: **PENDING USER CERTIFICATION**. Stage 5C FINAL: **PENDING**. Stage 5D is not implemented. No SQL or Docker build/run was executed by Codex.

Stage 5A architecture-only readiness and Stage 5B upload/FedAvg are established baselines. Stage 5C adds workflow validation only; it does not alter the generic FedAvg algorithm, weights protocol, standalone validation, or Legacy checkpoint validation.

## Stage 4 Validation Audit

- Java `WorkflowServiceImpl.startPythonJob` owns permissions, workflow/dataset binding, job creation, and existing callback/status lifecycle. `WorkflowWeightsValidationPreparationService` reloads `workflow.model_definition_id` and `workflow.federated_model_asset_id`, requires an enabled/available trusted Definition and a READY/OK `FEDERATED_WEIGHTS_V1` formal asset, checks the managed path, four sidecars, SHA, identity, and state evidence. Stage 5C additionally checks the workflow ID in server-generated aggregation evidence.
- `service-python` owns asynchronous job execution, repeated Protocol v1 safe inspection, the runtime profile registry, result JSON, signed callback, and sample file materialization. The V1 dispatcher now selects a runtime client by trusted `runtimeProfileId`; it does not import either model family.
- Detection preprocessing, YOLO architecture build, strict load, inference, detection metrics and rendering stay in `service-yolo-runtime`. The existing YOLO result fields (`accuracy`, `map50`, precision, recall, boxes) remain unchanged.
- The previous detection-specific direct YOLO client call was the only V1 validation dispatch point needing generalization. No parallel Java/Python InternImage business pipeline was copied.

## Trusted Input And Reconstruction

Route: `workflow.id` -> `workflow.model_definition_id` -> trusted Definition -> `workflow.federated_model_asset_id` -> READY/OK `FEDERATED_WEIGHTS_V1` -> Java evidence/SHA checks -> service-python safe inspector -> `RuntimeClientRegistry[INTERNIMAGE_RUNTIME_V1]` -> `service-internimage-runtime`.

The client cannot choose a Definition, runtime profile, asset path, or dataset path for this job. Java supplies the bound, server-owned formal dataset asset; InternImage requires `taskType=SEMANTIC_SEGMENTATION`, `dataFormat=IMAGE_MASK_PAIRS`, owner match, READY/OK status. Runtime path checks confine weights to managed `federated-models`, dataset to managed `datasets`, and sample output to managed `python/result-samples`; symlinks and escapes are rejected.

Runtime rechecks the trusted Definition using Stage 5A's Definition check, including Definition SHA, architecture signature, runtime readiness/CUDA/DCNv3 and trusted template. It checks the weights SHA and loads only `{"state_dict": OrderedDict[str, Tensor]}` with `torch.load(path, map_location="cpu", weights_only=True)`. No unsafe fallback exists. Runtime enforces finite values, allowed dtype, key/count/shape/dtype signatures, and Protocol v1 default file/tensor/element/rank limits. It builds the exact InternImage-T + UPerNet from the trusted template, compares every ordered key, shape and dtype, then calls `load_state_dict(..., strict=True)`. Missing/unexpected keys must both be zero. It does not use a full, base, or pretrained checkpoint. The expected full state is 728 tensors / 58,963,958 elements; real asset 80 still requires Docker certification.

Runtime evidence contains `weightsOnly=true`, `checkpointUsed=false`, `baseCheckpointUsed=false`, `pretrainedUsed=false`, `constructionMode=TRUSTED_CONFIG_TEMPLATE`, `strictLoad=true`, expected/actual counts, missing/unexpected counts, trusted Definition IDs/SHA/signature, weights SHA, and `validationCompleted=true`. The service-python dispatcher verifies identity and reconstruction evidence before accepting the result.

## Dataset And Metrics

No directly deployable wheat GT dataset is checked into `workflow-platform`. The read-only lab handoff contains **10 real 500x500 image/mask pairs**, with aligned basenames and labels `{0,1,2,255}` at `D:\workspace\federated-weights-lab\internimage\handoff\data\images` and `...\annotations`. Manual certification may copy those files into a temporary package and import it through the SERVER dataset UI. Production runtime never reads the lab directory.

Formal dataset layout: `images/<stem>.jpg|jpeg|png|bmp|webp` plus `masks/<stem>.png`. Matching is exact by basename; duplicate/missing masks, symlinks, empty dataset, unreadable files, non-uint8/non-single-channel PNG masks, dimension mismatch, oversized images, and labels outside `{0,1,2,255}` fail closed. Maximum 1,000 images and 4,096 pixels per dimension. Dataset import recognizes this layout as `IMAGE_MASK_PAIRS` / `SEMANTIC_SEGMENTATION`; Runtime performs the definitive content checks.

Inference uses the trusted 480x480 test resize (`keep_ratio=False`), BGR-to-RGB, mean `[123.675,116.28,103.53]`, std `[58.395,57.12,57.375]`, eval mode and `torch.inference_mode()` on CUDA. MMSeg `simple_test(..., rescale=True)` restores the prediction to original image dimensions. The GT mask is **never resized**; metric calculation checks exact prediction/GT shape on the original grid. A single-process validation slot prevents concurrent 59M-parameter models; CUDA cache is released after the job.

The runtime accumulates an integer 3x3 confusion matrix only where GT != 255. `IoU_c = intersection / union`, `Acc_c = intersection / GT_count`, `mIoU` averages classes with nonzero union, `mAcc` averages classes with nonzero GT count, and `aAcc = correct / all valid GT pixels`. Undefined per-class values are JSON null and excluded from their mean, matching the lab's `np.nanmean` policy. All-ignore GT fails; inference-only data is **not** reported as real accuracy. For up to six samples, the runtime returns an overlay JPEG and a prediction-label PNG; service-python writes them under managed result samples. Metrics use integer labels, never rendered colors.

## Result, Callback, And UI

The existing async job and signed callback remain in place: ACCEPTED -> validation running -> COMPLETED/FAILED. The historical `TRAINING_RUNNING` status label is not newly introduced here. There is no fallback to Legacy checkpoint or YOLO validation. On success, service-python writes `<jobId>_result.json`, sends the existing callback and Java persists metrics JSON/result path. The JSON includes `schemaVersion`, job/workflow/datasetAsset IDs, `taskType`, `metricsMode`, segmentation `metrics` (`mIoU`, `mAcc`, `aAcc`, `perClass`), up to six `sampleResults`, `sourceSummary`, generation timestamp and `validationEvidence`. Definition/asset/SHA/reconstruction facts are in `validationEvidence`. No tensor payload is persisted there. This phase does not fabricate `accuracy` or map mIoU into `map50`.

Java's result view maps segmentation metrics separately from detection fields. The existing CLIENT/SERVER result component shows mIoU/mAcc/aAcc, per-class IoU/accuracy and sample overlay for segmentation, while detection metrics/boxes stay on the YOLO branch. `WEIGHTS_VALIDATION_V1_ENABLED` remains default false; no new InternImage-specific validation flag was added.

## Database And Compatibility

**DB schema change required: NO.** Existing `workflow`, `dataset_asset`, `model_asset`, workflow metrics JSON, and `result_file_path` can persist the task-aware result without stuffing segmentation metrics into fixed detection columns. No SQL was executed. Legacy Validation and YOLO Stage 4 remain on their existing routes. `service-python` gained no MMCV, MMSeg, timm, InternImage or DCNv3 dependency. `service-yolo-runtime` was not modified.

## Automated Verification

- InternImage Runtime focused: 11 passed; full: 41 passed (local test doubles for full-model execution). Synthetic metrics, ignore index, dataset/path rejection, safe wrapper/nonfinite, strict missing/extra/shape/dtype, SHA/evidence and sample output are covered. The actual 236MB asset and GPU run are manual certification items.
- service-python focused: 12 passed; full: 93 passed, 1 skipped, 3 subtests passed. The old `test_pressure.py` attempts localhost without a running service and emits thread warnings; no test failed.
- Java Stage 5C targeted (workflow routing, trusted asset evidence, result mapping): 16 passed. JDK 21 isolated full suite: 147 total, 0 failures, 0 errors, 2 skipped. A context-test startup cleanup query warned because no local DB was running, but suite passed.
- YOLO Runtime regression: 17 passed, 3 subtests passed.
- Frontend: 28/28 tests; `vue-tsc` and Vite production build passed. Vite reports only the existing large-chunk warning.
- Compose static config and `git diff --check`: see final verification run.

## Files Changed

Runtime: `service-internimage-runtime/app/{main.py,schemas.py,segmentation_metrics.py,weights_validation.py}`, `service-internimage-runtime/tests/test_weights_validation.py`.

Generic Python: `service-python/app/{api/jobs.py,core/config.py,models/request_models.py,services/internimage_runtime_client.py,services/result_service.py,services/weights_validation_v1_service.py,workers/task_runner.py}`, `service-python/tests/{test_weights_validation_v1.py,test_stage5c_result.py}`.

Java: `service-java/src/main/java/com/workflow/dto/python/PythonCreateJobRequest.java`, `dto/validation/{ValidationResultViewVO.java,SegmentationClassMetricVO.java}`, `service/impl/{AssetStorageService.java,DatasetAssetServiceImpl.java,ValidationResultServiceImpl.java,WorkflowServiceImpl.java,WorkflowWeightsValidationPreparationService.java}`, `src/test/java/com/workflow/service/impl/{WorkflowServiceImplStartPythonJobTest.java,WorkflowWeightsValidationPreparationServiceTest.java,ValidationResultServiceImplStage5CTest.java}`.

Frontend: `frontend-web/src/{api/validation.ts,components/ValidationResultCard.vue}`. Docs: this report and `STAGE5C_MANUAL_TEST.md`.

## Remaining Acceptance

Run the companion manual test with workflow 38 / asset 80 if its existing dataset binding and workflow status allow it; otherwise create a new Definition workflow. Confirm SHA `66aa3808a352983cc9bc295b26620e4e0a3a87b055df2cc842c0ee4e5a13185e`, runtime strict load, GT metrics, signed callback and both result pages. Only then may Stage 5C FINAL be marked PASS. Stage 5D UI/standalone polish is explicitly deferred.
