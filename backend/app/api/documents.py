from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.models import KnowledgeDocument, User
from app.schemas.common import Message
from app.services import rag_service

router = APIRouter(prefix="/api/documents", tags=["knowledge-documents"])


def _out(d: KnowledgeDocument):
    return {"id": d.id, "title": d.title, "source_type": d.source_type, "filename": d.filename, "chunk_count": d.chunk_count,
            "created_at": d.created_at.isoformat()}


@router.get("/source-types")
def source_types(_: User = Depends(get_current_user)):
    return rag_service.SOURCE_TYPES


@router.get("")
def list_documents(db: Session = Depends(get_db), _: User = Depends(require_roles(*STAFF))):
    return [_out(d) for d in db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()))]


@router.post("", status_code=201)
async def upload_document(title: str = Form(..., min_length=2, max_length=200), source_type: str = Form(...), file: UploadFile = File(...),
                          db: Session = Depends(get_db), user: User = Depends(require_roles(*MANAGERS))):
    data = await file.read(settings.MAX_DOCUMENT_MB * 1024 * 1024 + 1)
    return _out(rag_service.ingest(db, user, title, source_type, file.filename or "document.txt", data))


@router.delete("/{doc_id}", response_model=Message)
def delete_document(doc_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    rag_service.delete(db, doc_id)
    return Message(detail="Document and its indexed chunks were deleted")


@router.post("/reindex")
def reindex(db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    return {"chunks_indexed": rag_service.rebuild(db), "backend": settings.VECTOR_BACKEND}
