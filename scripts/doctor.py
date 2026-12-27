"""Diagnose a broken setup:  python -m scripts.doctor

Checks imports, configuration, database connectivity/tables/seed data, model files and (optionally) a live API.
Prints the REAL exception for each failing step so HTTP 500 errors can be traced to a root cause.
"""
import importlib
import sys
import traceback
import urllib.request


def step(name, fn):
    try:
        out = fn()
        print(f"[ OK ] {name}" + (f" - {out}" if out else ""))
        return True
    except Exception:
        print(f"[FAIL] {name}")
        traceback.print_exc()
        return False


def main():
    print("Python", sys.version.split()[0])
    for mod in ("fastapi", "sqlalchemy", "pydantic", "pydantic_settings", "jwt", "bcrypt", "pandas", "sklearn", "joblib", "pypdf", "httpx"):
        step(f"import {mod}", lambda m=mod: importlib.import_module(m) and "")
    for mod in ("shap", "xgboost", "faiss", "psycopg2"):
        try:
            importlib.import_module(mod); print(f"[ OK ] optional {mod}")
        except Exception:
            print(f"[skip] optional {mod} not installed")
    from app.core.config import settings
    print("DATABASE_URL =", settings.DATABASE_URL.split("@")[-1])
    from app.core.database import SessionLocal
    from sqlalchemy import func, select, text

    def db_ok():
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return "connected"
    if not step("database connection", db_ok):
        print("  -> If this is PostgreSQL: start it, or comment out DATABASE_URL in .env to use SQLite.")
        return
    from app.models import Student, User

    def seeded():
        with SessionLocal() as db:
            u = db.scalar(select(func.count()).select_from(User))
            s = db.scalar(select(func.count()).select_from(Student))
        if not u:
            raise RuntimeError("No users found. Run: python -m scripts.seed_db --reset")
        return f"{u} users, {s} students"
    step("tables + seed data", seeded)

    def login():
        from app.core.security import verify_password
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == "admin@placelytics.demo"))
            if not user:
                raise RuntimeError("admin@placelytics.demo missing")
            if not verify_password("Admin@123", user.hashed_password):
                raise RuntimeError("admin password hash does not verify")
        return "admin login credentials valid"
    step("demo login", login)

    def model():
        from ml.inference import load_bundle
        return load_bundle(settings.MODEL_PATH)["model_version"]
    step("ML model", model)
    for url in ("http://127.0.0.1:8000/api/health", "http://localhost:8000/api/health"):
        step(f"live API {url}", lambda u=url: urllib.request.urlopen(u, timeout=5).read().decode()[:80])


if __name__ == "__main__":
    main()
