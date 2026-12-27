"""Rule-based resume extraction and scoring (pure logic).

Deterministic and transparent. NOT an ML prediction and NOT LLM feedback.
Limitations: text-based PDFs only (no OCR); heading/skill detection is keyword based; skills are only reported when the
resume text actually contains them (nothing is inferred or invented).
"""
from __future__ import annotations

import io
import re
from typing import Dict, List, Optional

MAX_PAGES = 20


class ExtractionError(Exception):
    """PDF cannot be read at all (corrupt / encrypted)."""


ALIASES: Dict[str, List[str]] = {
    "Python": ["python"], "Java": ["java"], "C++": ["c++"], "JavaScript": ["javascript", "js"],
    "SQL": ["sql", "mysql", "postgresql", "postgres"], "Machine Learning": ["machine learning", "ml", "scikit-learn"],
    "Data Visualization": ["data visualization", "tableau", "power bi", "matplotlib"], "Statistics": ["statistics", "statistical"],
    "Data Analysis": ["data analysis", "pandas", "data analytics"], "DSA": ["dsa", "data structures", "algorithms"],
    "OOP": ["oop", "object oriented", "object-oriented"], "DBMS": ["dbms", "database management"],
    "Operating Systems": ["operating systems"], "Computer Networks": ["computer networks", "networking"],
    "React": ["react", "reactjs", "react.js"], "Node.js": ["node.js", "nodejs"], "Git": ["git", "github"], "Docker": ["docker"],
    "AWS": ["aws", "amazon web services"], "Embedded Systems": ["embedded systems", "embedded c", "arduino"],
    "Circuit Design": ["circuit design"], "MATLAB": ["matlab"], "AutoCAD": ["autocad"], "SolidWorks": ["solidworks"],
    "Structural Analysis": ["structural analysis"], "Power Systems": ["power systems"], "Communication": ["communication"],
    "Problem Solving": ["problem solving", "problem-solving"], "Teamwork": ["teamwork", "team player", "collaboration"],
}
SECTION_NAMES = {
    "education": ["education", "academic background", "academics"],
    "skills": ["skills", "technical skills", "key skills", "core competencies"],
    "projects": ["projects", "academic projects", "personal projects"],
    "certifications": ["certifications", "certificates", "courses"],
    "experience": ["experience", "work experience", "internships", "internship", "professional experience"],
    "summary": ["summary", "objective", "profile", "career objective"],
}
HEADING_LOOKUP = {alias: sec for sec, al in SECTION_NAMES.items() for alias in al}
LINK_RE = re.compile(r"(https?://[^\s)>\]]+|(?:www\.|github\.com/|linkedin\.com/in/)[^\s)>\]]+)", re.I)


def extract_pdf_pages(data: bytes) -> List[str]:
    """Return text per page. Raises ExtractionError for unreadable files; pages may be empty strings (scanned PDFs)."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("The PDF is password-protected.")
        return [(page.extract_text() or "") for page in reader.pages[:MAX_PAGES]]
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(f"The PDF could not be read: {exc.__class__.__name__}") from exc


def _mentions(text_lower: str, alias: str) -> bool:
    return re.search(r"(?<![\w+#.])" + re.escape(alias) + r"(?![\w+#])", text_lower) is not None


def detect_skills(text: str, catalog: Optional[List[str]] = None) -> List[str]:
    low = text.lower()
    found = []
    for skill in sorted(set(catalog or ALIASES.keys())):
        if any(_mentions(low, a) for a in ALIASES.get(skill, [skill.lower()])):
            found.append(skill)
    return found


def split_sections(text: str) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        key = re.sub(r"[:\-–—|]+$", "", line.lower()).strip()
        if len(line) <= 35 and key in HEADING_LOOKUP:
            current = HEADING_LOOKUP[key]
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


def parse_resume(text: str, catalog: Optional[List[str]] = None) -> Dict:
    sections = split_sections(text)
    content = lambda name: [l for l in sections.get(name, []) if len(l) > 12]
    projects_text, exp_text = " ".join(sections.get("projects", [])), " ".join(sections.get("experience", []))
    return {
        "sections_found": sorted(k for k in sections if k != "header" and sections[k]),
        "detected_skills": detect_skills(text, catalog),
        "skills_evidenced_in_projects_or_experience": sorted(set(detect_skills(projects_text + " " + exp_text, catalog))),
        "education": content("education")[:6], "projects": content("projects")[:12], "certifications": content("certifications")[:10],
        "experience": content("experience")[:12],
        "links": sorted(set(LINK_RE.findall(text)))[:10],   # profile links only; no e-mail/phone is stored
        "word_count": len(text.split()),
        "bullet_count": sum(1 for l in text.splitlines() if re.match(r"^\s*[•\-\*▪●◦]", l)),
    }


WEIGHTS = {"completeness": 0.25, "skill_coverage": 0.25, "project_evidence": 0.20, "experience": 0.10, "keyword_coverage": 0.15, "structure": 0.05}


def score_resume(parsed: Dict, target: Optional[Dict] = None) -> Dict:
    """target = {"required": [...], "preferred": [...], "label": str}. Returns scores (0-100) and suggestions."""
    core = ["education", "skills", "projects", "experience", "certifications"]
    found = set(parsed["sections_found"])
    completeness = 100.0 * sum(1 for s in core if s in found) / len(core)
    skill_cov = 100.0 * min(1.0, len(parsed["detected_skills"]) / 8.0)
    n_proj = len(parsed["projects"])
    project_ev = 100.0 * min(1.0, (min(n_proj, 3) / 3.0) * 0.6 + min(1.0, len(parsed["skills_evidenced_in_projects_or_experience"]) / 4.0) * 0.4)
    experience = 100.0 * min(1.0, len(parsed["experience"]) / 3.0)
    wc = parsed["word_count"]
    structure = 100.0 * (0.4 * (1.0 if 150 <= wc <= 1200 else 0.4) + 0.3 * (1.0 if parsed["bullet_count"] >= 3 else 0.3)
                         + 0.3 * (1.0 if parsed["links"] else 0.0))
    scores: Dict[str, Optional[float]] = {"completeness": completeness, "skill_coverage": skill_cov, "project_evidence": project_ev,
                                          "experience": experience, "keyword_coverage": None, "structure": structure}
    req_found, req_missing, pref_found, weak, suggestions = [], [], [], [], []
    detected, evid = set(parsed["detected_skills"]), set(parsed["skills_evidenced_in_projects_or_experience"])
    if target:
        req, pref = target.get("required", []), target.get("preferred", [])
        req_found, req_missing = [s for s in req if s in detected], [s for s in req if s not in detected]
        pref_found = [s for s in pref if s in detected]
        weak = [s for s in req_found if s not in evid]
        denom = len(req) + 0.5 * len(pref)
        scores["keyword_coverage"] = 100.0 * (len(req_found) + 0.5 * len(pref_found)) / denom if denom else None
        if req_missing:
            suggestions.append(f"The resume text does not mention these required skills: {', '.join(req_missing)}. Add them only if you genuinely have them.")
        if weak:
            suggestions.append(f"Listed but not evidenced in any project or experience entry: {', '.join(weak)}. Describe where you used them.")
    for sec in core:
        if sec not in found:
            suggestions.append(f"No '{sec}' section was detected. Add one if it applies to you.")
    if parsed["word_count"] < 150:
        suggestions.append("Very little text was extracted; make sure the resume has enough detail.")
    if parsed["bullet_count"] < 3:
        suggestions.append("Use bullet points to present projects and experience clearly.")
    if not parsed["links"]:
        suggestions.append("Add links (GitHub / portfolio / LinkedIn) so reviewers can verify your work.")
    active = {k: w for k, w in WEIGHTS.items() if scores.get(k) is not None}
    total_w = sum(active.values())
    overall = round(sum(scores[k] * w for k, w in active.items()) / total_w, 1)
    return {"overall": overall, "scores": {k: (round(v, 1) if v is not None else None) for k, v in scores.items()},
            "weights_used": {k: round(w / total_w, 3) for k, w in active.items()}, "required_found": req_found,
            "required_missing": req_missing, "preferred_found": pref_found, "weakly_evidenced": weak, "suggestions": suggestions,
            "type": "rule_based", "disclaimer": "Rule-based text analysis. Not an ML prediction and not LLM feedback; it cannot judge content quality."}
