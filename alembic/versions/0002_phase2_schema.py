"""Phase 2: company readiness requirement + scoring weights, recommendations, resumes, knowledge documents,
interventions and the model registry.

Idempotent: skips anything already present (a fresh database created by revision 0001 from the current models
already contains these objects).

Revision ID: 0002
Revises: 0001
"""
import sys
from pathlib import Path

import sqlalchemy as sa
from alembic import op

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = {c["name"] for c in insp.get_columns("companies")}
    if "minimum_readiness" not in cols:
        op.add_column("companies", sa.Column("minimum_readiness", sa.Float(), nullable=False, server_default="0"))
    if "scoring_weights" not in cols:
        op.add_column("companies", sa.Column("scoring_weights", sa.JSON(), nullable=True))
    from app.core.database import Base
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=bind)          # creates only the missing Phase 2 tables


def downgrade() -> None:
    bind = op.get_bind()
    for t in ("model_versions", "intervention_participants", "interventions", "document_chunks", "knowledge_documents",
              "resume_analyses", "resumes", "recommendations"):
        op.execute(sa.text(f"DROP TABLE IF EXISTS {t}"))
    with op.batch_alter_table("companies") as batch:
        batch.drop_column("scoring_weights")
        batch.drop_column("minimum_readiness")
