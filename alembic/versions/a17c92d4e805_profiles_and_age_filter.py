"""Add user profiles and title age limits.

Revision ID: a17c92d4e805
Revises: 6c8f4a2d91b0
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a17c92d4e805"
down_revision: Union[str, None] = "6c8f4a2d91b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "titles",
        sa.Column("minimum_age", sa.Integer(), nullable=False, server_default="0"),
    )
    with op.batch_alter_table("titles") as batch_op:
        batch_op.create_check_constraint(
            "ck_titles_minimum_age",
            "minimum_age IN (0, 7, 13, 16, 18)",
        )

    op.create_table(
        "profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "is_kids_profile",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("max_age", sa.Integer(), nullable=False, server_default="18"),
        sa.Column(
            "is_default",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("user_id", "name", name="uq_profiles_user_name"),
        sa.CheckConstraint(
            "max_age IN (0, 7, 13, 16, 18)",
            name="ck_profiles_max_age",
        ),
        sa.CheckConstraint(
            "is_kids_profile = false OR max_age <= 13",
            name="ck_kids_profile_max_age",
        ),
    )
    op.create_index("ix_profiles_user_id", "profiles", ["user_id"])

    bind = op.get_bind()
    users = sa.table(
        "users",
        sa.column("id", sa.Integer),
        sa.column("username", sa.String(50)),
        sa.column("full_name", sa.String(100)),
    )
    profiles = sa.table(
        "profiles",
        sa.column("user_id", sa.Integer),
        sa.column("name", sa.String(80)),
        sa.column("is_kids_profile", sa.Boolean),
        sa.column("max_age", sa.Integer),
        sa.column("is_default", sa.Boolean),
    )
    for user in bind.execute(
        sa.select(users.c.id, users.c.username, users.c.full_name)
    ).mappings():
        profile_name = (user.full_name or user.username or "Main profile").strip()
        bind.execute(
            sa.insert(profiles).values(
                user_id=user.id,
                name=profile_name[:80] or "Main profile",
                is_kids_profile=False,
                max_age=18,
                is_default=True,
            )
        )


def downgrade() -> None:
    op.drop_index("ix_profiles_user_id", table_name="profiles")
    op.drop_table("profiles")
    with op.batch_alter_table("titles") as batch_op:
        batch_op.drop_constraint("ck_titles_minimum_age", type_="check")
        batch_op.drop_column("minimum_age")
