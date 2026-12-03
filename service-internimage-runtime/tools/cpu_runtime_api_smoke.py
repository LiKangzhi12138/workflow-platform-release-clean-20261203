"""Local ASGI smoke of the formal InternImage CPU Runtime route.

The optional --site path reuses already installed app/test dependencies in
another Python 3.11 environment; it never installs or modifies packages.
No result is persisted to workflow storage by this script.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import copy
import io
import json
import os
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, action="append", default=[])
    parser.add_argument("--storage-root", type=Path, required=True)
    parser.add_argument("--definition", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    args = parser.parse_args()
    for site in args.site:
        if not site.is_dir():
            parser.error(f"Dependency directory is missing: {site}")
        sys.path.append(str(site.resolve()))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ["INTERNIMAGE_RUNTIME_DEVICE"] = "cpu"
    os.environ["WORKFLOW_STORAGE_ROOT"] = str(args.storage_root.resolve(strict=True))

    import httpx
    from PIL import Image
    from app.main import app
    print("CPU Runtime ASGI app imported", file=sys.stderr, flush=True)

    definition = json.loads(args.definition.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    state = manifest["state"]
    dataset = str(args.dataset.resolve(strict=True))
    request = {
        "workflowId": 46,
        "jobId": "local-cpu-api-smoke",
        "modelDefinition": definition,
        "runtimeProfileId": "INTERNIMAGE_RUNTIME_V1",
        "globalWeights": {
            "assetId": 1,
            "weightsPath": str(args.weights.resolve(strict=True)),
            "expectedSha256": manifest["weights"]["sha256"],
            "expectedTensorCount": state["tensorCount"],
            "expectedElementCount": state["elementCount"],
            "expectedStateDictKeyHash": state["stateDictKeyHash"],
            "expectedShapeSignature": state["shapeSignature"],
            "expectedDtypeSignature": state["dtypeSignature"],
        },
        "datasetPath": dataset,
        "sampleOutputDirectory": str(args.storage_root.resolve() / "python/result-samples/local-cpu-api-smoke"),
        "algorithmType": "InternImage-T",
    }

    async def exercise() -> dict:
        await app.router.startup()
        print("CPU Runtime ASGI startup completed", file=sys.stderr, flush=True)
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://runtime.local"
            ) as client:
                health = (await client.get("/internal/runtime/health")).json()
                print("CPU Runtime health route completed", file=sys.stderr, flush=True)
                checked = (await client.post(
                    "/internal/model-definitions/check",
                    json={"modelDefinition": definition, "runtimeProfileId": "INTERNIMAGE_RUNTIME_V1"},
                )).json()
                print("CPU Runtime Definition route completed", file=sys.stderr, flush=True)
                dataset_check = (await client.post(
                    "/internal/runtime/check-dataset-v1",
                    json={"modelDefinition": definition, "runtimeProfileId": "INTERNIMAGE_RUNTIME_V1", "datasetPath": dataset},
                )).json()
                print("CPU Runtime dataset route completed", file=sys.stderr, flush=True)
                invalid_request = copy.deepcopy(request)
                invalid_request["globalWeights"]["expectedSha256"] = "0" * 64
                rejected = await client.post(
                    "/internal/runtime/validate-weights-v1", json=invalid_request, timeout=1800
                )
                rejection_reason = rejected.json().get("detail", {}).get("reasonCode")
                print("CPU Runtime rejected altered weight digest", file=sys.stderr, flush=True)
                response = await client.post("/internal/runtime/validate-weights-v1", json=request, timeout=1800)
                print("CPU Runtime validation route completed", file=sys.stderr, flush=True)
                if response.status_code != 200:
                    return {
                        "health": health, "definition": checked, "dataset": dataset_check,
                        "validationStatus": response.status_code,
                        "validationError": response.json(),
                    }
                result = response.json()
                samples = result["validationResult"]["sample_results"]
                mask = Image.open(io.BytesIO(base64.b64decode(samples[0]["prediction_mask_base64"])))
                overlay = Image.open(io.BytesIO(base64.b64decode(samples[0]["rendered_image_base64"])))
                return {
                    "healthReady": health["runtimeReady"],
                    "healthDevice": health["runtimeDevice"],
                    "definitionAvailable": checked["available"],
                    "datasetPassed": dataset_check["passed"],
                    "datasetImageCount": dataset_check["imageCount"],
                    "invalidWeightsStatus": rejected.status_code,
                    "invalidWeightsReason": rejection_reason,
                    "validationStatus": response.status_code,
                    "validationPassed": result["passed"],
                    "reasonCode": result["reasonCode"],
                    "strictLoad": result["reconstruction"]["strictLoad"],
                    "tensorCount": result["reconstruction"]["actualTensorCount"],
                    "mIoU": result["metrics"]["mIoU"],
                    "totalImages": result["metrics"]["totalImages"],
                    "validationCompleted": result["validationEvidence"]["validationCompleted"],
                    "sampleCount": len(samples),
                    "predictionMaskSize": list(mask.size),
                    "overlaySize": list(overlay.size),
                }
        finally:
            await app.router.shutdown()

    result = asyncio.run(exercise())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if (
        result.get("healthReady") is True
        and result.get("definitionAvailable") is True
        and result.get("datasetPassed") is True
        and result.get("invalidWeightsStatus") == 422
        and result.get("invalidWeightsReason") == "WEIGHTS_SHA_MISMATCH"
        and result.get("validationStatus") == 200
        and result.get("validationPassed") is True
        and result.get("strictLoad") is True
        and result.get("validationCompleted") is True
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
