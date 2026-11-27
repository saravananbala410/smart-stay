"""Store tenant attachments, with optional Cloudinary storage for photos."""

import logging
import os
from pathlib import Path
from uuid import uuid4

import cloudinary.uploader
from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from app.models import TenantAttachment

logger = logging.getLogger(__name__)
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
MAX_FILE_SIZE = 8 * 1024 * 1024
STORE_UPLOADS_IN_DATABASE = os.getenv("UPLOAD_STORAGE") == "database"

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", ""),
    api_key=os.getenv("CLOUDINARY_API_KEY", ""),
    api_secret=os.getenv("CLOUDINARY_API_SECRET", ""),
)


async def read_attachment(file: UploadFile, *, pdf: bool) -> tuple[bytes, str]:
    contents = await file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Attachments must be 8 MB or smaller")
    if pdf:
        if contents.startswith(b"%PDF-"):
            return contents, "pdf"
        raise HTTPException(status_code=422, detail="Aadhaar attachment must be a PDF")
    if contents.startswith(b"\xff\xd8\xff"):
        return contents, "jpg"
    if contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return contents, "png"
    if contents.startswith(b"RIFF") and contents[8:12] == b"WEBP":
        return contents, "webp"
    raise HTTPException(status_code=422, detail="Choose a JPEG, PNG or WebP photo")


async def save_attachment(attachment: tuple[bytes, str], folder: str) -> str:
    contents, extension = attachment
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "")
    if folder == "photos" and cloud_name and cloud_name != "your_cloud_name":
        try:
            result = await run_in_threadpool(
                cloudinary.uploader.upload, contents, folder="smartstay/photos", resource_type="image",
            )
            return result["secure_url"]
        except Exception as exc:
            logger.warning("Cloudinary photo upload failed: %s", type(exc).__name__)

    path = UPLOAD_DIR / folder / f"{uuid4()}.{extension}"
    await run_in_threadpool(path.write_bytes, contents)
    return f"{folder}/{path.name}"


def attachment_key(stored_url: str, folder: str) -> str:
    relative = stored_url.lstrip("/").removeprefix("uploads/")
    name = Path(relative).name
    if relative != f"{folder}/{name}" or name in ("", ".", ".."):
        raise HTTPException(status_code=404, detail="Attachment not found")
    return relative


def database_attachment(attachment: tuple[bytes, str], folder: str) -> TenantAttachment:
    contents, extension = attachment
    return TenantAttachment(key=f"{folder}/{uuid4()}.{extension}", content=contents)


def local_attachment_path(key: str) -> Path:
    path = UPLOAD_DIR / key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Attachment not found")
    return path
