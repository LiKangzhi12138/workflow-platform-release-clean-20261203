from __future__ import annotations

import os
import re
from typing import Any


DEFAULT_RUNTIME_DEVICE = "cuda:0"


class RuntimeDeviceError(RuntimeError):
    pass


def runtime_device_spec(value: str | None = None) -> str:
    configured = (value if value is not None else os.getenv("YOLO_RUNTIME_DEVICE", "cuda"))
    configured = configured.strip().lower()
    if configured == "cpu":
        return "cpu"
    if configured == "cuda":
        return DEFAULT_RUNTIME_DEVICE
    if re.fullmatch(r"cuda:\d+", configured):
        return configured
    raise RuntimeDeviceError(
        "YOLO_RUNTIME_DEVICE must be 'cpu', 'cuda', or a CUDA device such as 'cuda:1'."
    )


def resolve_runtime_device(torch_module: Any = None, value: str | None = None):
    if torch_module is None:
        import torch as torch_module

    spec = runtime_device_spec(value)
    if spec == "cpu":
        return torch_module.device("cpu")

    if not torch_module.cuda.is_available():
        raise RuntimeDeviceError(f"CUDA device {spec} was requested but CUDA is unavailable.")
    index = int(spec.split(":", 1)[1])
    device_count = int(torch_module.cuda.device_count())
    if index >= device_count:
        raise RuntimeDeviceError(
            f"CUDA device index {index} was requested but only {device_count} device(s) are visible."
        )
    return torch_module.device(spec)


def ultralytics_device(device: Any) -> int | str:
    device_type = getattr(device, "type", None)
    if device_type == "cuda":
        index = getattr(device, "index", None)
        return 0 if index in (None, 0) else f"cuda:{index}"
    if device_type == "cpu":
        return "cpu"
    spec = runtime_device_spec(str(device))
    if spec == "cpu":
        return spec
    index = int(spec.split(":", 1)[1])
    return 0 if index == 0 else spec
