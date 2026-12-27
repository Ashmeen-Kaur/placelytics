"""Fixtures that need the web stack (FastAPI, SQLAlchemy, ...). Imported by conftest.py only when those packages exist."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (Assessment, Certification, Company, Project, Role, Skill, Student, StudentSkill,  # noqa: E402
                        User)
from ml.config import ASSESSMENT_CATEGORIES, DATASET_PATH, MODEL_PATH  # noqa: E402

PW = "Passw0rd!"
_HASH = hash_password(PW)


@pytest.fixture(scope="session")
def trained_model():
    """Make sure a LOADABLE model exists (generate data + train when missing or incompatible with installed libraries)."""
    from ml.inference import ModelNotAvailable, load_bundle
    try:
        load_bundle(MODEL_PATH)
        return MODEL_PATH
    except ModelNotAvailable:
        pass
    from scripts.generate_synthetic_data import generate
    from ml.config import FEATURE_COLUMNS, ID_COLUMN, TARGET
    if not DATASET_PATH.exists():
        _, ds = generate(42)
        DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
        ds[[ID_COLUMN, "department"] + FEATURE_COLUMNS + [TARGET]].to_csv(DATASET_PATH, index=False)
    from ml.training.train import main as train_main
    train_main()
    return MODEL_PATH


@pytest.fixture()
def db(trained_model):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    users = {}
    for key, role in (("admin", Role.ADMIN), ("tpo", Role.TPO), ("sa", Role.STUDENT), ("sb", Role.STUDENT)):
        u = User(name=key.upper(), email=f"{key}@test.dev", hashed_password=_HASH, role=role)
        session.add(u)
        users[key] = u
    session.flush()
    py, sql, dsa = Skill(name="Python", category="Programming"), Skill(name="SQL", category="Data"), Skill(name="DSA", category="CS")
    session.add_all([py, sql, dsa])
    a = Student(user_id=users["sa"].id, student_id="T-A", name="Alice Test", department="CSE", batch=2027, semester=7, cgpa=8.3)
    b = Student(user_id=users["sb"].id, student_id="T-B", name="Bob Test", department="CSE", batch=2027, semester=7, cgpa=6.0)
    session.add_all([a, b])
    session.flush()
    session.add_all([StudentSkill(student_id=a.id, skill_id=py.id, proficiency=80, target_level=85),
                     StudentSkill(student_id=a.id, skill_id=sql.id, proficiency=60, target_level=80),
                     StudentSkill(student_id=a.id, skill_id=dsa.id, proficiency=55, target_level=80),
                     StudentSkill(student_id=b.id, skill_id=py.id, proficiency=30, target_level=80)])
    for i, cat in enumerate(ASSESSMENT_CATEGORIES):
        for st, base in ((a, 80), (b, 45)):
            session.add(Assessment(student_id=st.id, assessment_type="QUIZ", category=cat, score=base + i, max_score=100,
                                   assessment_date=date(2026, 1 + i, 10)))
    session.add(Project(student_id=a.id, title="Demo API", description="x", technology_stack="FastAPI", quality_score=82))
    session.add(Certification(student_id=a.id, name="SQL Basics", issuer="Test", issue_date=date(2025, 5, 1)))
    session.add(Company(name="TestCo", industry="IT", role="Engineer", minimum_cgpa=7.5, required_skills=["Python", "SQL"],
                        preferred_skills=["DSA"], description="d"))
    session.commit()
    ids = {"a": a.id, "b": b.id}
    session.close()
    yield ids
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    return TestClient(app)


def auth(client, who: str) -> dict:
    r = client.post("/api/auth/login", json={"email": f"{who}@test.dev", "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
