"""Generate the SYNTHETIC DEMO DATA used by Placelytics.

Usage (from repo root):
    python -m scripts.generate_synthetic_data [--seed 42]

Outputs
    data/synthetic/*.csv          raw relational tables (students, assessments, ...)
    ml/data/placement_dataset.csv ML dataset (historical students only)

Everything is fictional. No real student data or PII is used.

Realism: students have latent traits (general ability, technical aptitude,
soft-skills, effort). Assessment scores, projects, certifications and CGPA are
generated from those traits (+ noise, + department effects, + score trends over
time). Historical placement outcome is a *noisy* logistic function of the
engineered features plus a hidden department-demand term, so the ML task is
meaningful but not deterministic.
"""
from __future__ import annotations

import argparse
import math
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from ml.config import (ASSESSMENT_CATEGORIES, DATASET_PATH, FEATURE_COLUMNS, ID_COLUMN, ROOT, TARGET)
from ml.features import compute_features

OUT_DIR = ROOT / "data" / "synthetic"
ANCHOR = date(2026, 6, 30)          # fixed "today" so data is reproducible
HISTORICAL_BATCHES = {2024: 110, 2025: 110, 2026: 110}
CURRENT_BATCHES = {2027: 60, 2028: 60}

DEPARTMENTS = {
    # code, tech shift (software skills), ML bonus, share weight, hidden hiring-demand logit offset
    "CSE": ("CSE", 8, 0, 0.17, 0.30),
    "AIML": ("AIM", 7, 8, 0.13, 0.30),
    "Data Science": ("DSC", 6, 6, 0.11, 0.20),
    "IT": ("ITD", 5, 0, 0.14, 0.15),
    "ECE": ("ECE", 0, 0, 0.13, 0.00),
    "Electrical": ("ELE", -5, -3, 0.11, -0.10),
    "Mechanical": ("MEC", -9, -6, 0.11, -0.25),
    "Civil": ("CIV", -12, -8, 0.10, -0.35),
}

SKILLS = [
    ("Python", "Programming"), ("Java", "Programming"), ("C++", "Programming"), ("JavaScript", "Programming"),
    ("SQL", "Data & AI"), ("Machine Learning", "Data & AI"), ("Data Visualization", "Data & AI"),
    ("Statistics", "Data & AI"), ("Data Analysis", "Data & AI"),
    ("DSA", "CS Fundamentals"), ("OOP", "CS Fundamentals"), ("DBMS", "CS Fundamentals"),
    ("Operating Systems", "CS Fundamentals"), ("Computer Networks", "CS Fundamentals"),
    ("React", "Web & Cloud"), ("Node.js", "Web & Cloud"), ("Git", "Web & Cloud"),
    ("Docker", "Web & Cloud"), ("AWS", "Web & Cloud"),
    ("Embedded Systems", "Core Engineering"), ("Circuit Design", "Core Engineering"),
    ("MATLAB", "Core Engineering"), ("AutoCAD", "Core Engineering"), ("SolidWorks", "Core Engineering"),
    ("Structural Analysis", "Core Engineering"), ("Power Systems", "Core Engineering"),
    ("Communication", "Professional"), ("Problem Solving", "Professional"), ("Teamwork", "Professional"),
]
SOFT = ["Communication", "Problem Solving", "Teamwork"]
SKILL_TO_CATEGORY = {"Python": "PYTHON", "DSA": "DSA", "SQL": "SQL",
                     "Machine Learning": "MACHINE_LEARNING", "Communication": "COMMUNICATION"}
TARGETS = {"Python": 80, "DSA": 80, "SQL": 80, "Communication": 80, "Machine Learning": 75}

DEPT_POOLS = {
    "CSE": ["Python", "Java", "C++", "JavaScript", "SQL", "DSA", "OOP", "DBMS", "Operating Systems",
            "Computer Networks", "React", "Node.js", "Git", "Docker", "AWS", "Machine Learning"] + SOFT,
    "AIML": ["Python", "Machine Learning", "Statistics", "Data Analysis", "SQL", "DSA", "Data Visualization",
             "Git", "Docker", "AWS", "Java", "OOP"] + SOFT,
    "Data Science": ["Python", "SQL", "Machine Learning", "Statistics", "Data Analysis", "Data Visualization",
                     "DSA", "Git", "AWS", "DBMS"] + SOFT,
    "IT": ["Java", "Python", "SQL", "JavaScript", "React", "Node.js", "DBMS", "Computer Networks", "Git",
           "Docker", "AWS", "DSA", "OOP"] + SOFT,
    "ECE": ["Embedded Systems", "Circuit Design", "MATLAB", "C++", "Python", "Computer Networks", "DSA"] + SOFT,
    "Electrical": ["Power Systems", "Circuit Design", "MATLAB", "Embedded Systems", "Python"] + SOFT,
    "Mechanical": ["AutoCAD", "SolidWorks", "MATLAB", "Python", "Statistics"] + SOFT,
    "Civil": ["AutoCAD", "Structural Analysis", "MATLAB", "Statistics", "Python"] + SOFT,
}

# name, industry, role, min_cgpa, required, preferred, package_lpa_range, description
COMPANIES = [
    ("Nimbus Systems", "Software & Cloud", "Software Engineer", 7.0, ["Python", "DSA", "DBMS"], ["Docker", "AWS", "Git"], (8, 14),
     "Build scalable cloud services in a product engineering team."),
    ("Aurora Analytics", "Data & Analytics", "Data Analyst", 6.5, ["SQL", "Data Analysis", "Python"], ["Data Visualization", "Statistics"], (5, 9),
     "Turn business data into dashboards and decisions for retail clients."),
    ("Quantum Leap AI", "Artificial Intelligence", "ML Engineer", 7.5, ["Python", "Machine Learning", "Statistics"], ["Docker", "AWS", "DSA"], (10, 18),
     "Develop and deploy machine learning models for vision and NLP products."),
    ("Pixel Forge Technologies", "Web Products", "Full Stack Developer", 7.0, ["JavaScript", "React", "Node.js"], ["DBMS", "Git", "Docker"], (6, 12),
     "Create modern web applications for SaaS customers."),
    ("Meridian Infotech", "IT Services", "Associate Software Engineer", 6.0, ["Java", "OOP", "SQL"], ["DSA", "Git"], (4, 7),
     "Join a large services team delivering enterprise Java applications."),
    ("CoreWave Networks", "Networking", "Network Engineer", 6.5, ["Computer Networks", "Operating Systems"], ["C++", "Python"], (5, 9),
     "Design, monitor and secure enterprise network infrastructure."),
    ("Helix Embedded Labs", "Embedded & IoT", "Embedded Engineer", 7.0, ["Embedded Systems", "C++", "Circuit Design"], ["MATLAB", "Python"], (5, 10),
     "Firmware and hardware bring-up for IoT devices."),
    ("Voltedge Power Solutions", "Power & Energy", "Graduate Engineer Trainee (Electrical)", 6.5, ["Power Systems", "Circuit Design"], ["MATLAB", "Embedded Systems"], (4, 7),
     "Grid automation and power-electronics projects."),
    ("Titan Motion Works", "Manufacturing", "Design Engineer", 6.5, ["AutoCAD", "SolidWorks"], ["MATLAB", "Statistics"], (4, 8),
     "Mechanical design for automotive components."),
    ("Granite Infra Group", "Construction & Infrastructure", "Site / Structural Engineer", 6.0, ["Structural Analysis", "AutoCAD"], ["MATLAB"], (3.5, 6),
     "Structural design and site supervision for urban infrastructure."),
    ("Lumina Data Labs", "Data Science", "Data Scientist", 8.0, ["Python", "Machine Learning", "SQL", "Statistics"], ["Data Visualization", "AWS"], (12, 20),
     "Applied data science for forecasting and optimisation problems."),
    ("Orbit Cloud Services", "Cloud & DevOps", "Cloud Engineer", 7.0, ["AWS", "Docker", "Git"], ["Python", "Computer Networks"], (7, 13),
     "Automate infrastructure and CI/CD pipelines."),
    ("Vertex Consulting", "Consulting", "Technology Analyst", 7.0, ["SQL", "Communication", "Problem Solving"], ["Python", "Data Visualization"], (6, 10),
     "Client-facing analysis and solution design."),
    ("BlueRiver Digital", "Fintech", "Backend Developer", 7.5, ["Java", "DBMS", "DSA", "OOP"], ["Docker", "AWS", "Node.js"], (8, 15),
     "Build low-latency payment and ledger services."),
    ("Sparkline Solutions", "IT Services", "Support & QA Engineer", 6.0, ["Problem Solving", "Communication"], ["SQL", "Python"], (3.5, 5.5),
     "Quality assurance and customer-facing technical support."),
]

FIRST = ["Aarav", "Vivaan", "Aditya", "Ishaan", "Arjun", "Kabir", "Reyansh", "Rohan", "Karan", "Nikhil", "Rahul", "Siddharth",
         "Ananya", "Diya", "Aisha", "Kavya", "Meera", "Priya", "Riya", "Saanvi", "Tara", "Neha", "Pooja", "Isha",
         "Harpreet", "Gurpreet", "Manpreet", "Simran", "Jaspreet", "Navdeep", "Amit", "Sunil", "Deepak", "Varun",
         "Sneha", "Anjali", "Divya", "Ritu", "Mohit", "Yash", "Tanvi", "Lakshmi", "Farhan", "Zoya", "Imran", "Sara"]
LAST = ["Sharma", "Verma", "Gupta", "Singh", "Kaur", "Mehta", "Iyer", "Nair", "Reddy", "Patel", "Joshi", "Kapoor",
        "Malhotra", "Bansal", "Chopra", "Bhatia", "Saini", "Thakur", "Das", "Roy", "Banerjee", "Khan", "Ansari",
        "Mishra", "Pandey", "Chauhan", "Rao", "Menon", "Gill", "Sandhu", "Arora", "Sethi", "Walia", "Dhillon"]

ASSESS_TYPES = {
    "DSA": ["CODING_TEST", "QUIZ", "PROCTORED_TEST"], "PYTHON": ["CODING_TEST", "QUIZ"], "SQL": ["QUIZ", "CODING_TEST"],
    "MACHINE_LEARNING": ["QUIZ", "PROJECT_VIVA"], "APTITUDE": ["PROCTORED_TEST", "MOCK_TEST"],
    "COMMUNICATION": ["GD_ROUND", "SPEAKING_TEST"], "TECHNICAL_INTERVIEW": ["INTERVIEW"], "MOCK_INTERVIEW": ["MOCK_INTERVIEW"],
}

SW_PROJECTS = [("Campus Event Manager", "Web app to schedule and RSVP campus events.", "React, Node.js, PostgreSQL"),
               ("Expense Tracker API", "REST API with auth and analytics for personal expenses.", "FastAPI, SQLAlchemy"),
               ("Sentiment Analyzer", "Classifies product reviews with classical ML.", "Python, scikit-learn"),
               ("Library Management System", "CRUD system with fines and reports.", "Java, MySQL"),
               ("Sales Dashboard", "Interactive BI dashboard for retail sales data.", "Python, Pandas, Plotly"),
               ("Chat Application", "Real-time chat with rooms and presence.", "Node.js, WebSocket, React"),
               ("Image Classifier", "CNN trained on a small image dataset.", "Python, PyTorch"),
               ("Portfolio Website", "Responsive personal portfolio with CI deployment.", "HTML, CSS, JavaScript"),
               ("Task Scheduler Service", "Cron-like job scheduler in a container.", "Python, Docker")]
CORE_PROJECTS = [("Smart Irrigation Controller", "Sensor-driven irrigation prototype.", "Arduino, C++, Sensors"),
                 ("Solar Tracker", "Single-axis solar tracking system.", "Embedded C, MATLAB"),
                 ("Bridge Load Analysis", "Static load analysis of a truss bridge.", "AutoCAD, MATLAB"),
                 ("Gear Box Design", "3D design and simulation of a two-stage gearbox.", "SolidWorks"),
                 ("Home Energy Monitor", "Measures and logs household power usage.", "Microcontroller, Python"),
                 ("Water Quality Study", "Statistical analysis of local water samples.", "Statistics, Python")]
CERTS = [("Python for Everybody", "Coursera"), ("SQL Fundamentals", "Udemy"), ("AWS Cloud Practitioner", "Amazon Web Services"),
         ("Machine Learning Specialization", "Coursera"), ("Data Structures Bootcamp", "NPTEL"), ("Java Programming", "Oracle"),
         ("Azure Fundamentals", "Microsoft"), ("Communication Skills", "NPTEL"), ("AutoCAD Essentials", "Autodesk"),
         ("Embedded Systems Basics", "NPTEL"), ("Project Management Basics", "Google"), ("Git & GitHub", "Coursera")]
SOFTWARE_DEPTS = {"CSE", "AIML", "Data Science", "IT"}


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def build_students(rng: np.random.Generator, py: random.Random):
    names = list(DEPARTMENTS)
    weights = np.array([DEPARTMENTS[n][3] for n in names])
    weights = weights / weights.sum()
    plan = [(b, n, True) for b, n in CURRENT_BATCHES.items()] + [(b, n, False) for b, n in HISTORICAL_BATCHES.items()]
    students = []
    idx = 0
    counters = {}
    for batch, n, is_current in plan:
        for _ in range(n):
            idx += 1
            dept = names[rng.choice(len(names), p=weights)]
            code = DEPARTMENTS[dept][0]
            counters[(batch, code)] = counters.get((batch, code), 0) + 1
            students.append({
                "idx": idx, "dept": dept, "batch": batch, "is_current": is_current,
                "student_id": f"SYN{batch}{code}{counters[(batch, code)]:03d}",
                "name": f"{py.choice(FIRST)} {py.choice(LAST)}",
                "email": f"student{idx:03d}@placelytics.demo",
                "semester": (7 if batch == 2027 else 5) if is_current else 8,
            })
    return students


def generate(seed: int = 42):
    rng = np.random.default_rng(seed)
    py = random.Random(seed)
    students = build_students(rng, py)
    MIN_READY = {"Lumina Data Labs": 55, "Quantum Leap AI": 50, "BlueRiver Digital": 45, "Nimbus Systems": 40}
    comp_rows = [{"name": c[0], "industry": c[1], "role": c[2], "minimum_cgpa": c[3], "minimum_readiness": MIN_READY.get(c[0], 0),
                  "required_skills": "|".join(c[4]), "preferred_skills": "|".join(c[5]),
                  "package_min": c[6][0], "package_max": c[6][1], "description": c[7]} for c in COMPANIES]

    assess_rows, skill_rows, proj_rows, cert_rows = [], [], [], []
    stud_rows, dataset_rows, profiles = [], [], {}
    for s in students:
        dept = s["dept"]
        _, shift, ml_bonus, _, demand = DEPARTMENTS[dept]
        g = rng.normal(); tech = 0.5 * g + 0.87 * rng.normal()
        soft = 0.2 * g + 0.98 * rng.normal(); effort = rng.normal()
        cgpa = round(float(clip(7.0 + 0.9 * g + 0.25 * rng.normal(), 5.0, 9.9)), 2)
        ref = ANCHOR if s["is_current"] else date(s["batch"] - 1, 12, 15)

        base = {
            "PYTHON": 58 + 11 * tech + shift, "DSA": 56 + 11 * tech + shift, "SQL": 58 + 10 * tech + shift,
            "MACHINE_LEARNING": 50 + 11 * tech + shift + ml_bonus,
            "APTITUDE": 60 + 9 * (0.5 * g + 0.5 * tech) + 0.3 * shift,
            "COMMUNICATION": 62 + 11 * soft,
            "TECHNICAL_INTERVIEW": 50 + 9 * tech + 4 * soft + 0.6 * shift,
            "MOCK_INTERVIEW": 55 + 8 * soft + 5 * tech + 3 * effort,
        }
        trend = 0.9 * effort + 0.6 * rng.normal()          # points per month
        assessments = []
        for cat in ASSESSMENT_CATEGORIES:
            for _ in range(int(rng.choice([1, 2, 3], p=[0.3, 0.45, 0.25]))):
                d = ref - timedelta(days=int(rng.integers(5, 365)))
                months = -(ref - d).days / 30.4
                pct = clip(base[cat] + trend * (months + 6) + rng.normal(0, 5), 5, 99)
                mx = float(rng.choice([20, 25, 30, 50, 100]))
                assessments.append({"category": cat, "type": py.choice(ASSESS_TYPES[cat]), "score": round(pct * mx / 100, 1),
                                    "max_score": mx, "date": d})
        assessments.sort(key=lambda a: a["date"])

        # skills
        pool = DEPT_POOLS[dept]
        chosen = py.sample(pool, k=min(len(pool), py.randint(8, 14)))
        cat_mean = {}
        for a in assessments:
            cat_mean.setdefault(a["category"], []).append(100 * a["score"] / a["max_score"])
        skills = []
        for name in chosen:
            if name in SKILL_TO_CATEGORY and SKILL_TO_CATEGORY[name] in cat_mean:
                prof = np.mean(cat_mean[SKILL_TO_CATEGORY[name]]) + rng.normal(0, 6)
            elif name in SOFT:
                prof = base["COMMUNICATION"] + rng.normal(0, 9)
            elif rng.random() < 0.3:
                prof = rng.uniform(10, 38)                        # still learning
            else:
                prof = 50 + 12 * tech + 0.7 * shift + rng.normal(0, 14)
            skills.append({"name": name, "proficiency": round(float(clip(prof, 5, 98)), 1),
                           "target_level": float(TARGETS.get(name, 70))})

        # projects
        n_proj = int(clip(round(1.8 + 0.9 * effort + 0.5 * tech + rng.normal(0, 0.8)), 0, 5))
        catalog = SW_PROJECTS if dept in SOFTWARE_DEPTS else CORE_PROJECTS + SW_PROJECTS[:3]
        projects = []
        for t in py.sample(catalog, k=min(n_proj, len(catalog))):
            projects.append({"title": t[0], "description": t[1], "technology_stack": t[2],
                             "quality_score": round(float(clip(55 + 11 * tech + 7 * effort + rng.normal(0, 10), 10, 98)), 1)})
        # certifications
        n_cert = int(clip(round(1.5 + 1.0 * effort + rng.normal(0, 1.0)), 0, 6))
        certs = []
        for c in py.sample(CERTS, k=n_cert):
            certs.append({"name": c[0], "issuer": c[1], "issue_date": ref - timedelta(days=int(rng.integers(30, 700)))})
        resume = 0.0 if rng.random() < 0.06 else round(float(clip(58 + 8 * soft + 7 * effort + 5 * tech + rng.normal(0, 8), 25, 98)), 1)

        profile = {"cgpa": cgpa, "resume_score": resume, "assessments": assessments, "projects": projects,
                   "certification_count": len(certs), "skills": skills}
        feats = compute_features(profile)
        profiles[s["student_id"]] = profile

        if not s["is_current"]:
            f = {k: (v if v is not None else 0.0) for k, v in feats.items()}
            tech_mean = np.mean([f["python_score"], f["dsa_score"], f["sql_score"], f["ml_score"]])
            logit = (-0.15 + 0.045 * (tech_mean - 55) + 0.55 * (cgpa - 7.0) + 0.030 * (f["communication_score"] - 62)
                     + 0.020 * (f["project_quality"] - 50) + 0.025 * (f["mock_interview_score"] - 55)
                     + 0.015 * (f["aptitude_score"] - 60) + 0.012 * (f["resume_score"] - 55)
                     + 0.12 * min(f["certification_count"], 4) + 0.02 * f["improvement_rate"]
                     + demand + rng.normal(0, 0.9))
            outcome = int(rng.random() < sigmoid(logit))
            row = {ID_COLUMN: s["student_id"], "department": dept}
            row.update(feats)
            row[TARGET] = outcome
            dataset_rows.append(row)
            s["outcome"] = outcome
        s["cgpa"], s["resume"], s["ref"] = cgpa, resume, ref

        stud_rows.append({"student_id": s["student_id"], "name": s["name"], "email": s["email"], "department": dept,
                          "batch": s["batch"], "semester": s["semester"], "cgpa": cgpa, "resume_score": resume,
                          "is_current": int(s["is_current"])})
        for a in assessments:
            assess_rows.append({"student_id": s["student_id"], "assessment_type": a["type"], "category": a["category"],
                                "score": a["score"], "max_score": a["max_score"], "assessment_date": a["date"].isoformat()})
        for k in skills:
            skill_rows.append({"student_id": s["student_id"], "skill": k["name"], "proficiency": k["proficiency"],
                               "target_level": k["target_level"]})
        for p in projects:
            proj_rows.append({"student_id": s["student_id"], **p})
        for c in certs:
            cert_rows.append({"student_id": s["student_id"], "name": c["name"], "issuer": c["issuer"],
                              "issue_date": c["issue_date"].isoformat()})

    # --- applications & placements (post-outcome tables; never used as ML features) ---
    app_rows, place_rows = [], []
    for s in students:
        prof = profiles[s["student_id"]]
        have = {k["name"]: k["proficiency"] for k in prof["skills"]}
        scored = []
        for ci, c in enumerate(COMPANIES):
            elig = s["cgpa"] >= c[3]
            req = [have.get(x, 0) >= 40 for x in c[4]]
            ratio = sum(req) / len(req)
            scored.append((ci, elig, ratio, (0.6 if elig else 0.0) + ratio))
        pool = [x for x in scored if x[1] and x[2] >= 0.5] or [x for x in scored if x[2] >= 0.5] or scored
        pool.sort(key=lambda x: -x[3])
        n_apply = py.randint(2, 4)
        picks = pool[:n_apply] if len(pool) >= n_apply else pool
        if s["is_current"]:
            for ci, _, _, _ in picks[: py.randint(0, 3)]:
                app_rows.append({"student_id": s["student_id"], "company": COMPANIES[ci][0],
                                 "status": py.choice(["APPLIED", "APPLIED", "SHORTLISTED"]),
                                 "applied_at": (ANCHOR - timedelta(days=py.randint(3, 60))).isoformat()})
            continue
        placed_ci = None
        if s["outcome"] == 1 and picks:
            placed_ci = picks[0][0] if py.random() < 0.6 else py.choice(picks)[0]
        for ci, _, _, _ in picks:
            applied = s["ref"] + timedelta(days=py.randint(5, 40))
            status = "SELECTED" if ci == placed_ci else "REJECTED"
            app_rows.append({"student_id": s["student_id"], "company": COMPANIES[ci][0], "status": status,
                             "applied_at": applied.isoformat()})
        if placed_ci is not None:
            c = COMPANIES[placed_ci]
            lo, hi = c[6]
            pkg = round(float(clip(lo + (hi - lo) * clip(0.5 + 0.25 * rng.normal(), 0.0, 1.0), lo, hi)), 2)
            place_rows.append({"student_id": s["student_id"], "company": c[0], "role": c[2], "package": pkg,
                               "placement_date": (s["ref"] + timedelta(days=py.randint(45, 120))).isoformat()})

    # --- training interventions (SYNTHETIC): separate RNG so the ML dataset above is unchanged ---
    rng2, py2 = np.random.default_rng(seed + 1), random.Random(seed + 1)
    iv_rows, part_rows = [], []
    current = [s for s in students if s["is_current"]]
    ALL = list(DEPARTMENTS)
    IVS = [("SQL Bootcamp", "SQL", ["CSE", "IT", "Data Science", "AIML"], date(2026, 2, 2), date(2026, 3, 13), 9.0, 40),
           ("DSA Intensive", "DSA", ["CSE", "IT", "AIML", "Data Science", "ECE"], date(2026, 3, 2), date(2026, 4, 24), 7.0, 40),
           ("Python for Core Branches", "PYTHON", ["ECE", "Electrical", "Mechanical", "Civil"], date(2026, 1, 12), date(2026, 2, 20), 11.0, 30),
           ("Communication Workshop", "COMMUNICATION", ALL, date(2026, 4, 6), date(2026, 4, 17), 1.5, 35),
           ("Mock Interview Clinic", "MOCK_INTERVIEW", ALL, date(2026, 4, 20), date(2026, 5, 15), 4.0, 35),
           ("ML Foundations Lab", "MACHINE_LEARNING", ["AIML", "Data Science"], date(2026, 2, 16), date(2026, 4, 3), -0.5, 25)]
    def cat_mean(sid, cat):
        xs = [100 * a["score"] / a["max_score"] for a in profiles[sid]["assessments"] if a["category"] == cat]
        return float(np.mean(xs)) if xs else 50.0
    def add_assessment(sid, cat, typ, d, pct):
        mx = 100.0
        assess_rows.append({"student_id": sid, "assessment_type": typ, "category": cat, "score": round(clip(pct, 2, 99), 1),
                            "max_score": mx, "assessment_date": d.isoformat()})
    for name, cat, depts, start, end, effect, n in IVS:
        iv_rows.append({"name": name, "description": f"SYNTHETIC training programme targeting {cat.replace('_', ' ').title()}.",
                        "skill_category": cat, "department": depts[0] if len(depts) == 1 else "",
                        "start_date": start.isoformat(), "end_date": end.isoformat()})
        pool = [s for s in current if s["dept"] in depts]
        py2.shuffle(pool)
        chosen, controls = pool[:n], pool[n:n + 25]
        for s in chosen:
            sid = s["student_id"]
            completed = py2.random() < 0.8
            attendance = round(py2.uniform(55, 100) if completed else py2.uniform(20, 70), 1)
            pre = cat_mean(sid, cat) + rng2.normal(0, 4)
            post = pre + effect * min(1.2, attendance / 100 * 1.2) + rng2.normal(0, 5)
            pre_d = start - timedelta(days=py2.randint(3, 30)); post_d = end + timedelta(days=py2.randint(3, 30))
            add_assessment(sid, cat, "INTERVENTION_PRE", pre_d, pre); add_assessment(sid, cat, "INTERVENTION_POST", post_d, post)
            part_rows.append({"intervention": name, "student_id": sid, "completed": int(completed), "attendance_pct": attendance,
                              "pre_date": pre_d.isoformat(), "post_date": post_d.isoformat(), "category": cat})
        for s in controls:                       # non-participants measured over the same window (drift only)
            sid = s["student_id"]; base = cat_mean(sid, cat) + rng2.normal(0, 4)
            add_assessment(sid, cat, "QUIZ", start - timedelta(days=py2.randint(3, 30)), base)
            add_assessment(sid, cat, "QUIZ", end + timedelta(days=py2.randint(3, 30)), base + 1.0 + rng2.normal(0, 5))

    return {
        "students": pd.DataFrame(stud_rows), "skills": pd.DataFrame([{"name": n, "category": c} for n, c in SKILLS]),
        "student_skills": pd.DataFrame(skill_rows), "assessments": pd.DataFrame(assess_rows),
        "projects": pd.DataFrame(proj_rows), "certifications": pd.DataFrame(cert_rows),
        "companies": pd.DataFrame(comp_rows), "applications": pd.DataFrame(app_rows),
        "placements": pd.DataFrame(place_rows),
        "interventions": pd.DataFrame(iv_rows), "intervention_participants": pd.DataFrame(part_rows),
    }, pd.DataFrame(dataset_rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    tables, dataset = generate(args.seed)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
    cols = [ID_COLUMN, "department"] + FEATURE_COLUMNS + [TARGET]
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    dataset[cols].to_csv(DATASET_PATH, index=False)
    (OUT_DIR / "LABEL.txt").write_text("SYNTHETIC DEMO DATA - all students, companies and outcomes are fictional.\n", encoding="utf-8")
    print("SYNTHETIC DEMO DATA written to", OUT_DIR)
    for k, v in tables.items():
        print(f"  {k:15s} {len(v):6d} rows")
    print(f"  ML dataset     {len(dataset):6d} rows  placement rate = {dataset[TARGET].mean():.3f}  -> {DATASET_PATH}")


if __name__ == "__main__":
    main()
