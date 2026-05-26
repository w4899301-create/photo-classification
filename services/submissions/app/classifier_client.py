import httpx
from fastapi import HTTPException, status

from app.config import settings


async def classify_image(image_bytes: bytes, filename: str) -> dict:
    url = f"{settings.classifier_service_url.rstrip('/')}/api/v1/classify"
    try:
        async with httpx.AsyncClient(timeout=60.0, trust_env=False) as client:
            files = {"file": (filename, image_bytes, "application/octet-stream")}
            response = await client.post(url, files=files)
            response.raise_for_status()
            return response.json()
    except httpx.ConnectError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Classifier service unreachable at {settings.classifier_service_url}. "
                "Start it on port 8003 (e.g. python scripts/start_dev.py)."
            ),
        ) from e
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Classifier returned error: {e.response.status_code}",
        ) from e
