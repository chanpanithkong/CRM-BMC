from datetime import datetime, timezone
import hashlib
import hmac
import logging
from pathlib import Path
import httpx

from app.core.config import get_settings
from app.core.exceptions import AppException

log = logging.getLogger("crm.api")
BUCKET = "crm-uploads"
REGION = "us-east-1"


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _s3_headers(method: str, host: str, path: str, payload: bytes, access_key: str, secret_key: str, content_type: str = "") -> dict[str, str]:
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()

    headers_map = {"host": host, "x-amz-content-sha256": payload_hash, "x-amz-date": amz_date}
    if content_type:
        headers_map["content-type"] = content_type
    signed_keys = sorted(headers_map.keys())
    canonical_headers = "".join(f"{k}:{headers_map[k]}\n" for k in signed_keys)
    signed_headers = ";".join(signed_keys)

    canonical_req = f"{method}\n{path}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    scope = f"{date_stamp}/{REGION}/s3/aws4_request"
    str_to_sign = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canonical_req.encode('utf-8')).hexdigest()}"

    k_date = _sign(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _sign(k_date, REGION)
    k_svc = _sign(k_region, "s3")
    k_sign = _sign(k_svc, "aws4_request")
    sig = hmac.new(k_sign, str_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    headers_map["Authorization"] = f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={signed_headers}, Signature={sig}"
    return headers_map


def _connection() -> tuple[str, str] | None:
    s = get_settings()
    if not (s.MINIO_ENDPOINT and s.MINIO_ACCESS_KEY and s.MINIO_SECRET_KEY):
        return None
    return "https" if s.MINIO_ENDPOINT.startswith("https://") else "http", s.MINIO_ENDPOINT.split("://")[-1].rstrip("/")


async def _call(client: httpx.AsyncClient, method: str, path: str, data: bytes = b"", content_type: str = "") -> httpx.Response:
    s = get_settings()
    scheme, host = _connection() or ("", "")
    headers = _s3_headers(method, host, path, data, s.MINIO_ACCESS_KEY, s.MINIO_SECRET_KEY, content_type)
    return await client.request(method, f"{scheme}://{host}{path}", content=data, headers=headers)


def _unavailable(problem: object) -> AppException:
    log.error("File storage unavailable: %s", problem)
    return AppException(503, "STORAGE_UNAVAILABLE", "File storage is not available. Nothing was saved; try again in a moment.", "កន្លែងផ្ទុកឯកសារមិនដំណើរការទេ។ គ្មានអ្វីត្រូវបានរក្សាទុកទេ សូមព្យាយាមម្តងទៀតបន្តិចក្រោយមក។")


async def store_object(object_key: str, data: bytes, content_type: str) -> str:
    """Save to the configured object storage, or to UPLOAD_DIR when none is configured.

    A failing object storage is an error: a file quietly kept elsewhere would miss every backup.
    """
    if _connection():
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await _call(client, "PUT", f"/{BUCKET}/{object_key}", data, content_type)
                if resp.status_code == 404:  # first file ever: the bucket does not exist yet
                    await _call(client, "PUT", f"/{BUCKET}")
                    resp = await _call(client, "PUT", f"/{BUCKET}/{object_key}", data, content_type)
        except httpx.HTTPError as exc:
            raise _unavailable(type(exc).__name__) from exc
        if not resp.is_success:
            raise _unavailable(f"HTTP {resp.status_code}")
        return "MINIO"
    target = Path(get_settings().UPLOAD_DIR) / object_key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return "LOCAL"


async def load_object(object_key: str, storage_backend: str) -> bytes | None:
    """None only when the file does not exist."""
    if storage_backend != "MINIO":
        path = Path(get_settings().UPLOAD_DIR) / object_key
        return path.read_bytes() if path.exists() else None
    if not _connection():
        raise _unavailable("not configured")
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await _call(client, "GET", f"/{BUCKET}/{object_key}")
    except httpx.HTTPError as exc:
        raise _unavailable(type(exc).__name__) from exc
    if resp.status_code == 404:
        return None
    if not resp.is_success:
        raise _unavailable(f"HTTP {resp.status_code}")
    return resp.content


async def delete_object(object_key: str, storage_backend: str) -> None:
    if storage_backend != "MINIO":
        (Path(get_settings().UPLOAD_DIR) / object_key).unlink(missing_ok=True)
        return
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await _call(client, "DELETE", f"/{BUCKET}/{object_key}")
    if resp.status_code != 404:
        resp.raise_for_status()
