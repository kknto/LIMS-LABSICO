"""storage: abstracción de almacenamiento de archivos (PDFs, evidencias).

- `local` (por defecto): guarda bajo `data/reports` (o `STORAGE_DIR`). Suficiente
  para despliegues single-instance y desarrollo.
- `s3` (compatible con S3 / Cloudflare R2): requiere `S3_BUCKET`, `S3_ENDPOINT`,
  `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` y opcional `S3_PUBLIC_BASE_URL`
  para URLs públicas. Resuelve la persistencia efímera del filesystem de Render.
"""

import os
from pathlib import Path

STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").strip().lower()
LOCAL_STORAGE_DIR = Path(os.getenv("STORAGE_DIR", "data/reports"))

_s3_client = None


def _safe_local_path(key: str) -> Path:
    root = LOCAL_STORAGE_DIR.resolve()
    path = (root / key).resolve()
    if path != root and root not in path.parents:
        raise ValueError("Ruta de almacenamiento inválida")
    return path


def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        import boto3
        _s3_client = boto3.client(
            "s3",
            endpoint_url=os.getenv("S3_ENDPOINT"),
            region_name=os.getenv("S3_REGION", "auto"),
            aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY"),
        )
    return _s3_client


def storage_save(key: str, data: bytes, content_type: str | None = None) -> str:
    if STORAGE_BACKEND == "s3":
        extra = {"ContentType": content_type} if content_type else {}
        _get_s3_client().put_object(Bucket=os.getenv("S3_BUCKET"), Key=key, Body=data, **extra)
        return key
    path = _safe_local_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)


def storage_open(key: str) -> bytes | None:
    if not key:
        return None
    if STORAGE_BACKEND == "s3":
        try:
            obj = _get_s3_client().get_object(Bucket=os.getenv("S3_BUCKET"), Key=key)
            return obj["Body"].read()
        except Exception:
            return None
    path = Path(key).resolve()
    root = LOCAL_STORAGE_DIR.resolve()
    if path != root and root not in path.parents:
        return None
    if not path.exists():
        return None
    return path.read_bytes()


def storage_public_url(key: str) -> str | None:
    if not key:
        return None
    if STORAGE_BACKEND == "s3":
        base = os.getenv("S3_PUBLIC_BASE_URL")
        return f"{base.rstrip('/')}/{key}" if base else None
    return None


def storage_remove(key: str) -> None:
    if not key:
        return
    if STORAGE_BACKEND == "s3":
        try:
            _get_s3_client().delete_object(Bucket=os.getenv("S3_BUCKET"), Key=key)
        except Exception:
            pass
        return
    path = Path(key).resolve()
    root = LOCAL_STORAGE_DIR.resolve()
    if path != root and root not in path.parents:
        return
    if path.exists():
        path.unlink(missing_ok=True)
