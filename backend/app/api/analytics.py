from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, STAFF, require_roles
from app.core.database import get_db
from app.models import Role, User
from app.services import analytics_service as svc

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
staff = require_roles(*STAFF)


@router.get("/filters")
def filters(db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.filters(db)


@router.get("/overview")
def overview(department: Optional[str] = None, batch: Optional[int] = None, db: Session = Depends(get_db),
             _: User = Depends(staff)):
    return svc.overview(db, department, batch)


@router.get("/departments")
def departments(batch: Optional[int] = None, db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.departments(db, batch)


@router.get("/skill-gaps")
def skill_gaps(department: Optional[str] = None, batch: Optional[int] = None, limit: int = Query(15, ge=1, le=50),
               db: Session = Depends(get_db), _: User = Depends(staff)):
    return svc.skill_gaps(db, department, batch, limit)


@router.get("/system")
def system(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))):
    return svc.system_counts(db)
