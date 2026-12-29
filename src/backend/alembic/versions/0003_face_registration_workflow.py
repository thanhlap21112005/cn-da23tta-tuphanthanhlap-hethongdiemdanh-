"""Add versioned face collection and embedding workflow.

Revision ID: 0003_face_workflow
Revises: 0002_face_consent
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_face_workflow"
down_revision = "0002_face_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sinh_vien", sa.Column("face_status", sa.Unicode(30), nullable=False, server_default="NOT_REGISTERED"))
    op.add_column("sinh_vien", sa.Column("face_registration_version", sa.Integer(), nullable=False, server_default="0"))
    # Existing non-revoked templates were the only supported workflow before this
    # migration, so keep them usable rather than invalidating stored biometric data.
    op.execute("UPDATE sinh_vien SET face_status = 'TRAINED' WHERE face_registered = 1")
    op.create_table("phien_dang_ky_khuon_mat",
        sa.Column("id", sa.Unicode(36), primary_key=True),
        sa.Column("sinh_vien_id", sa.Unicode(36), sa.ForeignKey("sinh_vien.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False), sa.Column("status", sa.Unicode(30), nullable=False),
        sa.Column("target_count", sa.Integer(), nullable=False), sa.Column("collected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_count", sa.Integer(), nullable=False, server_default="0"), sa.Column("embedding_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("embedding_dimension", sa.Integer()), sa.Column("processing_time_ms", sa.Float()), sa.Column("failure_reason", sa.Unicode(500)),
        sa.Column("consent_at", sa.DateTime(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("sinh_vien_id", "version", name="uq_face_registration_student_version"))
    op.create_table("anh_khuon_mat",
        sa.Column("id", sa.Unicode(36), primary_key=True), sa.Column("phien_dang_ky_id", sa.Unicode(36), sa.ForeignKey("phien_dang_ky_khuon_mat.id"), nullable=False),
        sa.Column("sinh_vien_id", sa.Unicode(36), sa.ForeignKey("sinh_vien.id"), nullable=False), sa.Column("file_path", sa.Unicode(500), nullable=False), sa.Column("sha256", sa.Unicode(64), nullable=False),
        sa.Column("brightness", sa.Float(), nullable=False), sa.Column("sharpness", sa.Float(), nullable=False), sa.Column("yaw", sa.Float()), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("phien_dang_ky_id", "sha256", name="uq_face_image_registration_hash"))
    op.create_table("embedding_khuon_mat",
        sa.Column("id", sa.Unicode(36), primary_key=True), sa.Column("phien_dang_ky_id", sa.Unicode(36), sa.ForeignKey("phien_dang_ky_khuon_mat.id"), nullable=False),
        sa.Column("sinh_vien_id", sa.Unicode(36), sa.ForeignKey("sinh_vien.id"), nullable=False), sa.Column("anh_id", sa.Unicode(36), sa.ForeignKey("anh_khuon_mat.id")),
        sa.Column("embedding", sa.JSON(), nullable=False), sa.Column("model_name", sa.Unicode(80), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False))


def downgrade() -> None:
    op.drop_table("embedding_khuon_mat")
    op.drop_table("anh_khuon_mat")
    op.drop_table("phien_dang_ky_khuon_mat")
    with op.batch_alter_table("sinh_vien") as batch_op:
        batch_op.drop_column("face_registration_version")
        batch_op.drop_column("face_status")
