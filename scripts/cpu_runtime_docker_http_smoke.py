"""Host-side, real HTTP smoke for the two existing CPU Runtime services.

Run `check`, then `prepare`, then `yolo` and `internimage` after the user
starts the isolated Docker Compose project. This script never changes the
source weights or datasets and writes only below .runtime/cpu-runtime-smoke.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STORAGE = ROOT / ".runtime/local-server/storage"
SMOKE = ROOT / ".runtime/cpu-runtime-smoke"
CONTAINER_STORAGE = "/opt/workflow-platform/storage"
YOLO_WEIGHT_REL = "federated-models/WF202610171415185284/weights-v1/08b35036-b6b1-4d67-85d5-6d4b6c206459/global_weights.pt"
INTERN_WEIGHT_REL = "federated-models/WF202610171643544445/weights-v1/5ea1d870-a55f-4d7f-b161-fbf37cdfba9c/global_weights.pt"
YOLO_IMAGE_REL = "datasets/DA202604241511169110/content/sheep_dataset_a/DJI_0005_0131_jpg.rf.7270dee8df0a70891a79ad72be67846c.jpg"
INTERN_DATASET_REL = "datasets/DA202610161714494372/content"
DEFINITIONS = {
    "yolo": ROOT / "service-python/app/model_definitions/YOLOV8N_SHEEP_V1.json",
    "internimage": ROOT / "service-python/app/model_definitions/INTERNIMAGE_T_UPERNET_WHEAT_V1.json",
}
WEIGHTS = {"yolo": YOLO_WEIGHT_REL, "internimage": INTERN_WEIGHT_REL}
PROFILES = {"yolo": "YOLO_RUNTIME_V1", "internimage": "INTERNIMAGE_RUNTIME_V1"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest_for(runtime: str) -> dict:
    return json.loads((STORAGE / WEIGHTS[runtime]).with_name("aggregation-manifest.json").read_text(encoding="utf-8"))


def check() -> None:
    required = [STORAGE / YOLO_IMAGE_REL, STORAGE / INTERN_DATASET_REL / "images",
                STORAGE / INTERN_DATASET_REL / "masks", *DEFINITIONS.values()]
    for runtime in WEIGHTS:
        required.extend([STORAGE / WEIGHTS[runtime], (STORAGE / WEIGHTS[runtime]).with_name("aggregation-manifest.json")])
    for path in required:
        if not path.exists() or path.is_symlink():
            raise RuntimeError(f"Required source is missing or linked: {path}")
    for runtime, rel in WEIGHTS.items():
        weight = STORAGE / rel
        manifest = manifest_for(runtime)
        actual = sha256(weight)
        if actual.lower() != manifest["weights"]["sha256"].lower():
            raise RuntimeError(f"{runtime} Global Weights SHA-256 differs from its Manifest")
        state = manifest["state"]
        if state["tensorCount"] < 1 or state["elementCount"] < 1:
            raise RuntimeError(f"{runtime} Manifest state contract is empty")
        print(f"{runtime}: weights={weight.stat().st_size} bytes, tensors={state['tensorCount']}, SHA-256 verified")
    yolo_images = [path for path in (STORAGE / YOLO_IMAGE_REL).parent.iterdir()
                   if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}]
    if len(yolo_images) != 1 or yolo_images[0].name != Path(YOLO_IMAGE_REL).name:
        raise RuntimeError("YOLO smoke dataset must contain only the selected image")
    images = sorted((STORAGE / INTERN_DATASET_REL / "images").iterdir())
    masks = sorted((STORAGE / INTERN_DATASET_REL / "masks").iterdir())
    if len(images) != 1 or len(masks) != 1 or images[0].stem != masks[0].stem:
        raise RuntimeError("InternImage smoke dataset must have exactly one matching image/mask pair")
    print("Model Definitions, YOLO source image, and one InternImage image/mask pair exist")


def prepare() -> None:
    check()
    (SMOKE / "results/yolo").mkdir(parents=True, exist_ok=True)
    (SMOKE / "results/internimage").mkdir(parents=True, exist_ok=True)
    print(f"Single-image YOLO dataset remains read-only: {(STORAGE / YOLO_IMAGE_REL).parent}")
    print(f"Test results directory: {SMOKE / 'results'}")


def request_json(base_url: str, path: str, payload: dict | None = None, timeout: int = 1800) -> dict:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        base_url + path, data=body,
        headers={"Content-Type": "application/json"} if body is not None else {},
        method="POST" if body is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status} from {path}")
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {path}: {detail}") from exc


def payload_for(runtime: str) -> dict:
    manifest = manifest_for(runtime)
    state = manifest["state"]
    dataset = (f"{CONTAINER_STORAGE}/{Path(YOLO_IMAGE_REL).parent.as_posix()}"
               if runtime == "yolo" else f"{CONTAINER_STORAGE}/{INTERN_DATASET_REL}")
    return {
        "workflowId": 1,
        "jobId": f"cpu-docker-smoke-{runtime}",
        "modelDefinition": json.loads(DEFINITIONS[runtime].read_text(encoding="utf-8")),
        "runtimeProfileId": PROFILES[runtime],
        "globalWeights": {
            "assetId": 1,
            "weightsPath": f"{CONTAINER_STORAGE}/{WEIGHTS[runtime]}",
            "expectedSha256": manifest["weights"]["sha256"],
            "expectedTensorCount": state["tensorCount"],
            "expectedElementCount": state["elementCount"],
            "expectedStateDictKeyHash": state["stateDictKeyHash"],
            "expectedShapeSignature": state["shapeSignature"],
            "expectedDtypeSignature": state["dtypeSignature"],
        },
        "datasetPath": dataset,
        "sampleOutputDirectory": f"{CONTAINER_STORAGE}/python/result-samples/cpu-docker-smoke-{runtime}",
        "algorithmType": "YOLOv8n" if runtime == "yolo" else "InternImage-T",
    }


def _memory_mib(raw: str) -> float | None:
    import re
    match = re.search(r"([\d.]+)\s*(B|KiB|MiB|GiB|TiB)", raw)
    if not match:
        return None
    return float(match.group(1)) * {"B": 1 / 1048576, "KiB": 1 / 1024,
                                    "MiB": 1, "GiB": 1024, "TiB": 1048576}[match.group(2)]


class MemorySampler:
    def __init__(self, container_id: str | None):
        self.container_id = container_id
        self.samples: list[float] = []
        self.error: str | None = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        while not self.stop.is_set():
            try:
                raw = subprocess.check_output(
                    ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", self.container_id],
                    text=True, timeout=10, stderr=subprocess.DEVNULL,
                ).strip()
                value = _memory_mib(raw)
                if value is not None:
                    self.samples.append(value)
            except (OSError, subprocess.SubprocessError) as exc:
                self.error = type(exc).__name__
                return
            self.stop.wait(1.0)

    def __enter__(self):
        if self.container_id:
            self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join(timeout=11)


def save_sample(runtime: str, result: dict, output: Path) -> dict:
    from PIL import Image

    samples = result["validationResult"]["sample_results"]
    if len(samples) != 1:
        raise RuntimeError(f"Expected exactly one {runtime} sample result, received {len(samples)}")
    sample = samples[0]
    if runtime == "yolo":
        encoded = sample["rendered_image_base64"]
        rendered = output / "annotated.jpg"
        rendered.write_bytes(base64.b64decode(encoded, validate=True))
        with Image.open(rendered) as image:
            image.verify()
        predictions = sample["predictions"]
        if not predictions:
            raise RuntimeError("YOLO returned no detection boxes for the selected real image")
        for item in predictions:
            if (item["label"] not in result["validationResult"]["per_class_results"]
                    or not math.isfinite(item["confidence"])
                    or not 0 <= item["confidence"] <= 1
                    or len(item["bbox"]) != 4):
                raise RuntimeError("YOLO produced an invalid detection")
        return {"detectionCount": len(predictions), "predictions": predictions,
                "sourceImage": str(STORAGE / YOLO_IMAGE_REL),
                "annotatedImage": str(rendered), "metricsFallback": result["metrics"]["fallback"]}
    mask = output / "prediction_mask.png"
    overlay = output / "overlay.jpg"
    mask.write_bytes(base64.b64decode(sample["prediction_mask_base64"], validate=True))
    overlay.write_bytes(base64.b64decode(sample["rendered_image_base64"], validate=True))
    with Image.open(mask) as image:
        image.load()
        mask_size = list(image.size)
        classes = sorted(set(image.getdata()))
    with Image.open(overlay) as image:
        image.verify()
    if not set(classes).issubset({0, 1, 2}):
        raise RuntimeError(f"InternImage mask contains unexpected classes: {classes}")
    return {"maskShape": mask_size, "maskClassesPresent": classes,
            "sourceImage": str(next((STORAGE / INTERN_DATASET_REL / "images").iterdir())),
            "groundTruthMask": str(next((STORAGE / INTERN_DATASET_REL / "masks").iterdir())),
            "predictionMask": str(mask), "overlay": str(overlay)}


def validate(runtime: str, port: int, container_id: str | None) -> None:
    check()
    base_url = f"http://127.0.0.1:{port}"
    health = request_json(base_url, "/internal/runtime/health", timeout=20)
    if (health.get("runtimeReady") is not True or health.get("runtimeDevice") != "cpu"
            or health.get("runtimeProfileId") != PROFILES[runtime]):
        raise RuntimeError(f"{runtime} Runtime is not CPU ready: {health.get('errors')}")
    payload = payload_for(runtime)
    definition = request_json(base_url, "/internal/model-definitions/check", {
        "modelDefinition": payload["modelDefinition"], "runtimeProfileId": PROFILES[runtime]
    }, timeout=120)
    if definition.get("available") is not True:
        raise RuntimeError(f"{runtime} Model Definition check failed: {definition.get('reasonCode')}")
    run_id = time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 1_000_000_000:09d}"
    output = SMOKE / "results" / runtime / run_id
    output.mkdir(parents=True, exist_ok=False)
    with MemorySampler(container_id) as memory:
        started = time.perf_counter()
        result = request_json(base_url, "/internal/runtime/validate-weights-v1", payload)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
    if (result.get("passed") is not True or result.get("reasonCode") != "WEIGHTS_VALIDATION_COMPLETED"
            or result.get("reconstruction", {}).get("strictLoad") is not True
            or result.get("validationEvidence", {}).get("validationCompleted") is not True):
        raise RuntimeError(f"{runtime} formal validation did not complete successfully")
    if runtime == "internimage" and result["reconstruction"]["actualTensorCount"] != 728:
        raise RuntimeError("InternImage strict load returned an unexpected tensor count")
    if runtime == "internimage":
        metrics = result["metrics"]
        if (metrics.get("totalImages") != 1 or len(metrics.get("perClass", [])) != 3
                or not isinstance(metrics.get("mIoU"), (int, float))
                or not math.isfinite(metrics["mIoU"])):
            raise RuntimeError("InternImage did not return finite three-class segmentation metrics")
    sample_summary = save_sample(runtime, result, output)
    summary = {
        "runtime": runtime, "resultDirectory": str(output),
        "healthDevice": health["runtimeDevice"],
        "strictLoad": result["reconstruction"]["strictLoad"],
        "tensorCount": result["validationEvidence"]["tensorCount"],
        "httpValidationElapsedMs": elapsed_ms,
        "containerMemorySampleMaxMiB": max(memory.samples) if memory.samples else None,
        "containerMemorySamples": len(memory.samples),
        "containerMemorySamplingError": memory.error,
        "metrics": result["metrics"], "sample": sample_summary,
    }
    (output / "response.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "prepare", "yolo", "internimage"])
    parser.add_argument("--port", type=int)
    parser.add_argument("--container-id", help="Optional running container ID for Docker memory sampling")
    args = parser.parse_args()
    if args.action == "check":
        check()
    elif args.action == "prepare":
        prepare()
    else:
        validate(args.action, args.port or (18010 if args.action == "yolo" else 18020), args.container_id)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        print(f"CPU Runtime HTTP smoke failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
