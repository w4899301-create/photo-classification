import io
from statistics import mean

from PIL import Image, ImageStat

LABEL_TAXONOMY = {
    "orientation": ["landscape", "portrait", "square"],
    "tone": ["bright", "dark", "balanced"],
    "detail": ["high_detail", "low_detail"],
}


def classify_image_bytes(data: bytes) -> dict:
    """
    Lightweight heuristic classifier (no external ML dependency).
    Analyzes dimensions, aspect ratio, brightness, and color variance.
    Replace with a real model endpoint in production.
    """
    image = Image.open(io.BytesIO(data)).convert("RGB")
    width, height = image.size
    aspect = width / max(height, 1)
    stat = ImageStat.Stat(image)
    brightness = mean(stat.mean) / 255.0
    stddev = mean(stat.stddev) / 128.0

    if aspect > 1.2:
        orientation = "landscape"
    elif aspect < 0.85:
        orientation = "portrait"
    else:
        orientation = "square"

    tone = "bright" if brightness > 0.55 else "dark" if brightness < 0.35 else "balanced"
    detail = "high_detail" if stddev > 0.35 else "low_detail"

    label = f"{orientation}_{tone}_{detail}"
    confidence = min(0.95, 0.6 + abs(aspect - 1.0) * 0.15 + stddev * 0.2)

    return {
        "label": label,
        "confidence": round(confidence, 4),
        "details": (
            f"size={width}x{height}, aspect={aspect:.2f}, "
            f"brightness={brightness:.2f}, texture_std={stddev:.2f}"
        ),
        "components": {
            "orientation": orientation,
            "tone": tone,
            "detail": detail,
        },
    }


def explain_label(label: str) -> dict:
    parts = label.split("_")
    if len(parts) >= 3:
        orientation, tone, detail = parts[0], parts[1], "_".join(parts[2:])
    else:
        orientation, tone, detail = "unknown", "unknown", label
    return {
        "label": label,
        "human_readable": (
            f"A {orientation.replace('_', ' ')} image with {tone} lighting "
            f"and {detail.replace('_', ' ')}."
        ),
        "components": {"orientation": orientation, "tone": tone, "detail": detail},
        "taxonomy": LABEL_TAXONOMY,
    }
