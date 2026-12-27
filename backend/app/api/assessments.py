from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, ensure_student_access, own_student_pk, require_roles
from app.core.database import get_db
from app.models import Assessment, Role, Student, User
from app.schemas.common import Message
from app.schemas.student import AssessmentCreate, AssessmentOut, AssessmentUpdate
from app.services import readiness_service, student_service

router = APIRouter(prefix="/api/assessments", tags=["assessments"])
ASSESSORS = (Role.ADMIN, Role.TPO, Role.FACULTY)  # students cannot create/alter their own assessment scores


def _out(a: Assessment) -> AssessmentOut:
    out = AssessmentOut.model_validate(a)
    out.percentage = round(100.0 * a.score / a.max_score, 1)
    return out


@router.get("", response_model=List[AssessmentOut])
def list_assessments(student_id: Optional[int] = None, category: Optional[str] = None, limit: int = Query(500, le=2000),
                     db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    if user.role == Role.STUDENT:
        student_id = own_student_pk(db, user)
        if student_id is None:
            return []
    elif student_id is None:
        raise HTTPException(422, "student_id is required")
    else:
        ensure_student_access(db, user, student_id)
    stmt = select(Assessment).where(Assessment.student_id == student_id)
    if category:
        stmt = stmt.where(Assessment.category == category)
    stmt = stmt.order_by(Assessment.assessment_date.desc(), Assessment.id.desc()).limit(limit)
    return [_out(a) for a in db.scalars(stmt)]


@router.post("", response_model=AssessmentOut, status_code=201)
def create_assessment(body: AssessmentCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(*ASSESSORS))):
    if body.score > body.max_score:
        raise HTTPException(422, "score cannot exceed max_score")
    if not db.get(Student, body.student_id):
        raise HTTPException(404, "Student not found")
    a = Assessment(**body.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    readiness_service.refresh_after_change(db, body.student_id)
    return _out(a)


@router.patch("/{assessment_id}", response_model=AssessmentOut)
def update_assessment(assessment_id: int, body: AssessmentUpdate, db: Session = Depends(get_db),
                      _: User = Depends(require_roles(*ASSESSORS))):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    if a.score > a.max_score:
        db.rollback()
        raise HTTPException(422, "score cannot exceed max_score")
    db.commit()
    db.refresh(a)
    readiness_service.refresh_after_change(db, a.student_id)
    return _out(a)


@router.delete("/{assessment_id}", response_model=Message)
def delete_assessment(assessment_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    sid = a.student_id
    db.delete(a)
    db.commit()
    readiness_service.refresh_after_change(db, sid)
    return Message(detail="Assessment deleted")
