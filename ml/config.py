"""Central ML configuration: paths, feature list, labels and thresholds.

Everything that must stay identical between dataset generation, training and
the backend lives here (single source of truth).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT / "ml" / "data" / "placement_dataset.csv"
MODEL_DIR = ROOT / "ml" / "models"
MODEL_PATH = MODEL_DIR / "placement_model.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"

RANDOM_STATE = 42
TARGET = "placement_outcome"
ID_COLUMN = "student_id"

# Assessment categories (must match backend validation).
ASSESSMENT_CATEGORIES = [
    "DSA", "PYTHON", "SQL", "MACHINE_LEARNING", "APTITUDE",
    "COMMUNICATION", "TECHNICAL_INTERVIEW", "MOCK_INTERVIEW",
]
CATEGORY_TO_FEATURE = {
    "PYTHON": "python_score",
    "DSA": "dsa_score",
    "SQL": "sql_score",
    "MACHINE_LEARNING": "ml_score",
    "APTITUDE": "aptitude_score",
    "COMMUNICATION": "communication_score",
    "TECHNICAL_INTERVIEW": "technical_interview_score",
    "MOCK_INTERVIEW": "mock_interview_score",
}

# Features given to the model. `department` is intentionally NOT a model input:
# it is kept in the CSV for analytics only, to avoid the model learning
# department-level proxies from historical placement patterns.
FEATURE_COLUMNS = [
    "cgpa",
    "python_score", "dsa_score", "sql_score", "ml_score",
    "aptitude_score", "communication_score",
    "technical_interview_score", "mock_interview_score",
    "project_quality", "resume_score",
    "certification_count", "skill_count",
    "assessment_average", "assessment_consistency",
    "recent_assessment_average", "improvement_rate",
    "profile_completeness",
]

FEATURE_LABELS = {
    "cgpa": "CGPA",
    "python_score": "Python score",
    "dsa_score": "DSA score",
    "sql_score": "SQL score",
    "ml_score": "Machine Learning score",
    "aptitude_score": "Aptitude score",
    "communication_score": "Communication score",
    "technical_interview_score": "Technical interview score",
    "mock_interview_score": "Mock interview score",
    "project_quality": "Project quality",
    "resume_score": "Resume score",
    "certification_count": "Certifications",
    "skill_count": "Skills (working level)",
    "assessment_average": "Assessment average",
    "assessment_consistency": "Assessment consistency",
    "recent_assessment_average": "Recent assessment average",
    "improvement_rate": "Improvement rate",
    "profile_completeness": "Profile completeness",
}

# Columns that must NEVER be model inputs (post-outcome information = leakage).
LEAKAGE_EXCLUDED = [
    "placement_company", "placement_package", "placement_date",
    "placement_role", "application_result", "application_status",
]

# Prediction label thresholds on the raw ML probability.
LABEL_HIGH = 0.70
LABEL_MEDIUM = 0.45

def prediction_label(p: float) -> str:
    if p >= LABEL_HIGH:
        return "High likelihood"
    if p >= LABEL_MEDIUM:
        return "Medium likelihood"
    return "Low likelihood"
