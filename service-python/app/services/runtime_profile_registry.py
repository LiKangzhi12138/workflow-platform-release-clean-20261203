from __future__ import annotations

import os

from app.core.config import settings
from app.schemas.model_protocol import RuntimeProfile, RuntimeStatus


def build_yolo_runtime_profile(runtime_device: str | None = None) -> RuntimeProfile:
    device = (runtime_device or os.getenv("YOLO_RUNTIME_DEVICE", "cuda")).strip().lower()
    cpu_mode = device == "cpu"
    requirements = {
        "Ultralytics": "8.4.41",
        "PyTorch": "2.7.1",
        "torchvision": "0.22.1",
    }
    if not cpu_mode:
        requirements["CUDA"] = "12.8"
    return RuntimeProfile(
        runtimeProfileId="YOLO_RUNTIME_V1",
        name="YOLO Runtime v1",
        runtimeType="MODEL_RUNTIME",
        supportedModelFamilies=["YOLO"],
        pythonVersion="3.11",
        frameworkRequirements=requirements,
        cudaRequired=not cpu_mode,
        gpuRequired=not cpu_mode,
        adapterType="YOLO",
        healthCheckType="RUNTIME_AND_DEFINITION_SELF_CHECK",
        status=RuntimeStatus.ENABLED,
        runtimeMode="REMOTE_CONTAINER",
        serviceName="yolo-runtime",
        baseUrlEnvironmentVariable="YOLO_RUNTIME_BASE_URL",
    )


YOLO_RUNTIME_V1 = build_yolo_runtime_profile()

def build_internimage_runtime_profile(runtime_device: str | None = None) -> RuntimeProfile:
    device = (runtime_device or os.getenv("INTERNIMAGE_RUNTIME_DEVICE", "cuda")).strip().lower()
    cpu_mode = device == "cpu"
    requirements = {
        "MMSegmentation": "0.27.0",
        "MMCV": "1.6.2",
        "PyTorch": "2.7.1",
        "torchvision": "0.22.1",
        "InternImage": "31c962dc6c1ceb23e580772f7daaa6944694fbe6",
        "DCNv3": "1.0",
    }
    if not cpu_mode:
        requirements["CUDA"] = "12.8"
    return RuntimeProfile(
        runtimeProfileId="INTERNIMAGE_RUNTIME_V1",
        name="InternImage Runtime v1",
        runtimeType="MODEL_RUNTIME",
        supportedModelFamilies=["INTERNIMAGE"],
        pythonVersion="3.11",
        frameworkRequirements=requirements,
        cudaRequired=not cpu_mode,
        gpuRequired=not cpu_mode,
        adapterType="INTERNIMAGE",
        healthCheckType="RUNTIME_AND_DEFINITION_SELF_CHECK",
        status=RuntimeStatus.ENABLED,
        runtimeMode="REMOTE_CONTAINER",
        serviceName="internimage-runtime",
        baseUrlEnvironmentVariable="INTERNIMAGE_RUNTIME_BASE_URL",
    )


INTERNIMAGE_RUNTIME_V1 = build_internimage_runtime_profile()


class RuntimeProfileRegistry:
    def __init__(self, profiles: list[RuntimeProfile] | None = None) -> None:
        configured = profiles if profiles is not None else [YOLO_RUNTIME_V1]
        if profiles is None and settings.INTERNIMAGE_RUNTIME_V1_ENABLED:
            configured.append(INTERNIMAGE_RUNTIME_V1)
        self._profiles = {profile.runtimeProfileId: profile for profile in configured}

    def get(self, runtime_profile_id: str) -> RuntimeProfile | None:
        return self._profiles.get(runtime_profile_id)

    def all(self) -> list[RuntimeProfile]:
        return list(self._profiles.values())


runtime_profile_registry = RuntimeProfileRegistry()
