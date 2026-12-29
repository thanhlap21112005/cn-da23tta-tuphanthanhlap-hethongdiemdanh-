"""Add an audit log for sensitive operations.

Revision ID: 0004_audit_log
Revises: 0003_face_workflow
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_audit_log"
down_revision = "0003_face_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "nhat_ky_thao_tac",
        sa.Column("id", sa.Unicode(36), primary_key=True),
        sa.Column("nguoi_dung_id", sa.Unicode(36), sa.ForeignKey("nguoi_dung.id"), nullable=True),
        sa.Column("ten_dang_nhap", sa.Unicode(80), nullable=False),
        sa.Column("hanh_dong", sa.Unicode(50), nullable=False),
        sa.Column("doi_tuong", sa.Unicode(50), nullable=False),
        sa.Column("doi_tuong_id", sa.Unicode(80), nullable=True),
        sa.Column("chi_tiet", sa.Unicode(1000), nullable=True),
        sa.Column("thoi_gian", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_nhat_ky_thao_tac_thoi_gian", "nhat_ky_thao_tac", ["thoi_gian"])


def downgrade() -> None:
    op.drop_index("ix_nhat_ky_thao_tac_thoi_gian", table_name="nhat_ky_thao_tac")
    op.drop_table("nhat_ky_thao_tac")
