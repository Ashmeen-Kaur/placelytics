import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api import (analytics, assessments, assistant, auth, certifications, companies, data_io, documents, interventions, ml,
                     projects, readiness, recommendations, resumes, skills, students, users)
from app.core.config import DEFAULT_SECRET, settings
from app.core.logging import setup_logging

setup_logging()
log = logging.getLogger("placelytics")

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0-first-half",
    description="AI-powered campus placement intelligence (decision support). Demo data is SYNTHETIC.",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth, users, students, skills, assessments, projects, certifications, companies, readiness, analytics, ml,
          recommendations, resumes, documents, assistant, interventions, data_io):
    app.include_router(r.router)


@app.on_event("startup")
def _startup():
    if settings.JWT_SECRET == DEFAULT_SECRET:
        log.warning("JWT_SECRET is the development default. Set a strong JWT_SECRET in .env for any real deployment.")


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "service": settings.APP_NAME, "data": "SYNTHETIC DEMO DATA"}


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})


@app.exception_handler(IntegrityError)
async def integrity_handler(_: Request, exc: IntegrityError):
    log.warning("Integrity error: %s", exc.orig)
    return JSONResponse(status_code=409, content={"detail": "The request conflicts with existing data."})


@app.exception_handler(SQLAlchemyError)
async def db_handler(_: Request, exc: SQLAlchemyError):
    log.exception("Database error")
    return JSONResponse(status_code=500, content={"detail": "A database error occurred. Please try again."})


@app.exception_handler(Exception)
async def unhandled_handler(_: Request, exc: Exception):
    log.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
