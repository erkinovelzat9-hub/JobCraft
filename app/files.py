"""Хранение загружаемых изображений (фото соискателей и логотипы компаний)."""
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app import config

# Сигнатуры поддерживаемых форматов: проверяем содержимое, а не расширение.
_SIGNATURES = (
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
)


def _detect(head: bytes) -> str | None:
    for sig, ext in _SIGNATURES:
        if head.startswith(sig):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


async def save_image(upload: UploadFile, kind: str) -> str:
    """Сохранить изображение в MEDIA_DIR/<kind>/ и вернуть публичный URL /media/..."""
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Файл больше {config.MAX_UPLOAD_MB} МБ")
    ext = _detect(data[:16])
    if ext is None:
        raise HTTPException(415, "Поддерживаются только изображения JPEG, PNG и WebP")
    folder = config.MEDIA_DIR / kind
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (folder / name).write_bytes(data)
    return f"/media/{kind}/{name}"


def delete_media(url: str | None) -> None:
    """Удалить ранее сохранённый файл по его URL (если он наш)."""
    if not url or not url.startswith("/media/"):
        return
    path = (config.MEDIA_DIR / url.removeprefix("/media/")).resolve()
    if config.MEDIA_DIR.resolve() in path.parents and path.is_file():
        path.unlink(missing_ok=True)


def ensure_media_dir() -> Path:
    config.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    return config.MEDIA_DIR
