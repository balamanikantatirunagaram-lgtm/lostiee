import json
import math
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.core.config import get_settings
from app.db.database import get_conn

STOPWORDS = {
    "the", "a", "an", "and", "or", "in", "on", "at", "near", "with", "of",
    "to", "for", "was", "is", "it", "my", "this", "that", "lost", "found",
}

COMPATIBLE_CATEGORIES = {
    ("Wallets", "ID Cards"): 0.55,
    ("ID Cards", "Wallets"): 0.55,
    ("Wallets", "Accessories"): 0.45,
    ("Accessories", "Wallets"): 0.45,
    ("Bags", "Clothing"): 0.35,
    ("Keys", "Accessories"): 0.50,
    ("Accessories", "Keys"): 0.50,
}


def get_matching_config() -> Dict[str, float]:
    settings = get_settings()
    defaults = {
        "weight_image": settings.weight_image,
        "weight_description": settings.weight_description,
        "weight_location": settings.weight_location,
        "weight_time": settings.weight_time,
        "weight_category": settings.weight_category,
        "threshold_strong": settings.threshold_strong,
        "threshold_possible": settings.threshold_possible,
        "threshold_weak": settings.threshold_weak,
    }
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT value FROM system_settings WHERE key = 'matching_config'").fetchone()
            if row:
                parsed = json.loads(row["value"])
                defaults.update({k: float(v) for k, v in parsed.items() if k in defaults})
    except (ValueError, TypeError, AttributeError):
        pass
    return defaults


def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
    if not vec_a or not vec_b:
        return 50.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-8:
        return 0.0
    sim = float(np.dot(a, b) / denom)
    return round(max(0.0, min(100.0, sim * 100.0)), 2)


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {t for t in tokens if len(t) > 1 and t not in STOPWORDS}


def description_similarity(text_a: str, text_b: str) -> float:
    ta = _tokenize(text_a)
    tb = _tokenize(text_b)
    if not ta or not tb:
        return 30.0
    inter = ta & tb
    union = ta | tb
    jaccard = len(inter) / max(1, len(union))
    overlap = len(inter) / max(1, min(len(ta), len(tb)))
    score = (0.55 * overlap + 0.45 * jaccard) * 100.0
    return round(max(0.0, min(100.0, score)), 2)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    a = min(1.0, max(0.0, a))
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def location_similarity(
    lat1: Optional[float],
    lon1: Optional[float],
    loc1: str,
    lat2: Optional[float],
    lon2: Optional[float],
    loc2: str,
) -> Tuple[float, Optional[float]]:
    if lat1 is not None and lon1 is not None and lat2 is not None and lon2 is not None:
        dist_m = haversine_meters(lat1, lon1, lat2, lon2)
        # 0m -> 100, 250m -> ~78, 1000m -> ~37, 2500m -> ~8
        score = 100.0 * math.exp(-dist_m / 1000.0)
        return round(max(0.0, min(100.0, score)), 2), round(dist_m, 1)
    return description_similarity(loc1, loc2), None


def time_similarity(ts_a: str, ts_b: str) -> Tuple[float, Optional[float]]:
    try:
        dt_a = datetime.fromisoformat(ts_a.replace("Z", "+00:00"))
        dt_b = datetime.fromisoformat(ts_b.replace("Z", "+00:00"))
        hours = (dt_b - dt_a).total_seconds() / 3600.0
        if hours < 0:
            return 0.0, round(abs(hours), 1)
        # 0h -> 100, 12h -> ~82, 48h -> ~45, 168h (7d) -> ~6
        score = 100.0 * math.exp(-hours / 60.0)
        return round(max(0.0, min(100.0, score)), 2), round(hours, 1)
    except (ValueError, TypeError, AttributeError):
        return 50.0, None


def category_similarity(cat_a: str, cat_b: str) -> float:
    if cat_a == cat_b:
        return 100.0
    return round(COMPATIBLE_CATEGORIES.get((cat_a, cat_b), 0.15) * 100.0, 2)


def classify_confidence(score: float, cfg: Dict[str, float]) -> str:
    if score >= cfg["threshold_strong"]:
        return "Strong potential match"
    if score >= cfg["threshold_possible"]:
        return "Possible match"
    if score >= cfg["threshold_weak"]:
        return "Weak match"
    return "Below threshold"


def compute_weighted_match(
    lost: Dict[str, Any],
    found: Dict[str, Any],
    lost_embedding: Optional[List[float]],
    found_embedding: Optional[List[float]],
    cfg: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    cfg = cfg or get_matching_config()

    img_score = cosine_similarity(lost_embedding, found_embedding)
    desc_score = description_similarity(
        f"{lost['item_name']} {lost['description']} {lost.get('distinguishing_characteristics', '')}",
        f"{found['item_name']} {found['description']}",
    )
    loc_score, dist_m = location_similarity(
        lost.get("latitude"),
        lost.get("longitude"),
        lost.get("last_known_location", ""),
        found.get("latitude"),
        found.get("longitude"),
        found.get("discovery_location", ""),
    )
    t_score, hours_diff = time_similarity(lost["lost_at"], found["found_at"])
    cat_score = category_similarity(lost["category"], found["detected_category"])

    overall = (
        img_score * cfg["weight_image"]
        + desc_score * cfg["weight_description"]
        + loc_score * cfg["weight_location"]
        + t_score * cfg["weight_time"]
        + cat_score * cfg["weight_category"]
    )
    overall = round(max(0.0, min(100.0, overall)), 1)
    tier = classify_confidence(overall, cfg)

    shared_tokens = sorted(_tokenize(f"{lost['item_name']} {lost['description']}") & _tokenize(f"{found['item_name']} {found['description']}"))
    characteristics: List[str] = []
    if shared_tokens:
        characteristics.append(f"Shared descriptors: {', '.join(shared_tokens[:5])}")
    if dist_m is not None:
        characteristics.append(f"Campus proximity: {dist_m}m apart")
    if hours_diff is not None:
        characteristics.append(f"Temporal delta: {hours_diff}h")
    if lost["category"] == found["detected_category"]:
        characteristics.append(f"Exact category match: {lost['category']}")

    explanation = (
        f"{tier} ({overall}%): Image similarity {img_score}%, description {desc_score}%, "
        f"location {loc_score}%, time {t_score}%, category {cat_score}%."
    )

    return {
        "overall_score": overall,
        "image_score": img_score,
        "description_score": desc_score,
        "location_score": loc_score,
        "time_score": t_score,
        "category_score": cat_score,
        "confidence_tier": tier,
        "explanation": explanation,
        "matching_characteristics": characteristics,
        "distance_meters": dist_m,
        "hours_apart": hours_diff,
    }
