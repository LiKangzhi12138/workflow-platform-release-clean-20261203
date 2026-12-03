"""Verified CPU-only imports for the trusted InternImage-T/UPerNet model.

This imports the installed MMSeg classes actually used by the trusted
template. MMSeg 0.27 otherwise imports FocalLoss during package registration,
which eagerly imports unrelated mmcv.ops and requires mmcv._ext. No MMCV
operator is replaced. The existing Python DCNv3 performs the computation.
"""

from __future__ import annotations

import importlib
import sys
import threading
import types
from pathlib import Path
from typing import Any


_LOCK = threading.Lock()
_PREPARED = False


def prepare_cpu_model_imports() -> None:
    global _PREPARED
    if _PREPARED:
        return
    with _LOCK:
        if _PREPARED:
            return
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
                raise RuntimeError(f"MMSeg CPU import layout is incompatible: {name}")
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

        # ops_dcnv3.functions imports the CUDA extension while loading the
        # module. This sentinel raises if the native path is ever called; it
        # cannot return a fabricated result. Only CPU mode installs it.
        native_guard = types.ModuleType("DCNv3")

        def forbidden(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("Native DCNv3 was called in CPU mode")

        native_guard.dcnv3_forward = forbidden
        native_guard.dcnv3_backward = forbidden
        sys.modules["DCNv3"] = native_guard
        module_exports = importlib.import_module("ops_dcnv3.modules")

        class CPUCompatibleDCNv3(module_exports.DCNv3_pytorch):
            def __init__(self, *args: Any, use_dcn_v4_op: bool = False, **kwargs: Any) -> None:
                if use_dcn_v4_op:
                    raise ValueError("DCNv4 is outside the trusted CPU Runtime")
                super().__init__(*args, **kwargs)

        module_exports.DCNv3 = CPUCompatibleDCNv3
        _PREPARED = True
