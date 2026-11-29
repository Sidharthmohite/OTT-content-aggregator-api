"""Create movies and web series tables.

Revision ID: d04e7f16fe37
Revises: 1fdd48ea065c
Create Date: 2026-11-29 14:27:40.398920
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Alembic uses these IDs to place this migration after the timestamp migration.
revision: str = "d04e7f16fe37"
down_revision: Union[str, None] = "1fdd48ea065c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Match the Movie model. A movie's duration is optional.
    op.create_table(
        "movies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("release_year", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=100), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_movies_id"), "movies", ["id"])
    op.create_index(op.f("ix_movies_title"), "movies", ["title"])

    # Match the WebSeries model. A web series requires a season count.
    op.create_table(
        "web_series",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("release_year", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=100), nullable=False),
        sa.Column("number_of_seasons", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_web_series_id"), "web_series", ["id"])
    op.create_index(op.f("ix_web_series_title"), "web_series", ["title"])


def downgrade() -> None:
    # Reverse this migration. Dropping the tables also removes their data.
    op.drop_index(op.f("ix_web_series_title"), table_name="web_series")
    op.drop_index(op.f("ix_web_series_id"), table_name="web_series")
    op.drop_table("web_series")

    op.drop_index(op.f("ix_movies_title"), table_name="movies")
    op.drop_index(op.f("ix_movies_id"), table_name="movies")
    op.drop_table("movies")