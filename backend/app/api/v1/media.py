from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import require_founder
from app.core.errors import AppError
from app.db.models import Idea, IdeaMedia, User
from app.db.session import get_db
from app.services.file_storage import resolve_stored_file, save_validated_file

router = APIRouter(prefix="/media", tags=["media"])

MAX_IMAGES_PER_IDEA = 6


@router.post("/ideas/{idea_id}", status_code=status.HTTP_201_CREATED)
async def upload_idea_image(
    idea_id: int,
    file: UploadFile = File(...),
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    existing_count = db.query(IdeaMedia).filter(IdeaMedia.idea_id == idea.id).count()
    if existing_count >= MAX_IMAGES_PER_IDEA:
        raise AppError(
            code="MEDIA_LIMIT_REACHED",
            message=f"You can upload at most {MAX_IMAGES_PER_IDEA} images per idea.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    saved = await save_validated_file(file, subdir="idea_media", allow_pdf=False)
    media = IdeaMedia(
        idea_id=idea.id,
        file_path=saved["stored_filename"],
        original_name=saved["original_name"],
        mime_type=saved["mime_type"],
        size_bytes=saved["size_bytes"],
        sort_order=existing_count,
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return {
        "media": {
            "id": media.id,
            "url": f"/api/v1/media/ideas/{media.id}",
            "original_name": media.original_name,
            "mime_type": media.mime_type,
            "size_bytes": media.size_bytes,
        }
    }


@router.get("/ideas/{media_id}")
def serve_idea_image(media_id: int, db: Session = Depends(get_db)):
    media = db.get(IdeaMedia, media_id)
    if not media:
        raise AppError(
            code="MEDIA_NOT_FOUND",
            message="Image not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    path = resolve_stored_file(media.file_path)
    return FileResponse(path, media_type=media.mime_type)


@router.delete("/ideas/{media_id}")
def delete_idea_image(
    media_id: int,
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    media = db.get(IdeaMedia, media_id)
    if not media:
        raise AppError(
            code="MEDIA_NOT_FOUND",
            message="Image not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    idea = db.get(Idea, media.idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="FORBIDDEN", message="Not allowed.", status_code=status.HTTP_403_FORBIDDEN
        )
    db.delete(media)
    db.commit()
    return {"deleted": True}
