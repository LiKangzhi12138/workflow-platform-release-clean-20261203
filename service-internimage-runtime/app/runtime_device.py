from __future__ import annotations

import os
import threading


_CPU_THREADS_LOCK = threading.Lock()
_CPU_THREADS_CONFIGURED = False


def runtime_device() -> str:
    value = os.getenv("INTERNIMAGE_RUNTIME_DEVICE", "cuda").strip().lower()
    if value not in {"cpu", "cuda"}:
        raise ValueError("INTERNIMAGE_RUNTIME_DEVICE must be cpu or cuda")
    return value


def configure_cpu_threads() -> None:
    global _CPU_THREADS_CONFIGURED
    if runtime_device() != "cpu" or _CPU_THREADS_CONFIGURED:
        return
    with _CPU_THREADS_LOCK:
        if _CPU_THREADS_CONFIGURED:
            return
        import torch

        threads = int(os.getenv("INTERNIMAGE_CPU_THREADS", str(min(4, os.cpu_count() or 1))))
        interop = int(os.getenv("INTERNIMAGE_CPU_INTEROP_THREADS", "1"))
        if not 1 <= threads <= 64 or not 1 <= interop <= 16:
            raise ValueError("InternImage CPU thread counts are outside supported limits")
        torch.set_num_threads(threads)
        torch.set_num_interop_threads(interop)
        _CPU_THREADS_CONFIGURED = True
