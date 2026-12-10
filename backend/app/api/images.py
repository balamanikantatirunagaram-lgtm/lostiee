import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict, Literal

import httpx
from app.api.common import (
    _resolve_image_url,
    _scope_admin,
)
from app.core.config import get_settings
from app.core.security import (
    get_current_user,
    get_optional_user,
    rate_limit,
)
from app.db.database import get_conn, new_uuid, now_iso, using_postgres
from app.models.schemas import ItemCategory
from app.services.matching import cosine_similarity
from app.services.storage import active_storage_adapter, store_image
from app.services.vision import analyze_image_file
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from PIL import Image, ImageOps

router = APIRouter()

IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}


def _validate_image(file: UploadFile):
    settings = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    image_format = IMAGE_FORMATS.get(ext)
    if not image_format:
        raise HTTPException(status_code=400, detail="Only PNG, JPEG, and WebP images are supported")
    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds the upload size limit")
    try:
        with Image.open(io.BytesIO(content), formats=[image_format]) as image:
            if image.width * image.height > 20_000_000 or getattr(image, "is_animated", False):
                raise ValueError("Unsupported image dimensions or animation")
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((2048, 2048))
            clean.info.clear()
            with io.BytesIO() as buffer:
                clean.save(buffer, format="JPEG", quality=88)
                return buffer.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail="Choose a valid, non-animated image under 20 megapixels") from exc


def _analyze_image(content: bytes, hint_text: str = "", *, cloud: bool = True):
    with TemporaryDirectory(dir=get_settings().data_dir) as tmp:
        path = Path(tmp) / "photo.jpg"
        path.write_bytes(content)
        return analyze_image_file(path, hint_text=hint_text, use_cloud_vision=cloud)


@router.post("/images/upload")
def upload_image(
    file: UploadFile = File(...),
    hint_text: str = Form(default="", max_length=200),
    ai_assist: bool = Form(default=False),
    category: ItemCategory | None = Form(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
):
    rate_limit(f"upload:{user['id']}", max_requests=15, window_seconds=60)
    content = _validate_image(file)
    analysis = _analyze_image(content, hint_text, cloud=ai_assist and category not in (None, "ID Cards"))
    img_id = new_uuid()
    database_storage = active_storage_adapter() == "postgresql"
    if database_storage:
        stored = {"storage_path": f"db://{img_id}", "public_url": f"/api/images/{img_id}/content", "adapter": "postgresql"}
    else:
        try:
            stored = store_image(f"{img_id}.jpg", content, content_type="image/jpeg")
        except (httpx.HTTPError, OSError, ValueError) as exc:
            raise HTTPException(status_code=503, detail="Image storage is temporarily unavailable") from exc

    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO item_images
               (id, report_type, storage_path, public_url, is_primary, detected_objects, visual_attributes, created_at, updated_at, uploaded_by)
               VALUES (?, 'lost', ?, ?, 1, ?, ?, ?, ?, ?)""",
            (img_id, stored["storage_path"], stored["public_url"], json.dumps(analysis["detected_objects"]),
             json.dumps(analysis["visual_attributes"]), ts, ts, user["id"]),
        )
        if database_storage:
            conn.execute("INSERT INTO image_media (image_id, body) VALUES (?, ?)", (img_id, content))
        conn.execute(
            """INSERT INTO image_embeddings (id, image_id, model_name, embedding, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (new_uuid(), img_id, analysis["embedding_model"], json.dumps(analysis["embedding"]), ts, ts),
        )

    return {
        "image_id": img_id,
        "url": _resolve_image_url(stored["storage_path"], stored["public_url"]),
        "storage_adapter": stored["adapter"],
        "detected_objects": analysis["detected_objects"],
        "visual_attributes": analysis["visual_attributes"],
        "embedding_model": analysis["embedding_model"],
    }


@router.get("/images/{image_id}/content")
def read_database_image(image_id: str, user: dict | None = Depends(get_optional_user)):
    if not using_postgres():
        raise HTTPException(status_code=404, detail="Image not found")
    with get_conn() as conn:
        row = conn.execute(
            """SELECT ii.uploaded_by, COALESCE(lr.category, fr.detected_category) AS category,
                      COALESCE(lr.campus_id, fr.campus_id) AS campus_id, im.body
               FROM item_images ii JOIN image_media im ON im.image_id = ii.id
               LEFT JOIN lost_reports lr ON ii.lost_report_id = lr.id
               LEFT JOIN found_reports fr ON ii.found_report_id = fr.id
               WHERE ii.id = ?""",
            (image_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Image not found")
    if row["category"] in (None, "ID Cards") and not (
        user and (user["id"] == row["uploaded_by"] or _scope_admin(user, row["campus_id"]))
    ):
        raise HTTPException(status_code=404, detail="Image not found")
    return Response(row["body"], media_type="image/jpeg")


@router.post("/images/reverse-search")
def reverse_image_search(
    request: Request,
    file: UploadFile = File(...),
    target: Literal["all", "lost", "found"] = Form(default="all"),
    campus_id: str | None = Form(default=None, max_length=80),
):
    rate_limit(f"revsearch:{request.client.host if request.client else 'local'}", max_requests=15, window_seconds=60)
    analysis = _analyze_image(_validate_image(file), cloud=False)
    results = {}
    columns = {
        "lost": ("category", "last_known_location"),
        "found": ("detected_category", "discovery_location"),
    }
    with get_conn() as conn:
        for report_type, (category, location) in columns.items():
            if target not in ("all", report_type):
                continue
            scope = "AND rep.campus_id = ?" if campus_id else ""
            params = (campus_id,) if campus_id else ()
            match_query = f"""FROM {report_type}_reports rep
                JOIN item_images ii ON ii.{report_type}_report_id = rep.id
                JOIN image_embeddings ie ON ie.image_id = ii.id
                WHERE rep.status NOT IN ('Recovered', 'Closed') AND rep.{category} != 'ID Cards'
                {scope}"""
            fields = f"""SELECT rep.id, rep.item_name, rep.{category} AS category, rep.{location} AS location,
                               rep.status, ii.storage_path, ii.public_url"""
            if using_postgres():
                conn.execute("SET LOCAL hnsw.iterative_scan = strict_order")
                rows = conn.execute(
                    f"""{fields}, (ie.visual_vector OPERATOR(public.<=>) ?::public.vector) AS distance
                        {match_query}
                        ORDER BY distance LIMIT 50""",
                    (json.dumps(analysis["embedding"]), *params),
                )
            else:
                rows = conn.execute(f"{fields}, ie.embedding {match_query}", params)
            for row in rows:
                if using_postgres():
                    distance = row["distance"]
                    score = round(max(0.0, min(100.0, (1.0 - distance) * 100)), 2) if distance is not None else 0.0
                else:
                    score = cosine_similarity(analysis["embedding"], json.loads(row["embedding"]))
                key = (report_type, row["id"])
                if key not in results or score > results[key][0]:
                    results[key] = (score, row)

    ranked = sorted(results.items(), key=lambda item: item[1][0], reverse=True)[:10]
    return {
        "query_attributes": analysis["visual_attributes"],
        "results": [
            {
                "report_type": report_type, "report_id": report_id, "item_name": row["item_name"],
                "category": row["category"], "location": row["location"], "status": row["status"],
                "image_url": _resolve_image_url(row["storage_path"], row["public_url"]),
                "visual_similarity": score,
            }
            for (report_type, report_id), (score, row) in ranked
        ],
    }
