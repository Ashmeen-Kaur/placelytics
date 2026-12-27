"""Feature engineering shared by dataset generation, seeding and the backend.

Input is a plain-dict "profile" so the same function works on CSV-generated
data and on SQLAlchemy objects converted by the backend.

profile = {
  "cgpa": float,
  "resume_score": float (0-100, 0 = no resume),
  "assessments": [{"category": str, "score": float, "max_score": float, "date": date}],
  "projects": [{"quality_score": float}],
  "certification_count": int,
  "skills": [{"name": str, "proficiency": float}],
}
"""
from __future__ import annotations

from datetime import date
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional

from ml.config import ASSESSMENT_CATEGORIES, CATEGORY_TO_FEATURE, FEATURE_COLUMNS

WORKING_PROFICIENCY = 40.0   # a skill counts towards skill_count at/above this level
RECENT_N = 5                 # "recent" = last 5 assessments chronologically


def _pct(a: Dict[str, Any]) -> float:
    return 100.0 * float(a["score"]) / float(a["max_score"])


def _sorted(assessments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(assessments, key=lambda a: a.get("date") or date.min)


def profile_completeness(profile: Dict[str, Any]) -> float:
    """Eight equally weighted completeness checks -> 0..100."""
    cats = {a["category"] for a in profile.get("assessments", [])}
    working = [s for s in profile.get("skills", []) if s["proficiency"] > 0]
    checks = [
        (profile.get("cgpa") or 0) > 0,
        len(working) >= 5,
        len(profile.get("projects", [])) >= 1,
        len(profile.get("projects", [])) >= 2,
        profile.get("certification_count", 0) >= 1,
        len(cats) >= 4,
        len(cats) == len(ASSESSMENT_CATEGORIES),
        (profile.get("resume_score") or 0) > 0,
    ]
    return round(100.0 * sum(checks) / len(checks), 1)


def compute_features(profile: Dict[str, Any], as_of: Optional[date] = None) -> Dict[str, Optional[float]]:
    """Return the model feature dict. Missing evidence is None (imputed by the model pipeline)."""
    assessments = _sorted(profile.get("assessments", []))
    if as_of is not None:
        assessments = [a for a in assessments if a.get("date") is None or a["date"] <= as_of]
    p = dict(profile)
    p["assessments"] = assessments

    feats: Dict[str, Optional[float]] = {c: None for c in FEATURE_COLUMNS}
    feats["cgpa"] = float(profile.get("cgpa") or 0.0)

    for cat, fname in CATEGORY_TO_FEATURE.items():
        vals = [_pct(a) for a in assessments if a["category"] == cat]
        feats[fname] = round(mean(vals), 2) if vals else None

    projects = profile.get("projects", [])
    feats["project_quality"] = round(mean(x["quality_score"] for x in projects), 2) if projects else 0.0
    feats["resume_score"] = float(profile.get("resume_score") or 0.0)
    feats["certification_count"] = float(profile.get("certification_count", 0))
    feats["skill_count"] = float(sum(1 for s in profile.get("skills", []) if s["proficiency"] >= WORKING_PROFICIENCY))

    pcts = [_pct(a) for a in assessments]
    if pcts:
        feats["assessment_average"] = round(mean(pcts), 2)
        feats["assessment_consistency"] = round(max(0.0, 100.0 - pstdev(pcts)), 2)  # 100 = very consistent
        feats["recent_assessment_average"] = round(mean(pcts[-RECENT_N:]), 2)
        k = max(1, int(round(len(pcts) * 0.3)))
        feats["improvement_rate"] = round(mean(pcts[-k:]) - mean(pcts[:k]), 2) if len(pcts) >= 2 else 0.0
    else:
        feats["assessment_average"] = None
        feats["assessment_consistency"] = None
        feats["recent_assessment_average"] = None
        feats["improvement_rate"] = 0.0
    feats["profile_completeness"] = profile_completeness(p)
    return feats
