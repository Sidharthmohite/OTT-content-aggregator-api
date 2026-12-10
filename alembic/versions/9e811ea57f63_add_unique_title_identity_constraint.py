"""add unique title identity constraint

Revision ID: 9e811ea57f63
Revises: bdfe0e261206
Create Date: 2026-11-19 01:39:39.337598

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9e811ea57f63'
down_revision: Union[str, None] = 'bdfe0e261206'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("titles") as batch_op:
        batch_op.create_unique_constraint(
            "uq_titles_identity",
            ["title", "content_type", "release_year", "language"],
        )


def downgrade() -> None:
    with op.batch_alter_table("titles") as batch_op:
        batch_op.drop_constraint("uq_titles_identity", type_="unique")