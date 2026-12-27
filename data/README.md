# Data

**SYNTHETIC DEMO DATA — every student, company, score and placement outcome is fictional.**
No real student PII is used anywhere in this project.

* `data/synthetic/*.csv` — relational tables produced by `python -m scripts.generate_synthetic_data`
  (students, skills, student_skills, assessments, projects, certifications, companies, applications, placements).
* `ml/data/placement_dataset.csv` — ML dataset (one row per *historical* student, target `placement_outcome`).

Generation is deterministic (`--seed 42`). Students have latent traits (general ability, technical aptitude,
soft skills, effort) from which CGPA, assessment scores (with time trends), skills, projects and certifications are
derived. The placement outcome is a *noisy* logistic function of the engineered features plus a hidden
department-demand term, so the ML problem is realistic but never deterministic.
`applications` and `placements` are post-outcome tables and are **never** used as model features (leakage).
