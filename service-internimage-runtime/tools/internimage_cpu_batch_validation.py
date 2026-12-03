"""Small, non-production CPU check on genuine image/mask pairs.

Each --pair-root supplies an images directory, matching masks directory,
and a documented split label. The real model and checkpoint are loaded once.
The first successful image is excluded from warm latency statistics.
"""

from __future__ import annotations

import argparse
import gc
import json
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from internimage_cpu_full_validation import (
    _error,
    _import_required_mmseg_modules,
    _load_inputs,
    _rss_bytes,
    _run_forward,
    _select_python_dcnv3,
)


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _pairs(roots: list[list[str]], limit: int) -> list[tuple[Path, Path, str]]:
    found: list[tuple[Path, Path, str]] = []
    for images_arg, masks_arg, split in roots:
        images = Path(images_arg).resolve(strict=True)
        masks = Path(masks_arg).resolve(strict=True)
        if not images.is_dir() or not masks.is_dir() or images.is_symlink() or masks.is_symlink():
            raise ValueError("Pair roots must be ordinary directories")
        for image in sorted(images.iterdir(), key=lambda item: item.name):
            if image.suffix.lower() not in IMAGE_SUFFIXES or not image.is_file():
                continue
            mask = masks / f"{image.stem}.png"
            if not mask.is_file() or image.is_symlink() or mask.is_symlink():
                raise ValueError(f"Missing or linked exact-stem mask: {image.name}")
            found.append((image, mask, split))
    if not found or len({str(image) for image, _, _ in found}) != len(found):
        raise ValueError("No unique image/mask pairs were found")
    return found[:limit]


def _read_pair(image_path: Path, mask_path: Path):
    import cv2
    import numpy as np
    from PIL import Image

    image = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("Image is not decodable BGR")
    if not (0 < image.shape[0] <= 4096 and 0 < image.shape[1] <= 4096):
        raise ValueError("Image dimensions exceed validation limit")
    with Image.open(mask_path) as source:
        if source.format != "PNG" or source.mode not in {"L", "P"}:
            raise ValueError("Mask is not single-channel indexed/grayscale PNG")
        mask = np.asarray(source)
    if mask.dtype != np.uint8 or mask.shape != image.shape[:2]:
        raise ValueError("Mask dtype or dimensions differ from image")
    if not bool(np.all((mask == 255) | (mask < 3))):
        raise ValueError("Mask contains a label outside {0,1,2,255}")
    return image, mask


def _save_comparison(destination: Path, image: Any, truth: Any, prediction: Any) -> None:
    import cv2
    import numpy as np

    # Panels: original BGR image | ground truth | prediction. 255 is gray.
    palette = np.asarray([[0, 0, 0], [48, 180, 72], [44, 95, 220], [160, 160, 160]], dtype=np.uint8)
    truth_colors = palette[np.where(truth == 255, 3, truth).astype(np.uint8)]
    prediction_colors = palette[prediction.astype(np.uint8)]
    comparison = np.concatenate((image, truth_colors, prediction_colors), axis=1)
    encoded_ok, encoded = cv2.imencode(".png", comparison)
    if not encoded_ok:
        raise OSError("Could not encode comparison PNG")
    with destination.open("xb") as stream:
        stream.write(encoded.tobytes())


def run(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    import numpy as np
    import torch
    from app.segmentation_metrics import ConfusionMetrics

    pairs = _pairs(args.pair_root, args.limit)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    report: dict[str, Any] = {
        "status": "running", "datasetSplit": "TRAINING_ONLY_ENGINEERING_CHECK",
        "pairCount": len(pairs), "modelBuildCount": 0, "strictLoadCount": 0,
        "weights": str(args.weights.resolve(strict=True)),
        "samples": [], "evidence": [],
    }
    first_image_path, first_mask_path, _ = pairs[0]
    first_args = SimpleNamespace(
        definition=args.definition.resolve(strict=True),
        weights=args.weights.resolve(strict=True),
        manifest=args.manifest.resolve(strict=True),
        image=first_image_path, mask=first_mask_path, visualization=None,
    )
    preflight: dict[str, Any] = {}
    definition, state, first_image, first_mask = _load_inputs(first_args, preflight)
    report["checkpoint"] = preflight["checkpoint"]
    _import_required_mmseg_modules()
    _select_python_dcnv3()
    from app.model_template import build_model

    model = build_model(definition)
    report["modelBuildCount"] = 1
    expected = model.state_dict()
    if (list(expected) != list(state) or any(
        expected[key].shape != state[key].shape or expected[key].dtype != state[key].dtype
        for key in expected
    )):
        raise ValueError("Full model key/order/shape/dtype contract differs from checkpoint")
    incompatible = model.load_state_dict(state, strict=True)
    if incompatible.missing_keys or incompatible.unexpected_keys:
        raise ValueError("strict=True returned missing or unexpected keys")
    model.eval().to("cpu")
    report["strictLoadCount"] = 1
    del state, expected

    aggregate = ConfusionMetrics(definition["classOrder"], definition["ignoreIndex"])
    evidence_count = min(args.evidence_count, len(pairs))
    if evidence_count == 1:
        evidence_indices = {0}
    else:
        evidence_indices = {round(i * (len(pairs) - 1) / (evidence_count - 1)) for i in range(evidence_count)}
    warm_times: list[float] = []
    rss_after_gc: list[int] = []
    max_rss = _rss_bytes() or 0
    successful = 0
    for index, (image_path, mask_path, split) in enumerate(pairs):
        sample: dict[str, Any] = {
            "index": index, "image": str(image_path), "mask": str(mask_path),
            "split": split, "status": "running",
        }
        image = mask = prediction = None
        try:
            if index == 0:
                image, mask = first_image, first_mask
                first_image = first_mask = None
            else:
                image, mask = _read_pair(image_path, mask_path)
            prediction = _run_forward(
                model, definition, image, mask, SimpleNamespace(visualization=None), sample
            )
            aggregate.add(prediction, mask)
            sample["mIoU"] = sample["segmentationMetrics"]["mIoU"]
            sample["status"] = "passed"
            successful += 1
            if successful > 1:
                warm_times.append(sample["forward"]["elapsedMsIncludingChecks"])
            if index in evidence_indices:
                path = args.output_dir / f"comparison_{index + 1:03d}_{image_path.stem}.png"
                _save_comparison(path, image, mask, prediction)
                report["evidence"].append(str(path))
        except Exception as exc:
            sample["status"] = "failed"
            sample["error"] = _error(exc)
        finally:
            if "forward" in sample:
                for field in ("rssBeforeBytes", "rssAfterBytes", "rssPeakSampledBytes"):
                    max_rss = max(max_rss, sample["forward"].get(field) or 0)
            del image, mask, prediction
            gc.collect()
            current_rss = _rss_bytes()
            sample["rssAfterGcBytes"] = current_rss
            if current_rss is not None:
                rss_after_gc.append(current_rss)
                max_rss = max(max_rss, current_rss)
            report["samples"].append(sample)

    report["succeeded"] = successful
    report["failed"] = len(pairs) - successful
    report["aggregateMetrics"] = aggregate.result() if successful else None
    report["warmLatencyMs"] = {
        "count": len(warm_times),
        "mean": statistics.mean(warm_times) if warm_times else None,
        "p50": float(np.percentile(warm_times, 50)) if warm_times else None,
        "p95": float(np.percentile(warm_times, 95)) if warm_times else None,
    }
    report["maxRssBytes"] = max_rss
    report["rssAfterGcBytes"] = rss_after_gc
    report["rssGrowthFirstToLastBytes"] = (
        rss_after_gc[-1] - rss_after_gc[0] if len(rss_after_gc) > 1 else None
    )
    report["status"] = "passed_training_engineering_check" if report["failed"] == 0 else "completed_with_failures"
    result_path = args.output_dir / "results.json"
    with result_path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({
        "status": report["status"], "succeeded": successful, "failed": report["failed"],
        "aggregateMetrics": report["aggregateMetrics"], "warmLatencyMs": report["warmLatencyMs"],
        "maxRssBytes": max_rss, "rssGrowthFirstToLastBytes": report["rssGrowthFirstToLastBytes"],
        "evidence": report["evidence"], "resultJson": str(result_path),
    }, ensure_ascii=False, indent=2))
    return report, 0 if report["failed"] == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--pair-root", nargs=3, action="append", metavar=("IMAGES", "MASKS", "SPLIT"), required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--evidence-count", type=int, default=3)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.limit < 1 or args.evidence_count < 0:
        parser.error("--limit must be positive and --evidence-count must be nonnegative")
    _, exit_code = run(args)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
