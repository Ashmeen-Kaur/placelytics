"""Resume upload, storage, analysis and deletion. Files live on private disk storage and are never served by URL."""
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Company, Resume, ResumeAnalysis, Skill, Student
from app.services import resume_logic as rl

MIN_TEXT_CHARS = 50


def _dir(student_pk: int) -> Path:
    d = Path(settings.RESUME_DIR) / str(student_pk)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(resume: Resume) -> Path:
    base = Path(settings.RESUME_DIR).resolve()
    p = (base / str(resume.student_id) / resume.stored_name).resolve()
    if base not in p.parents:           # defence in depth against path tricks
        raise HTTPException(400, "Invalid file location")
    return p


def _catalog(db: Session):
    return [s.name for s in db.scalars(select(Skill))]


def out(r: Resume, latest: Optional[ResumeAnalysis] = None) -> Dict:
    return {"id": r.id, "student_id": r.student_id, "filename": r.original_filename, "size_bytes": r.size_bytes, "pages": r.page_count,
            "text_chars": r.text_chars, "extraction_status": r.extraction_status, "extraction_message": r.extraction_message,
            "uploaded_at": r.uploaded_at.isoformat(), "latest_overall": latest.overall if latest else None}


def analysis_out(a: ResumeAnalysis) -> Dict:
    return {"id": a.id, "resume_id": a.resume_id, "company_id": a.company_id, "target": a.target_label, "overall": a.overall,
            "result": a.result, "parsed": a.parsed, "llm_feedback": a.llm_feedback, "created_at": a.created_at.isoformat(),
            "labels": {"result": "Rule-based text analysis (not an ML prediction)",
                       "llm_feedback": "AI-generated feedback (separate from the scores)" if a.llm_feedback else None}}


def _run_analysis(db: Session, resume: Resume, pages, company: Optional[Company]) -> ResumeAnalysis:
    parsed = rl.parse_resume("\n".join(pages), _catalog(db))
    target = {"required": company.required_skills or [], "preferred": company.preferred_skills or [], "label": company.name} if company else None
    result = rl.score_resume(parsed, target)
    a = ResumeAnalysis(resume_id=resume.id, company_id=company.id if company else None,
                       target_label=f"{company.name} - {company.role}" if company else None, overall=result["overall"],
                       result=result, parsed=parsed)
    db.add(a)
    return a


def upload(db: Session, student: Student, filename: str, content_type: str, data: bytes) -> Dict:
    limit = settings.MAX_RESUME_MB * 1024 * 1024
    if not filename.lower().endswith(".pdf") or content_type not in ("application/pdf", "application/octet-stream", ""):
        raise HTTPException(415, "Only PDF resumes are accepted.")
    if len(data) > limit:
        raise HTTPException(413, f"The file is larger than {settings.MAX_RESUME_MB} MB.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(415, "The file is not a valid PDF.")
    try:
        pages = rl.extract_pdf_pages(data)
    except rl.ExtractionError as exc:
        raise HTTPException(422, str(exc))
    text = "\n".join(pages)
    stored = f"{uuid.uuid4().hex}.pdf"
    status, message = "OK", None
    if len(text.strip()) < MIN_TEXT_CHARS:
        status, message = "EMPTY", ("No readable text was found. This is probably a scanned or image-only PDF; OCR is not implemented, "
                                    "so please upload a text-based PDF (export from Word/Google Docs).")
    (_dir(student.id) / stored).write_bytes(data)
    r = Resume(student_id=student.id, original_filename=os.path.basename(filename)[:255], stored_name=stored, size_bytes=len(data),
               page_count=len(pages), text_chars=len(text.strip()), extraction_status=status, extraction_message=message)
    db.add(r)
    db.flush()
    latest = None
    if status == "OK":
        latest = _run_analysis(db, r, pages, None)
        student.resume_score = latest.overall           # rule-based resume score feeds the profile (documented)
    db.commit()
    db.refresh(r)
    return out(r, latest)


def analyze(db: Session, resume: Resume, company_id: Optional[int]) -> ResumeAnalysis:
    if resume.extraction_status != "OK":
        raise HTTPException(422, resume.extraction_message or "This resume has no extractable text.")
    company = db.get(Company, company_id) if company_id else None
    if company_id and not company:
        raise HTTPException(404, "Company not found")
    try:
        pages = rl.extract_pdf_pages(_path(resume).read_bytes())
    except FileNotFoundError:
        raise HTTPException(410, "The stored file is no longer available. Please upload the resume again.")
    except rl.ExtractionError as exc:
        raise HTTPException(422, str(exc))
    a = _run_analysis(db, resume, pages, company)
    db.commit()
    db.refresh(a)
    return a


def delete(db: Session, resume: Resume) -> None:
    try:
        _path(resume).unlink(missing_ok=True)
    except OSError:
        pass
    student = db.get(Student, resume.student_id)
    db.delete(resume)
    db.flush()
    if student:
        last = db.scalar(select(ResumeAnalysis).join(Resume, Resume.id == ResumeAnalysis.resume_id)
                         .where(Resume.student_id == student.id, ResumeAnalysis.company_id.is_(None))
                         .order_by(ResumeAnalysis.created_at.desc()).limit(1))
        student.resume_score = last.overall if last else 0.0
    db.commit()


def purge_expired(db: Session) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.RESUME_RETENTION_DAYS)
    old = db.scalars(select(Resume).where(Resume.uploaded_at < cutoff)).all()
    for r in old:
        delete(db, r)
    return len(old)
