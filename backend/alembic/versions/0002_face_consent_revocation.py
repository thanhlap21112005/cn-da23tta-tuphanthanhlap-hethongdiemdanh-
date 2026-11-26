"""Add consent and revocation metadata for biometric templates.

Revision ID: 0002_face_consent
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_face_consent"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQLite supports ADD COLUMN without rewriting/deleting existing rows.
    op.add_column("khuon_mat", sa.Column("consent_at", sa.DateTime(), nullable=True))
    op.add_column("khuon_mat", sa.Column("revoked_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("khuon_mat") as batch_op:
        batch_op.drop_column("revoked_at")
        batch_op.drop_column("consent_at")
