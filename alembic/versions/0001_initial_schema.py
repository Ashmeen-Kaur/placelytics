"""Initial Placelytics schema (users, students, skills, assessments, projects, certifications,
companies, applications, placements, readiness snapshots).

Baseline migration: it creates every table defined by the SQLAlchemy models at this
revision. Future schema changes should be generated with
`alembic revision --autogenerate -m "..."`.

Revision ID: 0001
Revises:
Create Date: 2026-10-01
"""
import sys
from pathlib import Path

from alembic import op

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    from app.core.database import Base
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    from app.core.database import Base
    import app.models  # noqa: F401
    Base.metadata.drop_all(bind=op.get_bind())
