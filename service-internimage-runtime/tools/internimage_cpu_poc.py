"""Bounded CPU-only DCNv3 compatibility probe for the trusted InternImage model.

This tool does not change the production operator selection or any checkpoint.
The native extension module is stubbed only so the CUDA class can be
constructed for state-dict comparison; invoking its forward intentionally
fails. The Python implementation is exercised with a tiny CPU input.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
import time
import types
from collections import OrderedDict
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _signatures(state: OrderedDict[str, Any]) -> dict[str, str]:
    def digest(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    return {
        "stateDictKeyHash": digest("\n".join(state)),
        "shapeSignature": digest("\n".join(f"{key}:{tuple(value.shape)}" for key, value in state.items())),
        "dtypeSignature": digest("\n".join(f"{key}:{value.dtype}" for key, value in state.items())),
    }


def _import_dcnv3(runtime_root: Path):
    sys.path.insert(0, str(runtime_root))
    # The extension is deliberately unavailable in this CPU experiment. Keep
    # its import name resolvable, while ensuring accidental native execution
    # fails loudly rather than silently selecting another implementation.
    extension = types.ModuleType("DCNv3")

    def unavailable(*_args, **_kwargs):
        raise RuntimeError("Native DCNv3 extension must not execute in CPU PoC")

    extension.dcnv3_forward = unavailable
    extension.dcnv3_backward = unavailable
    sys.modules.setdefault("DCNv3", extension)
    return importlib.import_module("ops_dcnv3.modules.dcnv3")


def _inspect_checkpoint(weights_path: Path, manifest_path: Path | None) -> dict[str, Any]:
    import torch

    payload = torch.load(weights_path, map_location="cpu", weights_only=True)
    if not isinstance(payload, dict) or set(payload) != {"state_dict"}:
        raise ValueError("checkpoint wrapper does not match Protocol v1")
    state = payload["state_dict"]
    if not isinstance(state, OrderedDict):
        raise TypeError("checkpoint state_dict is not an OrderedDict")
    element_count = sum(tensor.numel() for tensor in state.values())
    dtype_counts: dict[str, int] = {}
    for tensor in state.values():
        dtype = str(tensor.dtype).removeprefix("torch.")
        dtype_counts[dtype] = dtype_counts.get(dtype, 0) + 1
    report: dict[str, Any] = {
        "path": str(weights_path),
        "bytes": weights_path.stat().st_size,
        "sha256": _sha256(weights_path),
        "keyCount": len(state),
        "tensorCount": len(state),
        "elementCount": element_count,
        "dtypeCounts": dtype_counts,
        "signatures": _signatures(state),
    }
    if manifest_path and manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = manifest.get("state", {})
        report["manifestContractMatches"] = (
            report["keyCount"] == expected.get("keyCount")
            and report["tensorCount"] == expected.get("tensorCount")
            and report["elementCount"] == expected.get("elementCount")
            and report["signatures"] == {
                "stateDictKeyHash": expected.get("stateDictKeyHash"),
                "shapeSignature": expected.get("shapeSignature"),
                "dtypeSignature": expected.get("dtypeSignature"),
            }
            and dtype_counts == expected.get("dtypeCounts")
        )
    return report


def run(args: argparse.Namespace) -> dict[str, Any]:
    import torch

    if torch.cuda.is_available():
        raise RuntimeError("This probe must be run in a no-CUDA environment")
    torch.set_num_threads(max(1, args.threads))
    dcnv3 = _import_dcnv3(args.runtime_root.resolve())
    stage_specs = ((64, 4), (128, 8), (256, 16), (512, 32))
    stages = []
    for channels, groups in stage_specs:
        native_module = dcnv3.DCNv3(channels=channels, group=groups).cpu().eval()
        python_module = dcnv3.DCNv3_pytorch(channels=channels, group=groups).cpu().eval()
        native_state = native_module.state_dict()
        python_state = python_module.state_dict()
        same_contract = list(native_state) == list(python_state) and all(
            native_state[key].shape == python_state[key].shape
            and native_state[key].dtype == python_state[key].dtype
            for key in native_state
        )
        if not same_contract:
            raise AssertionError(f"DCNv3 state contract differs at channels={channels}")
        load_result = native_module.load_state_dict(python_state, strict=True)
        if load_result.missing_keys or load_result.unexpected_keys:
            raise AssertionError("strict operator-level state load reported key mismatch")
        stages.append({
            "channels": channels,
            "groups": groups,
            "tensorCount": len(native_state),
            "keysShapesDtypesMatch": same_contract,
            "strictLoad": "passed",
        })

    module = dcnv3.DCNv3_pytorch(channels=64, group=4).cpu().eval()
    source = torch.randn(1, 8, 8, 64, dtype=torch.float32, device="cpu")
    try:
        import psutil

        process = psutil.Process()
        rss_before = process.memory_info().rss
    except ImportError:
        process = None
        rss_before = None
    started = time.perf_counter()
    with torch.inference_mode():
        output = module(source)
    elapsed_ms = (time.perf_counter() - started) * 1000
    rss_after = process.memory_info().rss if process is not None else None
    if output.shape != source.shape or not torch.isfinite(output).all().item():
        raise AssertionError("DCNv3_pytorch CPU output shape or finite-value check failed")

    report: dict[str, Any] = {
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "cudaAvailable": torch.cuda.is_available(),
        "opStageContracts": stages,
        "pythonOpCpuForward": {
            "inputShape": list(source.shape),
            "outputShape": list(output.shape),
            "finite": True,
            "elapsedMs": round(elapsed_ms, 3),
            "rssBeforeBytes": rss_before,
            "rssAfterBytes": rss_after,
            "rssDeltaBytes": rss_after - rss_before if rss_before is not None else None,
        },
    }

    if args.weights:
        report["realCheckpoint"] = _inspect_checkpoint(
            args.weights.resolve(), args.manifest.resolve() if args.manifest else None
        )

    # Try the trusted full model builder without altering its production
    # config. The operation binding is swapped only for this process.
    try:
        import ops_dcnv3.modules as module_exports

        module_exports.DCNv3 = dcnv3.DCNv3_pytorch
        model_template = importlib.import_module("app.model_template")
        model = model_template.build_model()
        report["fullModelBuild"] = "passed"
        if args.weights:
            payload = torch.load(args.weights.resolve(), map_location="cpu", weights_only=True)
            result = model.load_state_dict(payload["state_dict"], strict=True)
            if result.missing_keys or result.unexpected_keys:
                raise AssertionError("full model strict state_dict load reported key mismatch")
            model.cpu().eval()
            report["fullModelStrictLoad"] = "passed"
            if args.image:
                import cv2
                import numpy as np

                image = cv2.imread(str(args.image.resolve()), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("input image cannot be read")
                original_height, original_width = image.shape[:2]
                image = cv2.cvtColor(cv2.resize(image, (480, 480)), cv2.COLOR_BGR2RGB)
                mean = np.asarray([123.675, 116.28, 103.53], dtype=np.float32)
                std = np.asarray([58.395, 57.12, 57.375], dtype=np.float32)
                tensor = torch.from_numpy(((image.astype(np.float32) - mean) / std).transpose(2, 0, 1)[None])
                metadata = [{
                    "ori_shape": (original_height, original_width, 3),
                    "img_shape": (480, 480, 3),
                    "pad_shape": (480, 480, 3),
                    "scale_factor": np.ones(4, dtype=np.float32),
                    "flip": False,
                }]
                started = time.perf_counter()
                with torch.inference_mode():
                    prediction = model.simple_test(tensor, metadata, rescale=True)
                if not isinstance(prediction, (tuple, list)) or len(prediction) != 1:
                    raise TypeError("full-model segmentation output is not a one-item sequence")
                segmentation = prediction[0]
                if hasattr(segmentation, "detach"):
                    segmentation = segmentation.detach().cpu().numpy()
                segmentation_shape = list(segmentation.shape)
                semantic_labels = sorted(int(value) for value in set(segmentation.reshape(-1).tolist()))
                if segmentation_shape != [original_height, original_width]:
                    raise AssertionError("segmentation output does not match original image dimensions")
                if any(value not in {0, 1, 2} for value in semantic_labels):
                    raise AssertionError("segmentation output contains an unknown class label")
                rss_after_forward = process.memory_info().rss if process is not None else None
                report["fullModelCpuForward"] = {
                    "elapsedMs": round((time.perf_counter() - started) * 1000, 3),
                    "outputType": type(prediction).__name__,
                    "segmentationShape": segmentation_shape,
                    "classLabels": semantic_labels,
                    "rssAfterBytes": rss_after_forward,
                }
    except Exception as exc:  # Missing optional runtime stack is evidence.
        report["fullModelBuild"] = "blocked"
        report["fullModelBuildErrorType"] = type(exc).__name__
        report["fullModelBuildError"] = str(exc).splitlines()[0][:240]

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime-root", type=Path,
        default=Path(__file__).resolve().parents[1],
        help="service-internimage-runtime source root",
    )
    parser.add_argument("--weights", type=Path, help="Optional Protocol v1 checkpoint to inspect/load")
    parser.add_argument("--manifest", type=Path, help="Optional matching Protocol v1 manifest")
    parser.add_argument("--image", type=Path, help="Optional image for full 480x480 CPU inference")
    parser.add_argument("--threads", type=int, default=2)
    print(json.dumps(run(parser.parse_args()), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
