import base64
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.models.schemas import ItemCategory

COLOR_PALETTE = {
    "black": (20, 20, 25),
    "charcoal": (55, 62, 74),
    "silver": (195, 200, 210),
    "white": (242, 244, 248),
    "navy": (28, 48, 92),
    "blue": (45, 105, 210),
    "red": (190, 48, 52),
    "brown": (120, 74, 42),
    "tan": (195, 165, 115),
    "green": (46, 125, 75),
    "gold": (205, 168, 65),
}


def _nearest_color_name(rgb: tuple[float, float, float]) -> str:
    best_name = "neutral"
    best_dist = float("inf")
    for name, ref in COLOR_PALETTE.items():
        dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(rgb, ref)))
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


logger = logging.getLogger(__name__)


class DetectedObject(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    category: ItemCategory
    confidence: float = Field(ge=0, le=1)


class VisionResult(BaseModel):
    detected_objects: list[DetectedObject] = Field(max_length=10)
    colors: list[str] = Field(max_length=10)
    brand: str | None
    distinguishing_features: list[str] = Field(max_length=10)


def _call_gemini_vision(file_path: Path) -> VisionResult | None:
    settings = get_settings()
    mime = {".png": "image/png", ".webp": "image/webp"}.get(file_path.suffix.lower(), "image/jpeg")
    payload = {
        "contents": [{"parts": [
            {"text": (
                "Classify visible belongings for a campus lost-and-found intake form. "
                "Describe only non-identifying physical attributes. Never transcribe names, serial numbers, IDs or other text."
            )},
            {"inlineData": {"mimeType": mime, "data": base64.b64encode(file_path.read_bytes()).decode("ascii")}},
        ]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": VisionResult.model_json_schema(),
            "maxOutputTokens": 1024,
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    try:
        with httpx.Client(timeout=12.0) as client:
            response = client.post(url, headers={"x-goog-api-key": settings.gemini_api_key}, json=payload)
            response.raise_for_status()
            content = response.json()["candidates"][0]["content"]["parts"]
            result = "".join(part["text"] for part in content if "text" in part and not part.get("thought"))
            return VisionResult.model_validate_json(result)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
        logger.warning("Gemini vision unavailable (%s); using local vision", type(exc).__name__)
        return None


def analyze_image_file(file_path: Path, hint_text: str = "", use_cloud_vision: bool = True) -> Dict[str, Any]:
    """
    Analyze an uploaded image and produce:
    - 512-dim L2-normalized visual embedding (color histogram + spatial grid + edge energy)
    - dominant colors, brightness, aspect ratio
    - detected object categories (enriched via Gemini Vision when GEMINI_API_KEY is configured)
    """
    settings = get_settings()
    adapter_mode = "local_cv_pillow"

    with Image.open(file_path) as raw:
        img = raw.convert("RGB")
        width, height = img.size

        small = img.resize((96, 96))
        arr = np.asarray(small, dtype=np.float32) / 255.0

        r_hist, _ = np.histogram(arr[:, :, 0], bins=64, range=(0.0, 1.0))
        g_hist, _ = np.histogram(arr[:, :, 1], bins=64, range=(0.0, 1.0))
        b_hist, _ = np.histogram(arr[:, :, 2], bins=64, range=(0.0, 1.0))

        grid = img.resize((8, 8))
        grid_vec = (np.asarray(grid, dtype=np.float32) / 255.0).flatten()

        gray = np.asarray(img.convert("L").resize((16, 16)), dtype=np.float32) / 255.0
        dx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
        dy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
        edge_map = (dx + dy).reshape(8, 2, 8, 2).mean(axis=(1, 3)).flatten()

        mean_rgb = tuple(float(x * 255.0) for x in arr.mean(axis=(0, 1)))
        center_crop = arr[24:72, 24:72, :]
        center_rgb = tuple(float(x * 255.0) for x in center_crop.mean(axis=(0, 1)))
        stats = np.zeros(64, dtype=np.float32)
        stats[0:3] = np.array(mean_rgb) / 255.0
        stats[3:6] = np.array(center_rgb) / 255.0
        stats[6] = float(width) / max(1.0, float(height))

        vec = np.concatenate(
            [
                r_hist.astype(np.float32),
                g_hist.astype(np.float32),
                b_hist.astype(np.float32),
                grid_vec,
                edge_map,
                stats,
            ]
        )
        norm = float(np.linalg.norm(vec))
        if norm > 1e-8:
            vec = vec / norm

        dominant_colors = list(dict.fromkeys([_nearest_color_name(center_rgb), _nearest_color_name(mean_rgb)]))
        brightness = round(float(arr.mean()), 3)

        detected_objects: List[Dict[str, Any]] = []
        brand: Optional[str] = None
        distinguishing_features: List[str] = []

        if use_cloud_vision and settings.gemini_api_key:
            gemini_res = _call_gemini_vision(file_path)
            if gemini_res:
                adapter_mode = f"gemini_vision ({settings.gemini_model})"
                detected_objects = [item.model_dump() for item in gemini_res.detected_objects]
                if gemini_res.colors:
                    dominant_colors = list(dict.fromkeys([color[:80] for color in gemini_res.colors]))
                brand = gemini_res.brand[:80] if gemini_res.brand else None
                distinguishing_features = [feature[:150] for feature in gemini_res.distinguishing_features]

        if not detected_objects:
            lower_hint = hint_text.lower()
            category_guess = "Other"
            for kw, cat in [
                ("wallet", "Wallets"),
                ("laptop", "Electronics"),
                ("macbook", "Electronics"),
                ("phone", "Electronics"),
                ("airpods", "Electronics"),
                ("headphone", "Electronics"),
                ("key", "Keys"),
                ("lanyard", "Keys"),
                ("id", "ID Cards"),
                ("card", "ID Cards"),
                ("book", "Books"),
                ("backpack", "Bags"),
                ("bag", "Bags"),
                ("jacket", "Clothing"),
                ("watch", "Accessories"),
                ("glasses", "Accessories"),
            ]:
                if kw in lower_hint:
                    category_guess = cat
                    detected_objects.append({"label": kw, "category": cat, "confidence": None})

            if not detected_objects:
                detected_objects.append(
                    {
                        "label": f"{dominant_colors[0]}_personal_item",
                        "category": category_guess,
                        "confidence": None,
                    }
                )

        return {
            "embedding_model": "local_cv_pillow-512d",
            "embedding": [round(float(v), 6) for v in vec.tolist()],
            "detected_objects": detected_objects,
            "visual_attributes": {
                "dominant_colors": dominant_colors,
                "brand": brand,
                "distinguishing_features": distinguishing_features,
                "brightness": brightness,
                "aspect_ratio": round(width / max(1, height), 2),
                "dimensions": f"{width}x{height}",
                "adapter": adapter_mode,
            },
        }
