"""add authentication, resource ownership, and request limits

Revision ID: b127c3d74f29
Revises: f36fcbf7997d
Create Date: 2026-12-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b127c3d74f29"
down_revision: Union[str, None] = "f36fcbf7997d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index(
        "ix_auth_sessions_user_expires",
        "auth_sessions",
        ["user_id", "expires_at"],
    )

    op.create_table(
        "auth_rate_limits",
        sa.Column("bucket_hash", sa.String(length=64), nullable=False),
        sa.Column("window_start", sa.Integer(), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("bucket_hash"),
    )
    op.create_index(
        "ix_auth_rate_limits_window_start",
        "auth_rate_limits",
        ["window_start"],
    )

    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_conversations_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(
            "ix_conversations_user_updated",
            ["user_id", "updated_at"],
        )

    with op.batch_alter_table("missions") as batch:
        batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_missions_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_missions_user_created", ["user_id", "created_at"])

    with op.batch_alter_table("model_usage") as batch:
        batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_model_usage_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_model_usage_user_created", ["user_id", "created_at"])

    with op.batch_alter_table("execution_events") as batch:
        batch.add_column(sa.Column("user_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_execution_events_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(
            "ix_execution_events_user_created",
            ["user_id", "created_at"],
        )


def downgrade() -> None:
    with op.batch_alter_table("execution_events") as batch:
        batch.drop_index("ix_execution_events_user_created")
        batch.drop_constraint("fk_execution_events_user_id_users", type_="foreignkey")
        batch.drop_column("user_id")

    with op.batch_alter_table("model_usage") as batch:
        batch.drop_index("ix_model_usage_user_created")
        batch.drop_constraint("fk_model_usage_user_id_users", type_="foreignkey")
        batch.drop_column("user_id")

    with op.batch_alter_table("missions") as batch:
        batch.drop_index("ix_missions_user_created")
        batch.drop_constraint("fk_missions_user_id_users", type_="foreignkey")
        batch.drop_column("user_id")

    with op.batch_alter_table("conversations") as batch:
        batch.drop_index("ix_conversations_user_updated")
        batch.drop_constraint(
            "fk_conversations_user_id_users",
            type_="foreignkey",
        )
        batch.drop_column("user_id")

    op.drop_index(
        "ix_auth_rate_limits_window_start",
        table_name="auth_rate_limits",
    )
    op.drop_table("auth_rate_limits")
    op.drop_index("ix_auth_sessions_user_expires", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
