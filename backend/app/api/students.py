from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, ensure_student_access, own_student_pk, require_roles
from app.core.database import get_db
from app.models import Role, User
from app.schemas.common import Message, Page
from app.schemas.student import (QuickAddRequest, QuickAddResult, AssessmentOut, CertificationOut, ProjectOut, StudentCreate, StudentFull,
                                 StudentListItem, StudentOut, StudentSkillOut, StudentUpdate)
from app.api.skills import skill_rows
from app.services import quick_add_service, readiness_service, student_service
from app.models import Student

router = APIRouter(prefix="/api/students", tags=["students"])


@router.get("", response_model=Page[StudentListItem])
def list_students(search: Optional[str] = None, department: Optional[str] = None, batch: Optional[int] = None,
                  band: Optional[str] = Query(None, pattern="^(Placement Ready|Developing|Needs Support)$"),
                  min_readiness: Optional[float] = Query(None, ge=0, le=100),
                  max_readiness: Optional[float] = Query(None, ge=0, le=100), placed: Optional[bool] = None,
                  sort: str = Query("name", pattern="^(name|student_id|department|batch|cgpa|readiness|probability)$"),
                  order: str = Query("asc", pattern="^(asc|desc)$"), page: int = Query(1, ge=1),
                  page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db),
                  _: User = Depends(require_roles(*STAFF))):
    items, total = student_service.list_students(db, search=search, department=department, batch=batch, band=band,
                                                 min_readiness=min_readiness, max_readiness=max_readiness, placed=placed,
                                                 sort=sort, order=order, page=page, page_size=page_size)
    return Page(items=items, total=total, page=page, page_size=page_size, pages=student_service.pages(total, page_size))


@router.post("/quick-add", response_model=QuickAddResult, status_code=201)
def quick_add_student(body: QuickAddRequest, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    """Register a student with assessment scores and skills in one transaction and return readiness, prediction,
    SHAP explanation, company fit and recommendations (TPO / Admin)."""
    return quick_add_service.quick_add(db, body)


@router.get("/me", response_model=StudentOut)
def my_student(db: Session = Depends(get_db), user: User = Depends(require_roles(Role.STUDENT))):
    pk = own_student_pk(db, user)
    if pk is None:
        raise HTTPException(404, "No student profile is linked to this account")
    return db.get(Student, pk)


@router.post("", response_model=StudentOut, status_code=201)
def create_student(body: StudentCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    return student_service.create_student(db, body)


@router.get("/{student_pk}", response_model=StudentOut)
def get_student(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    return ensure_student_access(db, user, student_pk)


@router.get("/{student_pk}/full", response_model=StudentFull)
def get_student_full(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    ensure_student_access(db, user, student_pk)
    st = student_service.load_student(db, student_pk)
    return StudentFull(
        student=StudentOut.model_validate(st), skills=skill_rows(st),
        assessments=[_assessment_out(a) for a in sorted(st.assessments, key=lambda a: a.assessment_date, reverse=True)],
        projects=[ProjectOut.model_validate(p) for p in st.projects],
        certifications=[CertificationOut.model_validate(c) for c in st.certifications])


def _assessment_out(a) -> AssessmentOut:
    out = AssessmentOut.model_validate(a)
    out.percentage = round(100.0 * a.score / a.max_score, 1)
    return out


@router.patch("/{student_pk}", response_model=StudentOut)
def update_student(student_pk: int, body: StudentUpdate, db: Session = Depends(get_db),
                   _: User = Depends(require_roles(*MANAGERS))):
    st = student_service.load_student(db, student_pk)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(st, k, v)
    student_service.refresh_completeness(db, st)
    db.commit()
    readiness_service.refresh_after_change(db, student_pk)
    db.refresh(st)
    return st


@router.delete("/{student_pk}", response_model=Message)
def delete_student(student_pk: int, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))):
    st = db.get(Student, student_pk)
    if not st:
        raise HTTPException(404, "Student not found")
    db.delete(st)
    db.commit()
    return Message(detail="Student deleted")
