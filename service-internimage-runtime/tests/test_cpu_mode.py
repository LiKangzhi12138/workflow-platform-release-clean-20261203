from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest


SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from app.runtime_device import runtime_device
from app.weights_validation import preprocess


DEFINITION_PATH = (
    SERVICE_ROOT.parent
    / "service-python"
    / "app"
    / "model_definitions"
    / "INTERNIMAGE_T_UPERNET_WHEAT_V1.json"
)


def test_runtime_device_defaults_to_existing_cuda_mode(monkeypatch):
    monkeypatch.delenv("INTERNIMAGE_RUNTIME_DEVICE", raising=False)
    assert runtime_device() == "cuda"
    monkeypatch.setenv("INTERNIMAGE_RUNTIME_DEVICE", "cpu")
    assert runtime_device() == "cpu"
    monkeypatch.setenv("INTERNIMAGE_RUNTIME_DEVICE", "invalid")
    with pytest.raises(ValueError, match="cpu or cuda"):
        runtime_device()


def test_cpu_preprocess_keeps_model_input_on_cpu(monkeypatch):
    monkeypatch.setenv("INTERNIMAGE_RUNTIME_DEVICE", "cpu")
    definition = json.loads(DEFINITION_PATH.read_text(encoding="utf-8"))
    image = np.zeros((64, 80, 3), dtype=np.uint8)
    tensor, metadata = preprocess(image, definition)
    assert tensor.device.type == "cpu"
    assert tuple(tensor.shape) == (1, 3, 480, 480)
    assert metadata[0]["img_shape"] == (480, 480, 3)
