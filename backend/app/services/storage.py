import hashlib
import hmac
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict
from urllib.parse import quote

import httpx
from app.core.config import get_settings


def _sign_aws_v4(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _get_r2_signature_key(secret_key: str, date_stamp: str, region: str, service: str) -> bytes:
    k_date = _sign_aws_v4(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _sign_aws_v4(k_date, region)
    k_service = _sign_aws_v4(k_region, service)
    return _sign_aws_v4(k_service, "aws4_request")


def active_storage_adapter() -> str:
    s = get_settings()
    if s.cloudflare_account_id and s.cloudflare_images_api_token:
        return "cloudflare_images"
    if s.r2_account_id and s.r2_access_key_id and s.r2_secret_access_key and s.r2_bucket_name:
        return "cloudflare_r2"
    return "postgresql" if s.database_url else "local_disk"


def _upload_to_cloudflare_images(filename: str, content: bytes, content_type: str) -> Dict[str, str]:
    s = get_settings()
    url = f"https://api.cloudflare.com/client/v4/accounts/{s.cloudflare_account_id}/images/v1"
    headers = {"Authorization": f"Bearer {s.cloudflare_images_api_token}"}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            url,
            headers=headers,
            files={"file": (filename, content, content_type)},
        )
        resp.raise_for_status()
        data = resp.json()
        result = data.get("result") or {}
        variants = result.get("variants") or []
        public_url = variants[0] if variants else ""
        if not public_url and s.cloudflare_images_account_hash and result.get("id"):
            public_url = f"https://imagedelivery.net/{s.cloudflare_images_account_hash}/{result['id']}/public"
        return {
            "storage_path": f"cf-images://{result.get('id', filename)}",
            "public_url": public_url,
            "adapter": "cloudflare_images",
        }


def presign_r2_get_url(object_key: str, expires_in: int = 3600) -> str:
    """Generate a SigV4 presigned GET URL for private Cloudflare R2 objects."""
    s = get_settings()
    host = f"{s.r2_account_id}.r2.cloudflarestorage.com"
    canonical_uri = f"/{quote(s.r2_bucket_name)}/{quote(object_key)}"
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    credential_scope = f"{date_stamp}/auto/s3/aws4_request"

    query_params = [
        ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
        ("X-Amz-Credential", quote(f"{s.r2_access_key_id}/{credential_scope}", safe="")),
        ("X-Amz-Date", amz_date),
        ("X-Amz-Expires", str(expires_in)),
        ("X-Amz-SignedHeaders", "host"),
    ]
    canonical_query = "&".join(f"{k}={v}" for k, v in query_params)
    canonical_request = (
        f"GET\n{canonical_uri}\n{canonical_query}\nhost:{host}\n\nhost\nUNSIGNED-PAYLOAD"
    )
    string_to_sign = (
        f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n"
        f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
    )
    signing_key = _get_r2_signature_key(s.r2_secret_access_key, date_stamp, "auto", "s3")
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"https://{host}{canonical_uri}?{canonical_query}&X-Amz-Signature={signature}"


def _upload_to_cloudflare_r2(filename: str, content: bytes, content_type: str) -> Dict[str, str]:
    s = get_settings()
    host = f"{s.r2_account_id}.r2.cloudflarestorage.com"
    object_key = f"uploads/{filename}"
    canonical_uri = f"/{quote(s.r2_bucket_name)}/{quote(object_key)}"
    endpoint = f"https://{host}{canonical_uri}"

    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(content).hexdigest()

    canonical_headers = (
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-content-sha256:{payload_hash}\n"
        f"x-amz-date:{amz_date}\n"
    )
    signed_headers = "content-type;host;x-amz-content-sha256;x-amz-date"
    canonical_request = (
        f"PUT\n{canonical_uri}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    )

    credential_scope = f"{date_stamp}/auto/s3/aws4_request"
    string_to_sign = (
        f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n"
        f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
    )
    signing_key = _get_r2_signature_key(s.r2_secret_access_key, date_stamp, "auto", "s3")
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization = (
        f"AWS4-HMAC-SHA256 Credential={s.r2_access_key_id}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    headers = {
        "Content-Type": content_type,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
        "Authorization": authorization,
    }

    with httpx.Client(timeout=15.0) as client:
        resp = client.put(endpoint, headers=headers, content=content)
        resp.raise_for_status()

    if s.r2_public_url:
        public_url = f"{s.r2_public_url.rstrip('/')}/{object_key}"
    else:
        public_url = presign_r2_get_url(object_key, expires_in=86400)
    return {
        "storage_path": f"r2://{s.r2_bucket_name}/{object_key}",
        "public_url": public_url,
        "adapter": "cloudflare_r2",
    }


def store_image(filename: str, content: bytes, content_type: str = "image/png") -> Dict[str, str]:
    """
    Store image bytes in Cloudflare Images, Cloudflare R2, or local disk fallback.
    """
    adapter = active_storage_adapter()
    if adapter == "cloudflare_images":
        return _upload_to_cloudflare_images(filename, content, content_type)
    if adapter == "cloudflare_r2":
        return _upload_to_cloudflare_r2(filename, content, content_type)

    s = get_settings()
    dest = Path(s.upload_dir) / filename
    dest.write_bytes(content)
    return {
        "storage_path": str(dest),
        "public_url": f"/uploads/{filename}",
        "adapter": "local_disk",
    }
