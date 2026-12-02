import io
import secrets
from pathlib import Path

from fastapi import UploadFile, status
from PIL import Image

from app.core.config import get_settings
from app.core.errors import AppError

IMAGE_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

DOC_MIME_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}


def ensure_upload_dir(subdir: str = "") -> Path:
    settings = get_settings()
    base = Path(settings.upload_dir)
    target = base / subdir if subdir else base
    target.mkdir(parents=True, exist_ok=True)
    return target


async def save_validated_file(
    upload: UploadFile,
    *,
    subdir: str,
    allow_pdf: bool = False,
) -> dict:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    allowed = DOC_MIME_TYPES if allow_pdf else IMAGE_MIME_TYPES

    content = await upload.read()
    if not content:
        raise AppError(
            code="EMPTY_FILE",
            message="Uploaded file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(content) > max_bytes:
        raise AppError(
            code="FILE_TOO_LARGE",
            message=f"File exceeds the {settings.max_upload_mb} MB limit.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    content_type = (upload.content_type or "").lower()
    if content_type not in allowed:
        raise AppError(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Unsupported file type '{content_type}'. Allowed: {', '.join(allowed.keys())}.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Verify real file content (magic bytes / Pillow image decode)
    if content_type == "application/pdf":
        if not content.startswith(b"%PDF-"):
            raise AppError(
                code="INVALID_PDF",
                message="File content is not a valid PDF document.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    else:
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
                fmt = (img.format or "").upper()
                if fmt not in {"JPEG", "PNG", "WEBP"}:
                    raise ValueError(f"Unexpected format {fmt}")
        except Exception as exc:
            raise AppError(
                code="INVALID_IMAGE",
                message="File content is not a valid JPG, PNG, or WEBP image.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

    ext = allowed[content_type]
    random_name = f"{secrets.token_hex(16)}{ext}"
    target_dir = ensure_upload_dir(subdir)
    full_path = target_dir / random_name
    full_path.write_bytes(content)

    return {
        "stored_filename": f"{subdir}/{random_name}" if subdir else random_name,
        "original_name": Path(upload.filename or f"upload{ext}").name[:200],
        "mime_type": content_type,
        "size_bytes": len(content),
    }


def resolve_stored_file(stored_filename: str) -> Path:
    settings = get_settings()
    base = Path(settings.upload_dir).resolve()
    candidate = (base / stored_filename).resolve()
    if not str(candidate).startswith(str(base)):
        raise AppError(
            code="INVALID_FILE_PATH",
            message="Invalid file reference.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not candidate.exists():
        raise AppError(
            code="FILE_NOT_FOUND",
            message="Requested file was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return candidate
