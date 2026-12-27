# Placelytics – AI-Powered Campus Placement & Career Readiness Platform

Placelytics is a campus placement and career readiness platform designed to help students understand their placement preparation and help placement teams make more informed decisions.

The platform analyses academic performance, technical skills, assessments, projects and resume information to generate readiness scores, placement predictions and personalised improvement recommendations.

It also provides tools for placement officers to monitor student progress, analyse skill gaps and identify candidates who match specific company requirements.

# Features

# 1. Student Readiness & Machine Learning
- Readiness score calculated on a 0–100 scale.
- Placement probability prediction using Logistic Regression, Random Forest and optionally XGBoost.
- SHAP-based explanations to understand model predictions, with a documented fallback when SHAP is unavailable.
- Readiness history and progress tracking.

# 2. Skill Gap Analysis & Recommendations
- Identifies gaps in technical and professional skills.
- Suggests improvement activities based on assessments, projects and company requirements.
- Tracks recommended actions and student progress.

# 3. Resume Analysis
- PDF resume upload and text extraction.
- Resume scoring using predefined criteria.
- Comparison of student skills with company job requirements.
- Optional AI-based resume feedback using OpenAI or Anthropic.

# 4. AI Assistant
- Retrieves information from placement policies and job descriptions.
- Uses database information to answer relevant queries.
- Provides source references for retrieved documents.
- Supports optional OpenAI and Anthropic integration.

# 5. Placement Analytics
- Tracks student performance across assessments and training programmes.
- Compares pre-training and post-training performance.
- Provides cohort-based analytics and CSV exports.
- Includes improvement and comparison reports.

# 6. Company & Candidate Matching
- Matches student profiles against company requirements.
- Uses multiple factors to calculate compatibility scores.
- Explains matching results and identifies areas for improvement.
- Records placement outcomes for reporting.

# 7. Model Management
- Model training and validation.
- Model activation and rollback.
- Model registry and performance monitoring.
- Drift and prediction quality monitoring.

# 8. Student Registration & Data Management
- Student registration by TPO and Admin.
- Academic profiles, skills and assessment scores.
- CSV import with preview and validation.
- Student and placement data exports.

# 9. Role-Based Access
The platform supports four user roles:
- **ADMIN:** Platform and user management.
- **TPO:** Student records, placement activities and analytics.
- **FACULTY:** Student progress and academic information.
- **STUDENT:** Personal readiness scores, assessments and recommendations.

# Technology Stack

| Component | Technologies |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React |
| Database | SQLite, PostgreSQL |
| Machine Learning | Scikit-learn, XGBoost |
| Model Explainability | SHAP |
| Data Processing | Pandas, NumPy |
| AI Integration | OpenAI, Anthropic |
| Retrieval | NumPy, optional FAISS |
| Authentication | JWT |
| Testing | Pytest, Vitest |
| Deployment | Docker, Docker Compose |

# Project Structure

```text
Placelytics/
│
├── backend/
│   ├── app/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   └── package.json
│
├── ml/
│   ├── models/
│   ├── training/
│   └── tests/
│
├── scripts/
├── docs/
├── storage/
│
├── docker-compose.yml
├── .env.example
└── README.md
```

# Installation and Setup

# Prerequisites

Make sure you have installed:

- Python 3.10 or later (use a version compatible with the project dependencies).
- Node.js and npm.
- Git.
- PostgreSQL if you intend to use PostgreSQL instead of SQLite.
- Docker (optional).

# Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

# Install backend dependencies

```powershell
pip install -r backend\requirements.txt
```

# Configure environment variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

For local SQLite development, comment out the PostgreSQL `DATABASE_URL` setting in `.env` if the application is configured to use SQLite as its fallback.

Review the remaining environment variables before starting the application.

# Generate data and train the model

```powershell
python -m scripts.generate_synthetic_data
python -m ml.training.train
```

# Initialise the database

```powershell
python -m scripts.init_db
```

Alternatively, use database migrations:

```powershell
alembic upgrade head
```

# Seed the database

```powershell
python -m scripts.seed_db --reset
```

# Check the installation and run tests

```powershell
python -m scripts.doctor
python -m pytest
```

# Start the backend

```powershell
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend API documentation will be available at:

http://127.0.0.1:8000/docs

# Start the frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the application at:

http://localhost:5173

# AI Integration

The platform can run without an external AI API key.

To enable AI-generated feedback, configure the following variables in `.env`:

```env
LLM_PROVIDER=openai
LLM_MODEL=your-model-name
OPENAI_API_KEY=your-api-key
```

Alternatively, configure Anthropic credentials.

FAISS can also be enabled for document retrieval by installing `faiss-cpu` and setting `VECTOR_BACKEND=faiss`.

# Demo Accounts

The project includes predefined development accounts using synthetic data.

| Role | Email | Password |
|---|---|---|
| Admin | admin@placelytics.demo | Admin@123 |
| TPO | tpo@placelytics.demo | Tpo@12345 |
| Faculty | faculty@placelytics.demo | Faculty@123 |
| Student | student001@placelytics.demo | Student@123 |

Additional student accounts are available in the seed data.

These credentials are intended for local demonstrations only. Change them before deploying the application.

# Future Improvements

- Integration with real placement cell data.
- Additional machine learning models and evaluation.
- More detailed student performance analytics.
- Integration with external recruitment platforms.
- Improved resume analysis and career recommendations.

# License

This project is licensed under the MIT License.