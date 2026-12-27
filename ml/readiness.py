"""Transparent Placement Readiness Score (0-100).

The score is a weighted evidence index and is deliberately SEPARATE from the ML
probability: it is rule-based, explainable and does not depend on historical
placement outcomes. Missing evidence earns zero credit for that dimension.
"""
from __future__ import annotations

from typing import Dict, List, Optional

WEIGHTS: Dict[str, float] = {
    "academics": 10, "technical": 25, "assessments": 15, "aptitude": 5,
    "communication": 10, "interviews": 10, "projects": 10,
    "resume_profile": 5, "certifications": 5, "consistency_growth": 5,
}
assert abs(sum(WEIGHTS.values()) - 100) < 1e-9

DESCRIPTIONS: Dict[str, str] = {
    "academics": "CGPA scaled to 0-100 (CGPA / 10)",
    "technical": "Mean of Python, DSA, SQL and Machine Learning assessment scores (available ones)",
    "assessments": "Overall mean assessment percentage",
    "aptitude": "Aptitude assessment score",
    "communication": "Communication assessment score",
    "interviews": "Mean of technical-interview and mock-interview scores",
    "projects": "Mean project quality score",
    "resume_profile": "Mean of resume score and profile completeness",
    "certifications": "Certification count capped at 4 (4+ = full credit)",
    "consistency_growth": "Half assessment consistency, half improvement (+-10 points maps to 0-100)",
}

BAND_READY = 75.0
BAND_DEVELOPING = 50.0


def _m(vals: List[Optional[float]]) -> float:
    v = [x for x in vals if x is not None]
    return sum(v) / len(v) if v else 0.0


def band(score: float) -> str:
    if score >= BAND_READY:
        return "Placement Ready"
    if score >= BAND_DEVELOPING:
        return "Developing"
    return "Needs Support"


def compute_readiness(f: Dict[str, Optional[float]]) -> Dict:
    g = lambda k: f.get(k)
    improvement = g("improvement_rate") or 0.0
    growth = max(0.0, min(100.0, 50.0 + improvement * 5.0))  # -10 -> 0, 0 -> 50, +10 -> 100
    raw = {
        "academics": min(100.0, (g("cgpa") or 0.0) * 10.0),
        "technical": _m([g("python_score"), g("dsa_score"), g("sql_score"), g("ml_score")]),
        "assessments": g("assessment_average") or 0.0,
        "aptitude": g("aptitude_score") or 0.0,
        "communication": g("communication_score") or 0.0,
        "interviews": _m([g("technical_interview_score"), g("mock_interview_score")]),
        "projects": g("project_quality") or 0.0,
        "resume_profile": _m([g("resume_score") or 0.0, g("profile_completeness") or 0.0]),
        "certifications": min(4.0, g("certification_count") or 0.0) / 4.0 * 100.0,
        "consistency_growth": 0.5 * (g("assessment_consistency") or 0.0) + 0.5 * growth,
    }
    dims = []
    total = 0.0
    for key, weight in WEIGHTS.items():
        value = max(0.0, min(100.0, raw[key]))
        contribution = value * weight / 100.0
        total += contribution
        dims.append({"key": key, "label": key.replace("_", " ").title(), "weight": weight,
                     "value": round(value, 1), "contribution": round(contribution, 2),
                     "description": DESCRIPTIONS[key]})
    score = round(total, 1)
    return {"score": score, "band": band(score), "dimensions": dims}
