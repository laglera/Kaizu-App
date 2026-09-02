"""Cliente de almacenamiento de evidencia (S3/R2), ADR-003.

Reglas que este módulo hace cumplir (DECISIONS.md §6.1):
  - bucket privado: nunca se devuelve una URL pública, solo firmada y de vida corta;
  - se guarda la *clave* del objeto, no la URL (`HabitLog.evidencia_key`);
  - cifrado en reposo activado en la subida;
  - el borrado de cuenta debe borrar objetos, no solo filas -> `delete_prefix`.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

import boto3
from botocore.config import Config

from app.core.config import settings

if TYPE_CHECKING:  # pragma: no cover
    from mypy_boto3_s3.client import S3Client

logger = logging.getLogger(__name__)

MediaKind = Literal["photo", "video", "text"]

_CONTENT_TYPES: dict[str, MediaKind] = {
    "image/jpeg": "photo",
    "image/png": "photo",
    "image/webp": "photo",
    "image/heic": "photo",
    "video/mp4": "video",
    "video/quicktime": "video",
}


@lru_cache
def get_client() -> S3Client:
    return boto3.client(
        "s3",
        endpoint_url=settings.STORAGE_ENDPOINT_URL,
        region_name=settings.STORAGE_REGION,
        aws_access_key_id=settings.STORAGE_ACCESS_KEY_ID or None,
        aws_secret_access_key=settings.STORAGE_SECRET_ACCESS_KEY or None,
        config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
    )


def build_evidence_key(user_id: int | str, habit_log_id: int | str, filename: str) -> str:
    """Clave opaca por usuario. El prefijo por usuario permite el borrado en cascada real."""
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"evidence/{user_id}/{habit_log_id}/{uuid4().hex}.{suffix}"


def build_avatar_key(user_id: int | str, filename: str) -> str:
    """Avatar bajo su propio prefijo por usuario, igual que la evidencia.

    Prefijo separado porque tienen políticas distintas: la evidencia se retiene 90 días y
    el avatar vive mientras viva la cuenta. El borrado de cuenta barre los dos.
    """
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"avatars/{user_id}/{uuid4().hex}.{suffix}"


def validate_avatar(content_type: str, size_bytes: int) -> None:
    """El avatar es visible para el compañero (Fase 2): solo imagen, y pequeña."""
    if _CONTENT_TYPES.get(content_type) != "photo":
        raise ValueError(f"El avatar tiene que ser una imagen, no {content_type}")
    if size_bytes > settings.MAX_AVATAR_BYTES:
        raise ValueError(
            f"El avatar de {size_bytes} bytes supera el límite de {settings.MAX_AVATAR_BYTES}"
        )


def delete_object(key: str) -> None:
    get_client().delete_object(Bucket=settings.STORAGE_BUCKET, Key=key)


def user_prefixes(user_id: int | str) -> tuple[str, ...]:
    """Todo lo que hay que borrar del bucket al borrar una cuenta (RGPD, ADR-007)."""
    return (f"evidence/{user_id}/", f"avatars/{user_id}/")


def validate_media(content_type: str, size_bytes: int) -> MediaKind:
    """Valida tipo y tamaño contra los límites de §6.2. Lanza ValueError si no cumple."""
    kind = _CONTENT_TYPES.get(content_type)
    if kind is None:
        raise ValueError(f"Tipo de archivo no admitido: {content_type}")
    limit = settings.MAX_PHOTO_BYTES if kind == "photo" else settings.MAX_VIDEO_BYTES
    if size_bytes > limit:
        raise ValueError(f"Archivo de {size_bytes} bytes supera el límite de {limit} para {kind}")
    return kind


def upload_bytes(key: str, data: bytes, content_type: str) -> str:
    get_client().put_object(
        Bucket=settings.STORAGE_BUCKET,
        Key=key,
        Body=data,
        ContentType=content_type,
        ServerSideEncryption="AES256",
    )
    return key


def get_bytes(key: str) -> bytes:
    """Descarga un objeto entero a memoria.

    Lo usa la verificación de plausibilidad de Fase 4, que necesita la imagen delante para
    mandarla al modelo. Es la única lectura del bucket que no pasa por una URL firmada, y
    ocurre solo en el worker: en el camino de una petición web nunca hace falta el fichero,
    solo el enlace (ADR-003).
    """
    respuesta = get_client().get_object(Bucket=settings.STORAGE_BUCKET, Key=key)
    return respuesta["Body"].read()


def signed_url(key: str, ttl_seconds: int | None = None) -> str:
    return get_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.STORAGE_BUCKET, "Key": key},
        ExpiresIn=ttl_seconds or settings.STORAGE_SIGNED_URL_TTL_SECONDS,
    )


def delete_prefix(prefix: str) -> int:
    """Borra todos los objetos bajo un prefijo. Usado en el borrado de cuenta (RGPD)."""
    client = get_client()
    deleted = 0
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=settings.STORAGE_BUCKET, Prefix=prefix):
        objects = [{"Key": o["Key"]} for o in page.get("Contents", [])]
        if not objects:
            continue
        client.delete_objects(Bucket=settings.STORAGE_BUCKET, Delete={"Objects": objects})
        deleted += len(objects)
    logger.info("Objetos borrados del bucket", extra={"prefix": prefix, "count": deleted})
    return deleted


def health() -> bool:
    """True si el bucket responde. No se llama en el health check público (coste por request)."""
    try:
        get_client().head_bucket(Bucket=settings.STORAGE_BUCKET)
        return True
    except Exception:  # noqa: BLE001 — cualquier fallo aquí significa "no disponible"
        logger.warning("Bucket de evidencia no accesible", exc_info=True)
        return False
