"""Seed the database with SYNTHETIC DEMO DATA.

Prerequisites:
    python -m scripts.generate_synthetic_data     # creates data/synthetic/*.csv
    python -m ml.training.train                   # (recommended) so readiness snapshots can be created
Run:
    python -m scripts.seed_db [--reset]
"""
from __future__ import annotations

import argparse
from pathlib import Path
from datetime import date, datetime, time, timedelta, timezone

import pandas as pd
from sqlalchemy import select

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import (Assessment, Certification, Company, CompanyApplication, DocumentChunk, Intervention, InterventionParticipant,
                        KnowledgeDocument, Placement, Project, ReadinessSnapshot, Role, Skill, Student, StudentSkill, User)
from ml.config import FEATURE_COLUMNS
from ml.features import compute_features
from ml.inference import ModelNotAvailable, load_bundle, prediction_label
from ml.readiness import compute_readiness
from scripts.generate_synthetic_data import ANCHOR, OUT_DIR

DEMO_USERS = [
    ("System Admin", "admin@placelytics.demo", "Admin@123", Role.ADMIN),
    ("Priya Sharma (TPO)", "tpo@placelytics.demo", "Tpo@12345", Role.TPO),
    ("Dr. Rakesh Verma (Faculty)", "faculty@placelytics.demo", "Faculty@123", Role.FACULTY),
]
STUDENT_PASSWORD = "Student@123"


def read(name: str) -> pd.DataFrame:
    path = OUT_DIR / f"{name}.csv"
    if not path.exists():
        raise SystemExit(f"{path} not found. Run: python -m scripts.generate_synthetic_data")
    return pd.read_csv(path)


def at(d: date, hour: int = 12) -> datetime:
    return datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="drop and recreate all tables first")
    ap.add_argument("--if-empty", action="store_true", help="exit quietly (success) if data already exists")
    args = ap.parse_args()
    if args.reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            if args.if_empty:
                print("Database already seeded - nothing to do.")
                return
            raise SystemExit("Database already contains data. Re-run with --reset to rebuild it.")

        students_df, skills_df = read("students"), read("skills")
        print("Seeding SYNTHETIC DEMO DATA ...")
        for name, email, pw, role in DEMO_USERS:
            db.add(User(name=name, email=email, hashed_password=hash_password(pw), role=role))
        shared_hash = hash_password(STUDENT_PASSWORD)  # one hash reused: demo only, keeps seeding fast
        users = {}
        for r in students_df.itertuples():
            u = User(name=r.name, email=r.email, hashed_password=shared_hash, role=Role.STUDENT)
            db.add(u)
            users[r.student_id] = u
        db.flush()

        skill_by_name = {}
        for r in skills_df.itertuples():
            s = Skill(name=r.name, category=r.category)
            db.add(s)
            skill_by_name[r.name] = s
        company_by_name = {}
        for r in read("companies").itertuples():
            c = Company(name=r.name, industry=r.industry, role=r.role, minimum_cgpa=float(r.minimum_cgpa),
                        minimum_readiness=float(getattr(r, "minimum_readiness", 0) or 0),
                        required_skills=r.required_skills.split("|"), preferred_skills=r.preferred_skills.split("|"),
                        description=r.description)
            db.add(c)
            company_by_name[r.name] = c
        student_by_code = {}
        for r in students_df.itertuples():
            st = Student(user_id=users[r.student_id].id, student_id=r.student_id, name=r.name, department=r.department,
                         batch=int(r.batch), semester=int(r.semester), cgpa=float(r.cgpa), resume_score=float(r.resume_score))
            db.add(st)
            student_by_code[r.student_id] = st
        db.flush()

        for r in read("student_skills").itertuples():
            db.add(StudentSkill(student_id=student_by_code[r.student_id].id, skill_id=skill_by_name[r.skill].id,
                                proficiency=float(r.proficiency), target_level=float(r.target_level)))
        for r in read("assessments").itertuples():
            db.add(Assessment(student_id=student_by_code[r.student_id].id, assessment_type=r.assessment_type,
                              category=r.category, score=float(r.score), max_score=float(r.max_score),
                              assessment_date=date.fromisoformat(r.assessment_date)))
        for r in read("projects").itertuples():
            db.add(Project(student_id=student_by_code[r.student_id].id, title=r.title, description=r.description,
                           technology_stack=r.technology_stack, quality_score=float(r.quality_score)))
        for r in read("certifications").itertuples():
            db.add(Certification(student_id=student_by_code[r.student_id].id, name=r.name, issuer=r.issuer,
                                 issue_date=date.fromisoformat(r.issue_date)))
        for r in read("applications").itertuples():
            db.add(CompanyApplication(student_id=student_by_code[r.student_id].id, company_id=company_by_name[r.company].id,
                                      status=r.status, applied_at=at(date.fromisoformat(r.applied_at))))
        for r in read("placements").itertuples():
            db.add(Placement(student_id=student_by_code[r.student_id].id, company_id=company_by_name[r.company].id,
                             role=r.role, package=float(r.package), placement_date=date.fromisoformat(r.placement_date)))
        db.commit()
        print(f"  {len(students_df)} students, {len(skills_df)} skills, 15 companies and related records inserted")

        # ---- training interventions (SYNTHETIC): link real pre/post assessment rows ----
        lookup = {}
        for a in db.scalars(select(Assessment).where(Assessment.assessment_type.in_(["INTERVENTION_PRE", "INTERVENTION_POST"]))):
            lookup[(a.student_id, a.category, a.assessment_type, a.assessment_date)] = a.id
        ivs = {}
        for r in read("interventions").itertuples():
            iv = Intervention(name=r.name, description=r.description, skill_category=r.skill_category,
                              department=(r.department if isinstance(r.department, str) and r.department else None),
                              start_date=date.fromisoformat(r.start_date), end_date=date.fromisoformat(r.end_date))
            db.add(iv)
            ivs[r.name] = iv
        db.flush()
        n_part = 0
        for r in read("intervention_participants").itertuples():
            sid = student_by_code[r.student_id].id
            db.add(InterventionParticipant(
                intervention_id=ivs[r.intervention].id, student_id=sid, completed=bool(r.completed), attendance_pct=float(r.attendance_pct),
                pre_assessment_id=lookup.get((sid, r.category, "INTERVENTION_PRE", date.fromisoformat(r.pre_date))),
                post_assessment_id=lookup.get((sid, r.category, "INTERVENTION_POST", date.fromisoformat(r.post_date)))))
            n_part += 1
        db.commit()
        print(f"  {len(ivs)} interventions with {n_part} participants")

        # ---- sample knowledge documents for the RAG assistant (SYNTHETIC SAMPLES) ----
        from app.services import rag_logic
        kdir = Path(__file__).resolve().parent.parent / "data" / "knowledge"
        types = {"placement_eligibility_policy": "policy", "one_offer_policy": "policy", "sql_interview_preparation": "interview_prep",
                 "dsa_preparation_roadmap": "interview_prep", "communication_skills_guidelines": "guideline",
                 "nimbus_systems_job_description": "job_description", "resume_guidelines": "guideline", "training_programme_policy": "policy"}
        for f in sorted(kdir.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").replace(" (SYNTHETIC SAMPLE)", "").strip()
            chunks = rag_logic.chunk_pages([(None, text)])
            doc = KnowledgeDocument(title=title, source_type=types.get(f.stem, "guideline"), filename=f.name, chunk_count=len(chunks))
            db.add(doc)
            db.flush()
            for i, c in enumerate(chunks):
                db.add(DocumentChunk(document_id=doc.id, chunk_index=i, page=c["page"], text=c["text"]))
        db.commit()
        print("  knowledge documents indexed for the assistant")

        # ---- readiness snapshots (audit trail) ----
        try:
            bundle = load_bundle()
        except ModelNotAvailable:
            print("  ! Model not trained yet - skipping readiness snapshots. After training run:\n"
                  "    python -m scripts.recalculate_snapshots")
            bundle = None
        from app.services.student_service import load_student, student_profile
        rows, meta = [], []
        for st in db.scalars(select(Student)).all():
            full = load_student(db, st.id)
            profile = student_profile(full)
            cert_dates = [c.issue_date for c in full.certifications]
            current = st.batch > settings.HISTORICAL_BATCH_MAX
            cutoffs = [ANCHOR - timedelta(days=d) for d in (270, 180, 90, 0)] if current else [date(st.batch - 1, 12, 15)]
            for i, cut in enumerate(cutoffs):
                p = dict(profile)
                p["certification_count"] = sum(1 for d in cert_dates if d is None or d <= cut)
                feats = compute_features(p, as_of=cut)
                n_assess = sum(1 for a in profile["assessments"] if a["date"] <= cut)
                if n_assess < (6 if current else 1) and i != len(cutoffs) - 1:
                    continue
                if i == len(cutoffs) - 1:
                    st.profile_completeness = feats["profile_completeness"]
                rows.append((st.id, feats, cut, i))
        if bundle is not None:
            X = pd.DataFrame([{c: f[c] for c in FEATURE_COLUMNS} for _, f, _, _ in rows], columns=FEATURE_COLUMNS).astype(float)
            probs = bundle["pipeline"].predict_proba(X)[:, 1]
            for (sid, feats, cut, i), p in zip(rows, probs):
                clean = {k: (None if v is None or v != v else float(v)) for k, v in feats.items()}
                db.add(ReadinessSnapshot(student_id=sid, readiness_score=compute_readiness(clean)["score"],
                                         prediction_probability=float(p), prediction_label=prediction_label(float(p)),
                                         model_version=bundle["model_version"], feature_snapshot=clean,
                                         created_at=at(cut, 12) + timedelta(minutes=sid % 50)))
            print(f"  {len(rows)} readiness snapshots created with model {bundle['model_version']}")
        db.commit()
        from app.services import model_service
        model_service.ensure_registered(db)

    print("\nDone. Demo logins (DEVELOPMENT/DEMO ONLY):")
    for name, email, pw, role in DEMO_USERS:
        print(f"  {role:8s} {email:28s} {pw}")
    print(f"  STUDENT  student001@placelytics.demo   {STUDENT_PASSWORD}   (student001 ... student450)")


if __name__ == "__main__":
    main()
