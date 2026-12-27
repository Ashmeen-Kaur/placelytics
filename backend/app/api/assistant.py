from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import STAFF, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.ratelimit import RateLimiter
from app.models import Role, User
from app.services import assistant_service
from app.services.llm.provider import llm_status

router = APIRouter(prefix="/api/assistant", tags=["assistant"])
limiter = RateLimiter(lambda: settings.ASSISTANT_RATE_LIMIT_PER_HOUR)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.get("/status")
def status(_: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    return llm_status()


@router.post("/ask")
def ask(body: Ask, db: Session = Depends(get_db), user: User = Depends(require_roles(*STAFF, Role.STUDENT))):
    limiter.check(("assistant", user.id))
    return assistant_service.answer(db, user, body.question)
