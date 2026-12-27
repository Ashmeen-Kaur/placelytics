"""Document ingestion + retrieval (documents are untrusted data, never instructions)."""
import os
from threading import Lock
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DocumentChunk, KnowledgeDocument, User
from app.services import rag_logic
from app.services import resume_logic as rl

SOURCE_TYPES = ["company_requirements", "job_description", "policy", "interview_prep", "skill_definition", "guideline"]
_lock = Lock()
_state: Dict = {"key": None, "index": None}


def _extract(filename: str, data: bytes):
    ext = os.path.splitext(filename.lower())[1]
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise HTTPException(415, "The file is not a valid PDF.")
        try:
            return [(i + 1, t) for i, t in enumerate(rl.extract_pdf_pages(data))]
        except rl.ExtractionError as exc:
            raise HTTPException(422, str(exc))
    if ext in (".txt", ".md"):
        try:
            return [(None, data.decode("utf-8"))]
        except UnicodeDecodeError:
            raise HTTPException(415, "Text files must be UTF-8 encoded.")
    raise HTTPException(415, "Supported document types: PDF, TXT, MD.")


def ingest(db: Session, user: User, title: str, source_type: str, filename: str, data: bytes) -> KnowledgeDocument:
    if source_type not in SOURCE_TYPES:
        raise HTTPException(422, f"source_type must be one of {SOURCE_TYPES}")
    if len(data) > settings.MAX_DOCUMENT_MB * 1024 * 1024:
        raise HTTPException(413, f"The file is larger than {settings.MAX_DOCUMENT_MB} MB.")
    chunks = rag_logic.chunk_pages(_extract(filename, data))
    if not chunks:
        raise HTTPException(422, "No readable text could be extracted from this document (scanned PDFs need OCR, which is not implemented).")
    doc = KnowledgeDocument(title=title.strip()[:200], source_type=source_type, filename=os.path.basename(filename)[:255],
                            uploaded_by=user.id, chunk_count=len(chunks))
    db.add(doc)
    db.flush()
    for i, c in enumerate(chunks):
        db.add(DocumentChunk(document_id=doc.id, chunk_index=i, page=c["page"], text=c["text"]))
    db.commit()
    db.refresh(doc)
    return doc


def delete(db: Session, doc_id: int) -> None:
    doc = db.get(KnowledgeDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    db.commit()


def _get_index(db: Session) -> rag_logic.VectorIndex:
    key = (db.scalar(select(func.count(DocumentChunk.id))) or 0, db.scalar(select(func.max(DocumentChunk.id))) or 0)
    with _lock:
        if _state["key"] != key or _state["index"] is None:     # rebuild whenever chunks were added/removed
            rows = db.execute(select(DocumentChunk, KnowledgeDocument).join(KnowledgeDocument, KnowledgeDocument.id == DocumentChunk.document_id)).all()
            items = [{"chunk_id": c.id, "document_id": d.id, "title": d.title, "source_type": d.source_type, "page": c.page, "text": c.text}
                     for c, d in rows]
            _state["index"] = rag_logic.VectorIndex(settings.VECTOR_BACKEND).fit(items)
            _state["key"] = key
        return _state["index"]


def rebuild(db: Session) -> int:
    with _lock:
        _state["key"] = None
    return len(_get_index(db).items)


def retrieve(db: Session, query: str, k: int = 4, source_types: Optional[List[str]] = None) -> List[Dict]:
    allow = (lambda it: it["source_type"] in source_types) if source_types else None
    return [{"n": i + 1, "document_id": h["document_id"], "title": h["title"], "source_type": h["source_type"], "page": h["page"],
             "snippet": h["text"][:300], "text": h["text"], "score": h["score"]}
            for i, h in enumerate(_get_index(db).search(query, k=k, allow=allow))]
