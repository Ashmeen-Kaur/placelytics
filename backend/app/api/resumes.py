from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import STAFF, ensure_student_access, own_student_pk, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import RateLimiter
from app.models import Resume, ResumeAnalysis, Role, User
from app.schemas.common import Message
from app.services import resume_service as svc
from app.services.llm.provider import LLMError, LLMUnavailable, get_llm, llm_status

router = APIRouter(prefix="/api/resumes", tags=["resumes"])
ALLOWED = (*STAFF, Role.STUDENT)
llm_limiter = RateLimiter(lambda: settings.ASSISTANT_RATE_LIMIT_PER_HOUR)


def _resume(db: Session, user: User, resume_id: int) -> Resume:
    r = db.get(Resume, resume_id)
    if not r:
        raise HTTPException(404, "Resume not found")
    ensure_student_access(db, user, r.student_id)
    return r


@router.post("", status_code=201)
async def upload_resume(file: UploadFile = File(...), student_id: Optional[int] = Form(None), db: Session = Depends(get_db),
                        user: User = Depends(require_roles(*ALLOWED))):
    if user.role == Role.STUDENT:
        pk = own_student_pk(db, user)
        if pk is None:
            raise HTTPException(404, "No student profile is linked to this account")
    else:
        if student_id is None:
            raise HTTPException(422, "student_id is required")
        pk = student_id
    student = ensure_student_access(db, user, pk)
    data = await file.read(settings.MAX_RESUME_MB * 1024 * 1024 + 1)   # never read more than the limit + 1 byte
    return svc.upload(db, student, file.filename or "resume.pdf", file.content_type or "", data)


@router.get("")
def list_resumes(student_id: Optional[int] = None, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    pk = own_student_pk(db, user) if user.role == Role.STUDENT else student_id
    if pk is None:
        raise HTTPException(422, "student_id is required")
    ensure_student_access(db, user, pk)
    out = []
    for r in db.scalars(select(Resume).where(Resume.student_id == pk).order_by(Resume.uploaded_at.desc())):
        latest = db.scalar(select(ResumeAnalysis).where(ResumeAnalysis.resume_id == r.id).order_by(ResumeAnalysis.created_at.desc()).limit(1))
        out.append(svc.out(r, latest))
    return out


@router.post("/{resume_id}/analyze")
def analyze(resume_id: int, company_id: Optional[int] = None, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    return svc.analysis_out(svc.analyze(db, _resume(db, user, resume_id), company_id))


@router.get("/{resume_id}/analyses")
def analyses(resume_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    _resume(db, user, resume_id)
    rows = db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.resume_id == resume_id).order_by(ResumeAnalysis.created_at.desc()).limit(20))
    return [svc.analysis_out(a) for a in rows]


@router.post("/analyses/{analysis_id}/llm-feedback")
def llm_feedback(analysis_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    """Optional AI-written feedback based ONLY on the extracted analysis. Stored separately from the rule-based scores."""
    a = db.get(ResumeAnalysis, analysis_id)
    if not a:
        raise HTTPException(404, "Analysis not found")
    _resume(db, user, a.resume_id)
    status = llm_status()
    if not status["available"]:
        raise HTTPException(503, status["message"])
    llm_limiter.check(("resume-llm", user.id))
    r = a.result
    prompt = (f"Target: {a.target_label or 'general'}\nRule-based scores: {r['scores']}\nRequired skills found: {r['required_found']}\n"
              f"Missing: {r['required_missing']}\nWeakly evidenced: {r['weakly_evidenced']}\nSections found: {a.parsed['sections_found']}\n"
              f"Rule-based suggestions: {r['suggestions']}")
    try:
        a.llm_feedback = get_llm().complete(
            "You give brief, practical resume feedback to a student. Use ONLY the analysis provided. Never invent experience, skills "
            "or achievements the student does not have. Maximum 150 words.", prompt, max_tokens=400)
    except (LLMError, LLMUnavailable) as exc:
        raise HTTPException(502, str(exc))
    db.commit()
    return svc.analysis_out(a)


@router.delete("/{resume_id}", response_model=Message)
def delete_resume(resume_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*ALLOWED))):
    svc.delete(db, _resume(db, user, resume_id))
    return Message(detail="Resume and its analyses were deleted")


@router.post("/purge-expired")
def purge(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))):
    return {"deleted": svc.purge_expired(db), "retention_days": settings.RESUME_RETENTION_DAYS}
