"""Personalised recommendation rules (pure logic, no database imports).

Priority (0-100) = 100 * ( w_gap * gap_norm + w_company * company_relevance + w_evidence * evidence_need )
  gap_norm          min(gap, gap_cap) / gap_cap               how far the student is from the target
  company_relevance share of the student's top-N matched companies that require (1.0) / prefer (0.5) the skill
  evidence_need     1 when no measured evidence exists (no assessment / no project mentioning the skill), else 0
Weights and cut-offs are configurable (DEFAULT_CONFIG). Priority is NOT the readiness score, ML probability,
skill-gap score or company-match score; it only orders recommendations.
"""
from __future__ import annotations

from typing import Dict, List, Optional

DEFAULT_CONFIG = {
    "weights": {"gap": 0.50, "company": 0.35, "evidence": 0.15},
    "gap_cap": 50.0, "high": 60.0, "medium": 35.0, "weak_assessment_threshold": 60.0, "present_level": 40.0,
    "top_companies": 5, "max_recommendations": 15, "max_company_recs": 3, "max_project_recs": 3,
}
SKILL_CATEGORY = {"Python": "PYTHON", "DSA": "DSA", "SQL": "SQL", "Machine Learning": "MACHINE_LEARNING", "Communication": "COMMUNICATION"}
CATEGORY_LABEL = {"DSA": "DSA", "PYTHON": "Python", "SQL": "SQL", "MACHINE_LEARNING": "Machine Learning", "APTITUDE": "Aptitude",
                  "COMMUNICATION": "Communication", "TECHNICAL_INTERVIEW": "Technical interview", "MOCK_INTERVIEW": "Mock interview"}


def label_for(priority: float, cfg: Dict) -> str:
    return "High" if priority >= cfg["high"] else ("Medium" if priority >= cfg["medium"] else "Low")


def _priority(gap: float, relevance: float, evidence: float, cfg: Dict) -> float:
    w = cfg["weights"]
    gap_norm = min(max(gap, 0.0), cfg["gap_cap"]) / cfg["gap_cap"]
    return round(100.0 * (w["gap"] * gap_norm + w["company"] * relevance + w["evidence"] * evidence), 1)


def _project_text(projects: List[Dict]) -> str:
    return " ".join(f"{p.get('title', '')} {p.get('technology_stack', '')} {p.get('description', '')}" for p in projects).lower()


def generate(ctx: Dict, config: Optional[Dict] = None) -> List[Dict]:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    cfg["weights"] = {**DEFAULT_CONFIG["weights"], **((config or {}).get("weights") or {})}
    skills = {s["name"]: s for s in ctx.get("skills", [])}
    avg, counts, projects = ctx.get("assessment_avg", {}), ctx.get("assessment_counts", {}), ctx.get("projects", [])
    ptext = _project_text(projects)
    fits = sorted(ctx.get("company_fits", []), key=lambda f: f["overall_match"], reverse=True)[: cfg["top_companies"]]

    def relevance(skill: str) -> float:
        if not fits:
            return 0.0
        total = 0.0
        for f in fits:
            if skill in f.get("required_skills", []):
                total += 1.0
            elif skill in f.get("preferred_skills", []):
                total += 0.5
        return min(1.0, total / len(fits))

    def evidence_need(skill: str) -> float:
        cat = SKILL_CATEGORY.get(skill)
        if cat:
            return 1.0 if counts.get(cat, 0) == 0 else 0.0
        return 0.0 if skill.lower() in ptext else 1.0

    recs: Dict[str, Dict] = {}

    def add(key, **kw):
        kw["priority_label"] = label_for(kw["priority"], cfg)
        kw["dedupe_key"] = key
        if key not in recs or recs[key]["priority"] < kw["priority"]:
            recs[key] = kw

    for name, s in skills.items():                                   # 1. measured skill gaps
        gap = round(max(0.0, s["target_level"] - s["proficiency"]), 1)
        if gap <= 0:
            continue
        rel, ev = relevance(name), evidence_need(name)
        why = [f"Your {name} proficiency is {s['proficiency']:.0f} against a target of {s['target_level']:.0f} (gap {gap:.0f})."]
        if rel > 0:
            why.append(f"{name} is required or preferred by {round(rel * len(fits))} of your top {len(fits)} matched companies (weighted).")
        if ev:
            why.append("No measured evidence (assessment or project) supports this skill yet.")
        add(f"SKILL:{name}", title=f"Close the {name} gap", category="SKILL", skill=name, company_id=None, company=None,
            current_value=round(s["proficiency"], 1), target_value=round(s["target_level"], 1), gap=gap,
            priority=_priority(gap, rel, ev, cfg), rationale=" ".join(why),
            action=f"Practise {name} with targeted exercises, then take an assessment to measure progress.")

    n_company = 0                                                    # 2. skills blocking eligibility
    for rank, f in enumerate(fits):
        if f.get("eligible") or not f.get("required_missing"):
            continue
        if n_company >= cfg["max_company_recs"]:
            break
        n_company += 1
        for sk in f["required_missing"][:2]:
            cur = round(skills[sk]["proficiency"], 1) if sk in skills else 0.0
            gap = round(max(0.0, cfg["present_level"] - cur), 1)
            rel = max(0.4, 1.0 - 0.15 * rank)
            add(f"COMPANY:{f['company']}:{sk}", title=f"Gain {sk} to become eligible for {f['company']}", category="COMPANY", skill=sk,
                company_id=f.get("company_id"), company=f["company"], current_value=cur, target_value=cfg["present_level"], gap=gap,
                priority=_priority(gap, rel, evidence_need(sk), cfg),
                rationale=f"{f['company']} requires {sk}; your measured level ({cur:.0f}) is below the working level of "
                          f"{cfg['present_level']:.0f}, which blocks eligibility (match score {f['overall_match']:.0f}).",
                action=f"Reach working level in {sk} (course + a small exercise set), then update your skill level.")

    for cat, label in CATEGORY_LABEL.items():                        # 3. assessments
        n = counts.get(cat, 0)
        skill_name = next((k for k, v in SKILL_CATEGORY.items() if v == cat), None)
        rel = relevance(skill_name) if skill_name else 0.0
        if n == 0:
            add(f"ASSESSMENT:{cat}", title=f"Take a {label} assessment", category="ASSESSMENT", skill=skill_name, company_id=None,
                company=None, current_value=None, target_value=cfg["weak_assessment_threshold"], gap=0.0,
                priority=round(30.0 + 40.0 * rel, 1), rationale=f"There is no {label} assessment on record, so this area cannot be measured.",
                action=f"Ask your placement cell to schedule a {label} assessment.")
        elif avg.get(cat) is not None and avg[cat] < cfg["weak_assessment_threshold"]:
            gap = round(cfg["weak_assessment_threshold"] - avg[cat], 1)
            add(f"ASSESSMENT:{cat}", title=f"Improve {label} assessment performance", category="ASSESSMENT", skill=skill_name,
                company_id=None, company=None, current_value=round(avg[cat], 1), target_value=cfg["weak_assessment_threshold"], gap=gap,
                priority=_priority(gap, rel, 0.0, cfg),
                rationale=f"Your {label} assessment average is {avg[cat]:.0f}%, below the {cfg['weak_assessment_threshold']:.0f}% threshold ({n} attempt(s)).",
                action=f"Review mistakes from your {label} attempts and retake a practice test.")

    n_proj, wanted = 0, []                                           # 4. portfolio evidence
    for f in fits:
        for sk in f.get("required_skills", []):
            if sk not in wanted and sk.lower() not in ptext:
                wanted.append(sk)
    for sk in wanted:
        if n_proj >= cfg["max_project_recs"]:
            break
        n_proj += 1
        add(f"PROJECT:{sk}", title=f"Build a project that demonstrates {sk}", category="PROJECT", skill=sk, company_id=None, company=None,
            current_value=0.0, target_value=1.0, gap=0.0, priority=round(25.0 + 45.0 * relevance(sk), 1),
            rationale=f"{sk} is required by your matched companies but none of your {len(projects)} project(s) mention it.",
            action=f"Add a small project (or extend an existing one) that uses {sk} and describe it on your profile.")

    if not ctx.get("resume_score"):                                  # 5. profile actions
        add("ACTION:resume", title="Upload and analyse your resume", category="ACTION", skill=None, company_id=None, company=None,
            current_value=0.0, target_value=60.0, gap=60.0, priority=45.0,
            rationale="No resume score is on record, so resume quality cannot be assessed or matched to company requirements.",
            action="Upload a text-based PDF resume on the Resume page.")
    imp = ctx.get("improvement_rate")
    if imp is not None and imp < -3:
        add("ACTION:declining", title="Investigate declining assessment scores", category="ACTION", skill=None, company_id=None, company=None,
            current_value=round(imp, 1), target_value=0.0, gap=round(-imp, 1), priority=_priority(-imp, 0.0, 0.0, cfg) + 15,
            rationale=f"Your recent assessment scores are {abs(imp):.1f} points lower than your earliest ones.",
            action="Identify which categories declined and discuss support with your placement cell.")

    out = sorted(recs.values(), key=lambda r: (-r["priority"], r["dedupe_key"]))
    return out[: cfg["max_recommendations"]]


def skill_gap_score(skills: List[Dict]) -> Optional[float]:
    """Mean positive gap (0-100, lower is better) over a student's skills with targets."""
    if not skills:
        return None
    return round(sum(max(0.0, s["target_level"] - s["proficiency"]) for s in skills) / len(skills), 1)
