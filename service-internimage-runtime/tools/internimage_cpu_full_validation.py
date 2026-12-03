"""One-shot, non-production InternImage-T CPU validation with real V1 weights.

Only this process redirects the trusted model's DCNv3 lookup to the existing
Python implementation. No CUDA operator, Model Definition, or checkpoint is
changed. The script prints one JSON record and returns nonzero on a block or
failure. It never writes an image unless --visualization is explicitly given.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import threading
import time
import types
from collections import OrderedDict
from pathlib import Path
from typing import Any


RUNTIME_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNTIME_ROOT))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _signatures(state: OrderedDict[str, Any]) -> dict[str, str]:
    return {
        "stateDictKeyHash": _digest("\n".join(state)),
        "shapeSignature": _digest(
            "\n".join(f"{key}:{tuple(tensor.shape)}" for key, tensor in state.items())
        ),
        "dtypeSignature": _digest(
            "\n".join(f"{key}:{tensor.dtype}" for key, tensor in state.items())
        ),
    }


def _rss_bytes() -> int | None:
    try:
        import psutil

        return psutil.Process(os.getpid()).memory_info().rss
    except ImportError:
        return None


class _RssSampler:
    def __init__(self) -> None:
        self.peak = _rss_bytes()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        while not self._stop.wait(0.05):
            current = _rss_bytes()
            if current is not None:
                self.peak = max(self.peak or 0, current)

    def __enter__(self) -> "_RssSampler":
        if self.peak is not None:
            self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1)
        current = _rss_bytes()
        if current is not None:
            self.peak = max(self.peak or 0, current)


def _error(exc: BaseException) -> dict[str, str]:
    return {
        "errorType": type(exc).__name__,
        "error": str(exc).splitlines()[0][:500],
    }


def _dependency_status() -> dict[str, Any]:
    packages = {
        "torch": "torch",
        "torchvision": "torchvision",
        "mmcv": "mmcv-full",
        "mmseg": "mmsegmentation",
        "timm": "timm",
        "cv2": "opencv-python-headless",
        "numpy": "numpy",
        "PIL": "Pillow",
        "psutil": "psutil",
    }
    available = {}
    for module_name, dist_name in packages.items():
        found = importlib.util.find_spec(module_name) is not None
        version = None
        if found:
            try:
                version = importlib.metadata.version(dist_name)
            except importlib.metadata.PackageNotFoundError:
                pass
        available[module_name] = {"available": found, "version": version}
    return available


def _select_python_dcnv3() -> None:
    # ops_dcnv3.functions imports the native extension at module import time.
    # Guard its name inside this process, then bind the existing Python module
    # class to the unchanged trusted `core_op: DCNv3` lookup.
    native_guard = types.ModuleType("DCNv3")

    def forbidden(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("Native DCNv3 was called during the CPU experiment")

    native_guard.dcnv3_forward = forbidden
    native_guard.dcnv3_backward = forbidden
    sys.modules["DCNv3"] = native_guard
    module_exports = importlib.import_module("ops_dcnv3.modules")

    class CPUCompatibleDCNv3(module_exports.DCNv3_pytorch):
        # The trusted InternImage source passes this unused, false-only flag
        # to both operator implementations. Keep the Python implementation's
        # parameters and forward calculation unchanged.
        def __init__(self, *args: Any, use_dcn_v4_op: bool = False, **kwargs: Any) -> None:
            if use_dcn_v4_op:
                raise ValueError("DCNv4 is outside the trusted CPU experiment")
            super().__init__(*args, **kwargs)

    module_exports.DCNv3 = CPUCompatibleDCNv3


def _import_required_mmseg_modules() -> None:
    """Load real MMSeg modules used by this template, avoiding eager FocalLoss.

    MMSeg 0.27's package initializers register every model/loss. FocalLoss
    imports mmcv.ops at module import time, which requires mmcv._ext even
    though the trusted model uses only CrossEntropyLoss. Package namespaces
    here point to the installed MMSeg source; no operator is emulated.
    """
    mmseg = importlib.import_module("mmseg")
    model_root = Path(mmseg.__file__).resolve().parent / "models"
    for name, path in (
        ("mmseg.models", model_root),
        ("mmseg.models.backbones", model_root / "backbones"),
        ("mmseg.models.decode_heads", model_root / "decode_heads"),
        ("mmseg.models.losses", model_root / "losses"),
        ("mmseg.models.segmentors", model_root / "segmentors"),
    ):
        if not path.is_dir() or name in sys.modules:
            raise RuntimeError(f"MMSeg package layout differs from the pinned experiment: {name}")
        namespace = types.ModuleType(name)
        namespace.__path__ = [str(path)]
        namespace.__package__ = name
        sys.modules[name] = namespace
        parent, _, child = name.rpartition(".")
        setattr(sys.modules[parent], child, namespace)

    importlib.import_module("mmseg.models.builder")
    accuracy_module = importlib.import_module("mmseg.models.losses.accuracy")
    sys.modules["mmseg.models.losses"].accuracy = accuracy_module.accuracy
    for name in (
        "mmseg.models.losses.cross_entropy_loss",
        "mmseg.models.decode_heads.fcn_head",
        "mmseg.models.decode_heads.uper_head",
        "mmseg.models.segmentors.encoder_decoder",
    ):
        importlib.import_module(name)


def _load_inputs(args: argparse.Namespace, report: dict[str, Any]):
    import cv2
    import numpy as np
    import torch
    from PIL import Image

    from app.model_template import EXPECTED_ELEMENT_COUNT, EXPECTED_TENSOR_COUNT, TRUSTED_ARCHITECTURE

    definition = json.loads(args.definition.read_text(encoding="utf-8"))
    architecture = definition.get("definitionPayload", {}).get("architecture")
    if architecture != TRUSTED_ARCHITECTURE:
        raise ValueError("Model Definition differs from the trusted InternImage-T + UPerNet template")
    if definition.get("classOrder") != ["background", "healthy_wheat", "lodged_wheat"]:
        raise ValueError("Definition does not declare the trusted three-class order")
    preprocessing = definition["definitionPayload"]["preprocessing"]
    if preprocessing.get("imageSize") != [480, 480] or definition.get("classCount") != 3:
        raise ValueError("Definition does not declare three-class 480x480 inference")
    if _digest(json.dumps(architecture, ensure_ascii=False, sort_keys=True, separators=(",", ":"))) != definition.get("architectureSignature"):
        raise ValueError("Definition architecture SHA-256 is inconsistent")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    reference = manifest.get("modelDefinition", {})
    if (reference.get("definitionId"), reference.get("definitionSha256")) != (
        definition.get("definitionId"), definition.get("definitionSha256")
    ) or manifest.get("architectureSignature") != definition.get("architectureSignature"):
        raise ValueError("Checkpoint manifest does not refer to the trusted Definition")
    if args.weights.name != "global_weights.pt" or manifest.get("weights", {}).get("wrapperKey") != "state_dict":
        raise ValueError("Checkpoint is not the declared V1 Global Weights package")
    actual_sha = _sha256(args.weights)
    expected_weights = manifest["weights"]
    if actual_sha.lower() != expected_weights.get("sha256", "").lower() or args.weights.stat().st_size != expected_weights.get("sizeBytes"):
        raise ValueError("Checkpoint bytes do not match the V1 manifest")
    payload = torch.load(args.weights, map_location="cpu", weights_only=True)
    if not isinstance(payload, dict) or set(payload) != {"state_dict"}:
        raise TypeError("Checkpoint must contain only the state_dict wrapper")
    state = payload["state_dict"]
    if not isinstance(state, OrderedDict):
        raise TypeError("Checkpoint state_dict must be an OrderedDict")
    if any(not isinstance(key, str) or not isinstance(value, torch.Tensor) for key, value in state.items()):
        raise TypeError("Checkpoint state_dict contains a non-Tensor entry")
    elements = sum(tensor.numel() for tensor in state.values())
    dtype_counts: dict[str, int] = {}
    for tensor in state.values():
        dtype = str(tensor.dtype).removeprefix("torch.")
        dtype_counts[dtype] = dtype_counts.get(dtype, 0) + 1
        if tensor.is_floating_point() and not torch.isfinite(tensor).all().item():
            raise ValueError("Checkpoint contains a nonfinite Tensor")
    expected_state = manifest.get("state", {})
    signatures = _signatures(state)
    if (
        len(state) != EXPECTED_TENSOR_COUNT
        or elements != EXPECTED_ELEMENT_COUNT
        or len(state) != expected_state.get("keyCount")
        or len(state) != expected_state.get("tensorCount")
        or elements != expected_state.get("elementCount")
        or dtype_counts != expected_state.get("dtypeCounts")
        or signatures != {key: expected_state.get(key) for key in signatures}
    ):
        raise ValueError("Checkpoint state contract differs from the manifest/template")
    report["checkpoint"] = {
        "status": "passed_manifest_check",
        "sha256": actual_sha,
        "bytes": args.weights.stat().st_size,
        "tensorCount": len(state),
        "elementCount": elements,
        "dtypeCounts": dtype_counts,
        "signatures": signatures,
        "rssAfterLoadBytes": _rss_bytes(),
    }

    image = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("Real image could not be decoded as a three-channel image")
    if not (0 < image.shape[0] <= 4096 and 0 < image.shape[1] <= 4096):
        raise ValueError("Real image dimensions exceed the trusted dataset limit")
    report["image"] = {"status": "passed_decode", "shapeHwc": list(image.shape), "bytes": args.image.stat().st_size}

    mask = None
    if args.mask:
        with Image.open(args.mask) as mask_image:
            if mask_image.format != "PNG" or mask_image.mode not in {"P", "L"}:
                raise ValueError("Ground-truth mask must be indexed or grayscale PNG")
            mask = np.asarray(mask_image)
        if mask.shape != image.shape[:2] or mask.dtype != np.uint8:
            raise ValueError("Ground-truth mask shape/dtype differs from the real image")
        allowed = (mask == 255) | (mask < 3)
        if not bool(np.all(allowed)):
            raise ValueError("Ground-truth mask contains labels outside {0,1,2,255}")
        labels, counts = np.unique(mask, return_counts=True)
        report["groundTruth"] = {
            "status": "passed_decode",
            "shapeHw": list(mask.shape),
            "labelCounts": {str(int(label)): int(count) for label, count in zip(labels, counts)},
        }
    return definition, state, image, mask


def _preprocess_cpu(image: Any, definition: dict[str, Any]):
    import cv2
    import numpy as np
    import torch

    config = definition["definitionPayload"]["preprocessing"]
    width, height = config["imageSize"]
    resized = cv2.resize(image, (width, height), interpolation=cv2.INTER_LINEAR)
    if config["normalization"]["toRgb"]:
        resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    mean = np.asarray(config["normalization"]["mean"], dtype=np.float32)
    std = np.asarray(config["normalization"]["std"], dtype=np.float32)
    normalized = (resized.astype(np.float32) - mean) / std
    tensor = torch.from_numpy(normalized.transpose(2, 0, 1).copy()).unsqueeze(0).to("cpu")
    metadata = {
        "filename": "",
        "ori_filename": "",
        "ori_shape": image.shape,
        "img_shape": (height, width, 3),
        "pad_shape": (height, width, 3),
        "scale_factor": np.asarray(
            [width / image.shape[1], height / image.shape[0]] * 2, dtype=np.float32
        ),
        "flip": False,
        "flip_direction": None,
        "img_norm_cfg": {"mean": mean, "std": std, "to_rgb": config["normalization"]["toRgb"]},
    }
    if not torch.isfinite(tensor).all().item():
        raise ValueError("Preprocessed real image contains nonfinite values")
    return tensor, [metadata]


def _run_forward(model: Any, definition: dict[str, Any], image: Any, mask: Any, args: argparse.Namespace, report: dict[str, Any]):
    import cv2
    import numpy as np
    import torch

    tensor, metadata = _preprocess_cpu(image, definition)
    logits: dict[str, Any] = {}

    def inspect_logits(output: Any) -> None:
        if not isinstance(output, torch.Tensor):
            raise TypeError("Decode head did not produce a Tensor")
        logits["shapeNchw"] = list(output.shape)
        finite = torch.isfinite(output)
        logits["finite"] = bool(finite.all().item())
        logits["nanCount"] = int(torch.isnan(output).sum().item())
        logits["positiveInfCount"] = int(torch.isposinf(output).sum().item())
        logits["negativeInfCount"] = int(torch.isneginf(output).sum().item())

    # MMSeg 0.27 calls decode_head.forward_test() directly rather than
    # decode_head(...), so a torch module forward hook would never fire.
    original_forward_test = model.decode_head.forward_test

    def observed_forward_test(*call_args: Any, **call_kwargs: Any):
        output = original_forward_test(*call_args, **call_kwargs)
        inspect_logits(output)
        return output

    model.decode_head.forward_test = observed_forward_test
    rss_before = _rss_bytes()
    started = time.perf_counter()
    try:
        with _RssSampler() as rss_sampler, torch.inference_mode():
            output = model.simple_test(tensor, metadata, rescale=True)
    finally:
        model.decode_head.forward_test = original_forward_test
    elapsed_ms = (time.perf_counter() - started) * 1000
    rss_after = _rss_bytes()
    report["forward"] = {
        "status": "checking_output",
        "inputShapeNchw": list(tensor.shape),
        "rawLogits": logits,
        "elapsedMsIncludingChecks": round(elapsed_ms, 3),
        "rssBeforeBytes": rss_before,
        "rssAfterBytes": rss_after,
        "rssPeakSampledBytes": rss_sampler.peak,
    }
    if not isinstance(output, list) or len(output) != 1:
        raise TypeError("simple_test did not return one segmentation map")
    prediction = np.asarray(output[0])
    report["forward"]["maskShapeHw"] = list(prediction.shape)
    report["forward"]["maskDtype"] = str(prediction.dtype)
    if prediction.ndim != 2 or not np.issubdtype(prediction.dtype, np.integer):
        raise TypeError("Segmentation result is not an integer label map")
    if prediction.shape != image.shape[:2]:
        raise ValueError("Segmentation result does not match original image size")
    labels, counts = np.unique(prediction, return_counts=True)
    report["forward"]["labelCounts"] = {
        str(int(label)): int(count) for label, count in zip(labels, counts)
    }
    if logits.get("finite") is not True or logits.get("shapeNchw", [None, None])[1] != 3:
        raise ValueError("Decode logits are nonfinite or do not have three classes")
    if any(int(label) not in {0, 1, 2} for label in labels):
        raise ValueError("Segmentation result contains an unknown class")
    report["forward"]["status"] = "passed_technical_checks"

    if mask is not None:
        from app.segmentation_metrics import ConfusionMetrics

        metrics = ConfusionMetrics(definition["classOrder"], definition["ignoreIndex"])
        metrics.add(prediction, mask)
        report["segmentationMetrics"] = metrics.result()
        valid_gt = set(int(value) for value in np.unique(mask[mask != 255]))
        report["semanticReviewRequired"] = len(valid_gt) > 1 and len(labels) == 1

    if args.visualization:
        destination = args.visualization
        if destination.exists() or not destination.parent.is_dir():
            raise ValueError("Visualization target must be new and its parent must already exist")
        if destination.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Visualization target must be PNG or JPEG")
        palette = np.asarray([[0, 0, 0], [48, 180, 72], [44, 95, 220]], dtype=np.uint8)
        overlay = cv2.addWeighted(image, 0.6, palette[prediction.astype(np.int64)], 0.4, 0)
        encoded_ok, encoded = cv2.imencode(destination.suffix.lower(), overlay)
        if not encoded_ok:
            raise OSError("Visualization could not be encoded")
        with destination.open("xb") as stream:
            stream.write(encoded.tobytes())
        report["visualizationPath"] = str(destination)
    return prediction


def run(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    report: dict[str, Any] = {
        "status": "not_run",
        "mode": "TRUSTED_INTERNIMAGE_T_UPERNET_CPU_ONLY",
        "python": sys.version.split()[0],
        "paths": {
            "definition": str(args.definition),
            "weights": str(args.weights),
            "manifest": str(args.manifest),
            "image": str(args.image),
            "mask": str(args.mask) if args.mask else None,
        },
        "dependencies": _dependency_status(),
        "checkpoint": {"status": "not_run"},
        "image": {"status": "not_run"},
        "modelBuild": {"status": "not_run"},
        "strictLoad": {
            "status": "not_run", "missingKeys": None, "unexpectedKeys": None,
            "shapeMismatches": None, "dtypeMismatches": None,
        },
        "forward": {"status": "not_run"},
    }
    try:
        import torch

        report["torch"] = torch.__version__
        report["torchCudaBuild"] = torch.version.cuda
        args.definition = args.definition.resolve(strict=True)
        args.weights = args.weights.resolve(strict=True)
        args.manifest = args.manifest.resolve(strict=True)
        args.image = args.image.resolve(strict=True)
        if args.mask:
            args.mask = args.mask.resolve(strict=True)
        definition, state, image, mask = _load_inputs(args, report)
    except Exception as exc:
        report["status"] = "FAILED_INPUT_PREFLIGHT"
        report["inputError"] = _error(exc)
        return report, 1

    missing = [
        name for name in ("torchvision", "mmcv", "mmseg", "timm")
        if not report["dependencies"][name]["available"]
    ]
    report["missingModelDependencies"] = missing
    try:
        _import_required_mmseg_modules()
        _select_python_dcnv3()
        from app.model_template import build_model

        started = time.perf_counter()
        model = build_model(definition)
        report["modelBuild"] = {
            "status": "passed", "elapsedMs": round((time.perf_counter() - started) * 1000, 3),
            "rssAfterBuildBytes": _rss_bytes(), "operator": "DCNv3_pytorch",
        }
    except Exception as exc:
        report["status"] = "BLOCKED_DEPENDENCIES" if missing else "FAILED_MODEL_BUILD"
        report["modelBuild"] = {"status": "blocked" if missing else "failed", **_error(exc)}
        return report, 2 if missing else 1

    try:
        expected = model.state_dict()
        missing_keys = [key for key in expected if key not in state]
        unexpected_keys = [key for key in state if key not in expected]
        shape_mismatches = [
            {"key": key, "expected": list(expected[key].shape), "actual": list(state[key].shape)}
            for key in expected.keys() & state.keys() if expected[key].shape != state[key].shape
        ]
        dtype_mismatches = [
            {"key": key, "expected": str(expected[key].dtype), "actual": str(state[key].dtype)}
            for key in expected.keys() & state.keys() if expected[key].dtype != state[key].dtype
        ]
        report["strictLoad"].update({
            "missingKeys": missing_keys,
            "unexpectedKeys": unexpected_keys,
            "shapeMismatches": shape_mismatches,
            "dtypeMismatches": dtype_mismatches,
            "modelTensorCount": len(expected),
            "keyOrderMatches": list(expected) == list(state),
        })
        if missing_keys or unexpected_keys or shape_mismatches or dtype_mismatches or list(expected) != list(state):
            raise ValueError("Full-model key, order, shape or dtype contract differs from real checkpoint")
        incompatible = model.load_state_dict(state, strict=True)
        report["strictLoad"].update({
            "missingKeys": list(incompatible.missing_keys),
            "unexpectedKeys": list(incompatible.unexpected_keys),
        })
        if incompatible.missing_keys or incompatible.unexpected_keys:
            raise ValueError("strict=True returned missing or unexpected keys")
        model = model.eval().to("cpu")
        report["strictLoad"]["status"] = "passed"
        report["strictLoad"]["rssAfterLoadBytes"] = _rss_bytes()
        del state
    except Exception as exc:
        report["status"] = "FAILED_STRICT_LOAD"
        report["strictLoad"].update({"status": "failed", **_error(exc)})
        return report, 1

    try:
        _run_forward(model, definition, image, mask, args, report)
    except Exception as exc:
        report["status"] = "FAILED_FORWARD_OR_OUTPUT"
        report["forward"].update({"status": "failed", **_error(exc)})
        return report, 1
    report["status"] = "TECHNICAL_PASS_REVIEW_METRICS"
    return report, 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--mask", type=Path, help="Matching real single-channel ground-truth PNG")
    parser.add_argument("--visualization", type=Path, help="Optional new PNG/JPEG overlay path")
    args = parser.parse_args()
    result, exit_code = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
