from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.classifier import LABEL_TAXONOMY, classify_image_bytes, explain_label
from app.config import settings

app = FastAPI(
    title="Classifier Service",
    description="Photo classification microservice using image heuristics (swappable for ML models).",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.service_name}


@app.get("/api/v1/labels")
def list_labels():
    """Taxonomy of labels the heuristic classifier can produce."""
    return {"taxonomy": LABEL_TAXONOMY, "format": "{orientation}_{tone}_{detail}"}


@app.get("/api/v1/explain/{label}")
def explain_classification(label: str):
    """Human-readable breakdown of a classification label."""
    return explain_label(label)


@app.post("/api/v1/classify")
async def classify(file: UploadFile = File(...)):
    content = await file.read()
    return classify_image_bytes(content)


@app.post("/api/v1/classify/batch")
async def classify_batch(files: list[UploadFile] = File(...)):
    """Classify up to 10 images in one request."""
    if len(files) > 10:
        files = files[:10]
    results = []
    for f in files:
        content = await f.read()
        result = classify_image_bytes(content)
        result["filename"] = f.filename
        results.append(result)
    return {"count": len(results), "results": results}
