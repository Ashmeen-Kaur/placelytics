from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models import Role, Student, User
from app.schemas.user import UserOut

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)

STAFF = (Role.ADMIN, Role.TPO, Role.FACULTY)
MANAGERS = (Role.ADMIN, Role.TPO)


def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    cred_exc = HTTPException(status.HTTP_401_UNAUTHORIZED, "Could not validate credentials",
                             headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise cred_exc
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise cred_exc
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise cred_exc
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action")
        return user
    return checker


def user_out(user: User) -> UserOut:
    out = UserOut.model_validate(user)
    out.student_pk = user.student.id if user.student else None
    return out


def own_student_pk(db: Session, user: User) -> Optional[int]:
    return db.scalar(select(Student.id).where(Student.user_id == user.id))


def ensure_student_access(db: Session, user: User, student_pk: int) -> Student:
    """STAFF may access any student. A STUDENT may only access their own record."""
    student = db.get(Student, student_pk)
    if user.role in STAFF:
        if not student:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found")
        return student
    if user.role == Role.STUDENT and student and student.user_id == user.id:
        return student
    raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only access your own student information")
