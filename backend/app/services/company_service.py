"""Transparent, configurable company eligibility and matching (decision support, never automatic decisions).

Eligibility (gate)  = CGPA >= company minimum AND >= 50% of required skills present (skill present = proficiency >= 40).
Match score (0-100) = 100 * sum_i( w_i * component_i ), components in 0..1:
    skills       0.7 * required-skill ratio + 0.3 * preferred-skill ratio  (required only if no preferred skills are listed)
    assessments  mean assessment % in categories mapped to the company's required skills (overall average if none map)
    projects     share of required skills mentioned in the student's project titles / stacks / descriptions
    readiness    student's readiness score / 100 (latest snapshot)
    cgpa         CGPA / 10
Default weights: skills .35, assessments .20, projects .10, readiness .25, cgpa .10. A company may override them
(Company.scoring_weights; normalised to sum 1). meets_readiness reports whether Company.minimum_readiness is satisfied.
"""
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import Company, Student, StudentSkill
from app.repositories.snapshots import latest_snapshot_map
from app.services.recommendation_logic import SKILL_CATEGORY

SKILL_PRESENT_LEVEL = 40.0
MIN_REQUIRED_RATIO = 0.5
DEFAULT_WEIGHTS = {"skills": 0.35, "assessments": 0.20, "projects": 0.10, "readiness": 0.25, "cgpa": 0.10}
WEIGHTS = DEFAULT_WEIGHTS   # kept for older imports


def weights_for(company: Company) -> Dict[str, float]:
    w = {**DEFAULT_WEIGHTS, **{k: float(v) for k, v in (company.scoring_weights or {}).items() if k in DEFAULT_WEIGHTS and float(v) >= 0}}
    total = sum(w.values()) or 1.0
    return {k: v / total for k, v in w.items()}


def _assessment_pcts(student: Student) -> Dict[str, List[float]]:
    out: Dict[str, List[float]] = {}
    for a in student.assessments:
        out.setdefault(a.category, []).append(100.0 * a.score / a.max_score)
    return out


def evaluate(company: Company, student: Student, readiness: Optional[float]) -> Dict:
    have = {s.skill.name.lower(): s.proficiency for s in student.skills}
    present = lambda name: have.get(name.lower(), 0.0) >= SKILL_PRESENT_LEVEL
    req, pref = list(company.required_skills or []), list(company.preferred_skills or [])
    req_ok = [s for s in req if present(s)]
    req_missing = [s for s in req if not present(s)]
    pref_ok = [s for s in pref if present(s)]
    req_ratio = len(req_ok) / len(req) if req else 1.0
    pref_ratio = len(pref_ok) / len(pref) if pref else 0.0
    skill_match = (0.7 * req_ratio + 0.3 * pref_ratio) if pref else req_ratio

    pcts = _assessment_pcts(student)
    mapped = [c for c in (SKILL_CATEGORY.get(s) for s in req) if c]
    pool = [p for c in mapped for p in pcts.get(c, [])] or [p for ps in pcts.values() for p in ps]
    assess = (sum(pool) / len(pool) / 100.0) if pool else 0.0
    ptext = " ".join(f"{p.title} {p.technology_stack} {p.description}" for p in student.projects).lower()
    proj_hits = [s for s in req if s.lower() in ptext]
    project_rel = (len(proj_hits) / len(req)) if req else 0.0

    cgpa_ok = student.cgpa >= company.minimum_cgpa
    eligible = cgpa_ok and req_ratio >= MIN_REQUIRED_RATIO
    min_ready = company.minimum_readiness or 0.0
    meets_readiness = (readiness is not None and readiness >= min_ready) if min_ready > 0 else True
    w = weights_for(company)
    comps = {"skills": skill_match, "assessments": assess, "projects": project_rel,
             "readiness": (readiness or 0.0) / 100.0, "cgpa": student.cgpa / 10.0}
    overall = 100.0 * sum(w[k] * comps[k] for k in comps)
    breakdown = {k: {"component": round(100 * comps[k], 1), "weight": round(w[k], 3), "points": round(100 * w[k] * comps[k], 1)} for k in comps}

    reasons: List[str] = []
    if eligible:
        reasons.append(f"Eligible because CGPA ({student.cgpa:.2f}) meets the {company.minimum_cgpa:.2f} requirement "
                       f"and {len(req_ok)}/{len(req)} required skills are present.")
    else:
        why = []
        if not cgpa_ok:
            why.append(f"CGPA {student.cgpa:.2f} is below the {company.minimum_cgpa:.2f} requirement")
        if req_ratio < MIN_REQUIRED_RATIO:
            why.append(f"only {len(req_ok)}/{len(req)} required skills are present (at least 50% needed)")
        reasons.append("Not eligible because " + " and ".join(why) + ".")
    if req_missing:
        reasons.append("Missing required skills: " + ", ".join(req_missing) + ".")
    if pref:
        reasons.append(f"{len(pref_ok)}/{len(pref)} preferred skills present" + (f" ({', '.join(pref_ok)})." if pref_ok else "."))
    if min_ready > 0:
        reasons.append(f"Readiness {'meets' if meets_readiness else 'is below'} the company's minimum of {min_ready:.0f}"
                       + (f" (student: {readiness:.1f})." if readiness is not None else " (no readiness snapshot yet)."))
    elif readiness is not None:
        reasons.append(f"Readiness score is {readiness:.1f}.")
    reasons.append(f"Assessment readiness {100 * assess:.0f}/100; project relevance {100 * project_rel:.0f}/100.")

    improvements = []
    if not cgpa_ok:
        improvements.append(f"CGPA is {company.minimum_cgpa - student.cgpa:.2f} below the requirement; this cannot be changed quickly.")
    improvements += [f"Build working proficiency (>= {SKILL_PRESENT_LEVEL:.0f}) in {s}." for s in req_missing]
    improvements += [f"Show {s} in a project." for s in req_ok if s not in proj_hits][:2]
    if not meets_readiness:
        improvements.append(f"Raise the readiness score towards {min_ready:.0f}.")
    return {
        "student_id": student.id, "student_code": student.student_id, "student_name": student.name, "department": student.department,
        "batch": student.batch, "cgpa": student.cgpa, "eligible": eligible, "cgpa_ok": cgpa_ok,
        "required_matched": req_ok, "required_missing": req_missing, "preferred_matched": pref_ok,
        "required_ratio": round(req_ratio, 3), "preferred_ratio": round(pref_ratio, 3), "skill_match": round(skill_match * 100, 1),
        "assessment_readiness": round(100 * assess, 1), "project_relevance": round(100 * project_rel, 1),
        "meets_readiness": meets_readiness, "minimum_readiness": min_ready, "readiness_score": readiness,
        "overall_match": round(overall, 1), "breakdown": breakdown, "reasons": reasons, "improvements": improvements,
    }


def _students_with_data(db: Session, current_only: bool) -> List[Student]:
    stmt = select(Student).options(selectinload(Student.skills).selectinload(StudentSkill.skill), selectinload(Student.assessments),
                                   selectinload(Student.projects))
    if current_only:
        stmt = stmt.where(Student.batch > settings.HISTORICAL_BATCH_MAX)
    return list(db.scalars(stmt))


def match_students(db: Session, company: Company, *, only_eligible: bool = True, current_only: bool = True,
                   min_match: float = 0.0, limit: int = 100) -> Dict:
    students = _students_with_data(db, current_only)
    snaps = latest_snapshot_map(db, [s.id for s in students])
    results = [evaluate(company, s, snaps[s.id].readiness_score if s.id in snaps else None) for s in students]
    eligible_count = sum(1 for r in results if r["eligible"])
    if only_eligible:
        results = [r for r in results if r["eligible"]]
    results = [r for r in results if r["overall_match"] >= min_match]
    # deterministic ranking: score desc, then CGPA desc, then name/id for stable ties
    results.sort(key=lambda r: (-r["overall_match"], -r["cgpa"], r["student_name"], r["student_id"]))
    for i, r in enumerate(results, 1):
        r["rank"] = i
    return {"total_candidates": len(students), "eligible_count": eligible_count, "weights": weights_for(company),
            "matches": results[:limit]}


def fit_for_student(db: Session, student: Student, readiness: Optional[float]) -> List[Dict]:
    out = [{"company": c, "match": evaluate(c, student, readiness)} for c in db.scalars(select(Company).order_by(Company.name))]
    out.sort(key=lambda x: (-x["match"]["overall_match"], x["company"].name))
    return out
