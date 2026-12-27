from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, ensure_student_access, get_current_user, require_roles
from app.core.database import get_db
from app.models import Company, CompanyApplication, Role, Student, User
from app.repositories.snapshots import latest_snapshot_map
from app.schemas.common import Message
from app.schemas.company import (CompanyCreate, CompanyFit, CompanyOut, CompanyUpdate, MatchList, OutcomeOut,
                                 OutcomeUpdate)
from app.services import company_service, student_service

router = APIRouter(prefix="/api/companies", tags=["companies"])


@router.get("", response_model=List[CompanyOut])
def list_companies(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return list(db.scalars(select(Company).order_by(Company.name)))


@router.post("", response_model=CompanyOut, status_code=201)
def create_company(body: CompanyCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    if db.scalar(select(Company).where(Company.name == body.name)):
        raise HTTPException(409, "A company with this name already exists")
    c = Company(**body.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


@router.get("/fit/{student_pk}", response_model=List[CompanyFit])
def company_fit(student_pk: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    """Eligibility + match score of one student against every company."""
    ensure_student_access(db, user, student_pk)
    student = student_service.load_student(db, student_pk)
    snap = latest_snapshot_map(db, [student_pk]).get(student_pk)
    return company_service.fit_for_student(db, student, snap.readiness_score if snap else None)


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(company_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    c = db.get(Company, company_id)
    if not c:
        raise HTTPException(404, "Company not found")
    return c


@router.patch("/{company_id}", response_model=CompanyOut)
def update_company(company_id: int, body: CompanyUpdate, db: Session = Depends(get_db),
                   _: User = Depends(require_roles(*MANAGERS))):
    c = db.get(Company, company_id)
    if not c:
        raise HTTPException(404, "Company not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A company with this name already exists")
    db.refresh(c)
    return c


@router.delete("/{company_id}", response_model=Message)
def delete_company(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    c = db.get(Company, company_id)
    if not c:
        raise HTTPException(404, "Company not found")
    try:
        db.delete(c)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Company has recorded placements and cannot be deleted")
    return Message(detail="Company deleted")


@router.get("/{company_id}/matches", response_model=MatchList)
def company_matches(company_id: int, only_eligible: bool = True, current_only: bool = True,
                    min_match: float = Query(0, ge=0, le=100), limit: int = Query(100, ge=1, le=500),
                    db: Session = Depends(get_db), _: User = Depends(require_roles(*STAFF))):
    c = db.get(Company, company_id)
    if not c:
        raise HTTPException(404, "Company not found")
    res = company_service.match_students(db, c, only_eligible=only_eligible, current_only=current_only,
                                         min_match=min_match, limit=limit)
    return MatchList(company=CompanyOut.model_validate(c), **res)


@router.get("/{company_id}/applications", response_model=List[OutcomeOut])
def list_outcomes(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*STAFF))):
    """Recorded application outcomes. These are reporting records, not verified training labels."""
    rows = db.execute(select(CompanyApplication, Student).join(Student, Student.id == CompanyApplication.student_id)
                      .where(CompanyApplication.company_id == company_id).order_by(CompanyApplication.applied_at.desc()).limit(500)).all()
    return [OutcomeOut(student_id=s.id, student_name=s.name, student_code=s.student_id, status=a.status,
                       applied_at=a.applied_at.isoformat()) for a, s in rows]


@router.put("/{company_id}/applications/{student_pk}", response_model=OutcomeOut)
def record_outcome(company_id: int, student_pk: int, body: OutcomeUpdate, db: Session = Depends(get_db),
                   _: User = Depends(require_roles(*MANAGERS))):
    c, s = db.get(Company, company_id), db.get(Student, student_pk)
    if not c or not s:
        raise HTTPException(404, "Company or student not found")
    app_row = db.scalar(select(CompanyApplication).where(CompanyApplication.company_id == company_id,
                                                         CompanyApplication.student_id == student_pk))
    if app_row:
        app_row.status = body.status
    else:
        app_row = CompanyApplication(company_id=company_id, student_id=student_pk, status=body.status)
        db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return OutcomeOut(student_id=s.id, student_name=s.name, student_code=s.student_id, status=app_row.status,
                      applied_at=app_row.applied_at.isoformat())
