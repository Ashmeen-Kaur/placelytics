from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import STAFF, ensure_student_access, require_roles
from app.api.projects import _resolve_student
from app.core.database import get_db
from app.models import Certification, Role, User
from app.schemas.common import Message
from app.schemas.student import CertificationCreate, CertificationOut, CertificationUpdate
from app.services import readiness_service

router = APIRouter(prefix="/api/certifications", tags=["certifications"])


@router.get("", response_model=List[CertificationOut])
def list_certifications(student_id: Optional[int] = None, db: Session = Depends(get_db),
                        user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    pk = _resolve_student(db, user, student_id)
    return list(db.scalars(select(Certification).where(Certification.student_id == pk).order_by(Certification.id)))


@router.post("", response_model=CertificationOut, status_code=201)
def create_certification(body: CertificationCreate, db: Session = Depends(get_db),
                         user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    pk = _resolve_student(db, user, body.student_id)
    c = Certification(student_id=pk, name=body.name, issuer=body.issuer, issue_date=body.issue_date)
    db.add(c)
    db.commit()
    db.refresh(c)
    readiness_service.refresh_after_change(db, pk)
    return c


def _owned(db: Session, user: User, cert_id: int) -> Certification:
    c = db.get(Certification, cert_id)
    if not c:
        raise HTTPException(404, "Certification not found")
    ensure_student_access(db, user, c.student_id)
    return c


@router.patch("/{cert_id}", response_model=CertificationOut)
def update_certification(cert_id: int, body: CertificationUpdate, db: Session = Depends(get_db),
                         user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    c = _owned(db, user, cert_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return c


@router.delete("/{cert_id}", response_model=Message)
def delete_certification(cert_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    c = _owned(db, user, cert_id)
    sid = c.student_id
    db.delete(c)
    db.commit()
    readiness_service.refresh_after_change(db, sid)
    return Message(detail="Certification deleted")
