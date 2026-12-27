from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import MANAGERS, require_roles
from app.core.database import get_db
from app.models import Company, Role, User
from app.services import csv_logic, data_io_service as svc

router = APIRouter(prefix="/api", tags=["import-export"])


class CommitBody(BaseModel):
    token: str


@router.get("/import/schemas")
def schemas(_: User = Depends(require_roles(Role.ADMIN, Role.TPO))):
    return {k: {"required": list(v["required"]), "optional": list(v["optional"]), "unique": v["unique"], "references": v.get("refs", {})}
            for k, v in csv_logic.SPECS.items()}


@router.post("/import/commit")
def commit(body: CommitBody, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.ADMIN, Role.TPO))):
    return svc.commit(db, body.token, user.id)


@router.post("/import/{kind}/preview")
async def preview(kind: str, file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(require_roles(Role.ADMIN, Role.TPO))):
    content = await file.read(csv_logic.MAX_BYTES + 1)
    return svc.preview(db, kind, content, user.id)


def _csv(body: str, name: str) -> Response:
    return Response(body, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export/students.csv")
def export_students(db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    return _csv(svc.export_students(db), "student_readiness.csv")


@router.get("/export/skill-gaps.csv")
def export_gaps(department: Optional[str] = None, batch: Optional[int] = None, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    return _csv(svc.export_skill_gaps(db, department, batch), "skill_gaps.csv")


@router.get("/export/company-matches/{company_id}.csv")
def export_matches(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(*MANAGERS))):
    c = db.get(Company, company_id)
    if not c:
        raise HTTPException(404, "Company not found")
    return _csv(svc.export_company_matches(db, c), f"matches_{c.id}.csv")
