from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, require_founder, require_verified_user, require_verifier
from app.core.errors import AppError
from app.db.models import Document, DocumentReview, Idea, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.file_storage import resolve_stored_file, save_validated_file
from app.services.notifications import send_notification

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentReviewRequest(BaseModel):
    decision: Literal["approved", "rejected", "reupload_requested"]
    note: str | None = Field(default=None, max_length=1000)


@router.post("/ideas/{idea_id}", status_code=status.HTTP_201_CREATED)
async def upload_compliance_document(
    idea_id: int,
    doc_type: str = Form(...),
    rule_id: int | None = Form(default=None),
    file: UploadFile = File(...),
    user: User = Depends(require_founder),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea or idea.founder_id != user.id:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    saved = await save_validated_file(file, subdir="compliance_docs", allow_pdf=True)
    doc = Document(
        idea_id=idea.id,
        founder_id=user.id,
        rule_id=rule_id,
        doc_type=doc_type.strip()[:120],
        stored_filename=saved["stored_filename"],
        original_name=saved["original_name"],
        mime_type=saved["mime_type"],
        size_bytes=saved["size_bytes"],
        status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {
        "document": {
            "id": doc.id,
            "idea_id": doc.idea_id,
            "rule_id": doc.rule_id,
            "doc_type": doc.doc_type,
            "original_name": doc.original_name,
            "mime_type": doc.mime_type,
            "size_bytes": doc.size_bytes,
            "status": doc.status,
            "created_at": doc.created_at.isoformat(),
        }
    }


@router.get("/ideas/{idea_id}")
def list_idea_documents(
    idea_id: int,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    idea = db.get(Idea, idea_id)
    if not idea:
        raise AppError(
            code="IDEA_NOT_FOUND", message="Idea not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if idea.founder_id != user.id and user.role not in ("super_admin", "verifier"):
        raise AppError(
            code="FORBIDDEN",
            message="Not allowed to view these documents.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    docs = (
        db.query(Document)
        .filter(Document.idea_id == idea_id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": d.id,
                "idea_id": d.idea_id,
                "rule_id": d.rule_id,
                "doc_type": d.doc_type,
                "original_name": d.original_name,
                "mime_type": d.mime_type,
                "size_bytes": d.size_bytes,
                "status": d.status,
                "reviewer_note": d.reviewer_note,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ]
    }


@router.get("/{doc_id}/download")
def download_document_authorized(
    doc_id: int,
    user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise AppError(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if doc.founder_id != user.id and user.role not in ("super_admin", "verifier"):
        raise AppError(
            code="FORBIDDEN",
            message="You do not have permission to access this private document.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    path = resolve_stored_file(doc.stored_filename)
    return FileResponse(path, media_type=doc.mime_type, filename=doc.original_name)


@router.get("/queue")
def verifier_document_queue(
    doc_status: str = "pending",
    page: int = 1,
    page_size: int = 20,
    _verifier: User = Depends(require_verifier),
    db: Session = Depends(get_db),
):
    q = db.query(Document).filter(Document.status == doc_status)
    total = q.count()
    docs = (
        q.order_by(Document.created_at.asc())
        .offset((max(1, page) - 1) * min(50, page_size))
        .limit(min(50, page_size))
        .all()
    )
    ideas = {
        i.id: i.title for i in db.query(Idea).filter(Idea.id.in_([d.idea_id for d in docs])).all()
    }
    users = {
        u.id: u.full_name
        for u in db.query(User).filter(User.id.in_([d.founder_id for d in docs])).all()
    }
    return {
        "items": [
            {
                "id": d.id,
                "idea_id": d.idea_id,
                "idea_title": ideas.get(d.idea_id, f"Idea #{d.idea_id}"),
                "founder_name": users.get(d.founder_id, f"User #{d.founder_id}"),
                "doc_type": d.doc_type,
                "original_name": d.original_name,
                "mime_type": d.mime_type,
                "size_bytes": d.size_bytes,
                "status": d.status,
                "reviewer_note": d.reviewer_note,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/{doc_id}/review")
def review_document(
    doc_id: int,
    payload: DocumentReviewRequest,
    request: Request,
    verifier: User = Depends(require_verifier),
    db: Session = Depends(get_db),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise AppError(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if payload.decision in ("rejected", "reupload_requested") and not (payload.note or "").strip():
        raise AppError(
            code="NOTE_REQUIRED",
            message="Please include a clear reason for rejection or re-upload request.",
            status_code=status.HTTP_400_BAD_REQUEST,
            fields={"note": "Reason is required"},
        )

    doc.status = payload.decision
    doc.reviewer_note = payload.note
    db.add(
        DocumentReview(
            document_id=doc.id,
            reviewer_id=verifier.id,
            decision=payload.decision,
            note=payload.note,
        )
    )
    founder = db.get(User, doc.founder_id)
    if founder:
        send_notification(
            db,
            user=founder,
            event_type=f"document_{payload.decision}",
            title=f"Document '{doc.doc_type}' {payload.decision.replace('_', ' ')}",
            body=payload.note or f"Your document '{doc.original_name}' was reviewed.",
            link_url=f"/founder/ideas/{doc.idea_id}/compliance",
        )
    record_audit(
        db,
        verifier.id,
        f"document_{payload.decision}",
        "documents",
        doc.id,
        {"note": payload.note, "doc_type": doc.doc_type},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"document_id": doc.id, "status": doc.status, "reviewer_note": doc.reviewer_note}
