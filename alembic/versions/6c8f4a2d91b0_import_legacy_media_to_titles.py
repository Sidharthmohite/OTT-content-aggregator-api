"""Copy legacy movie and series records into the shared titles catalog.

The legacy tables are deliberately retained as a backup during this transition.

Revision ID: 6c8f4a2d91b0
Revises: d04e7f16fe37
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6c8f4a2d91b0"
down_revision: Union[str, None] = "d04e7f16fe37"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table(name: str, *, include_content_type: bool = False):
    columns = [
        sa.column("id", sa.Integer),
        sa.column("title", sa.String(255)),
        sa.column("description", sa.Text),
        sa.column("release_year", sa.Integer),
        sa.column("language", sa.String(100)),
        sa.column("created_at", sa.DateTime(timezone=True)),
    ]

    if name in ("titles", "movies"):
        columns.append(sa.column("duration_minutes", sa.Integer))

    if name in ("titles", "web_series"):
        columns.append(sa.column("number_of_seasons", sa.Integer))

    if include_content_type:
        columns.append(sa.column("content_type", sa.String(20)))

    return sa.table(name, *columns)


def _identity(title, content_type, release_year, language):
    return (title, content_type, release_year, language)


def upgrade() -> None:
    connection = op.get_bind()
    titles = _table("titles", include_content_type=True)

    existing = {
        _identity(row.title, row.content_type, row.release_year, row.language)
        for row in connection.execute(
            sa.select(
                titles.c.title,
                titles.c.content_type,
                titles.c.release_year,
                titles.c.language,
            )
        )
    }

    for legacy_name, content_type in (
        ("movies", "movie"),
        ("web_series", "web_series"),
    ):
        legacy = _table(legacy_name)

        for row in connection.execute(sa.select(legacy)).mappings():
            identity = _identity(
                row.title,
                content_type,
                row.release_year,
                row.language,
            )

            if identity in existing:
                existing_title = connection.execute(
                    sa.select(
                        titles.c.id,
                        titles.c.description,
                        titles.c.duration_minutes,
                        titles.c.number_of_seasons,
                    ).where(
                        titles.c.title == row.title,
                        titles.c.content_type == content_type,
                        titles.c.release_year == row.release_year,
                        titles.c.language == row.language,
                    )
                ).mappings().one()

                updates = {}

                if (
                    existing_title["description"] is None
                    and row.description is not None
                ):
                    updates["description"] = row.description

                if content_type == "movie":
                    if (
                        existing_title["duration_minutes"] is None
                        and row.duration_minutes is not None
                    ):
                        updates["duration_minutes"] = row.duration_minutes
                elif (
                    existing_title["number_of_seasons"] is None
                    and row.number_of_seasons is not None
                ):
                    updates["number_of_seasons"] = row.number_of_seasons

                if updates:
                    connection.execute(
                        sa.update(titles)
                        .where(titles.c.id == existing_title["id"])
                        .values(**updates)
                    )

                continue

            values = {
                "title": row.title,
                "description": row.description,
                "content_type": content_type,
                "release_year": row.release_year,
                "language": row.language,
                "duration_minutes": (
                    row.duration_minutes if content_type == "movie" else None
                ),
                "number_of_seasons": (
                    row.number_of_seasons
                    if content_type == "web_series"
                    else None
                ),
            }

            if row.created_at is not None:
                values["created_at"] = row.created_at

            connection.execute(sa.insert(titles).values(**values))
            existing.add(identity)


def downgrade() -> None:
    """Copy catalog records back without deleting original legacy rows."""
    connection = op.get_bind()
    titles = _table("titles", include_content_type=True)

    legacy_tables = {
        "movie": _table("movies"),
        "web_series": _table("web_series"),
    }

    existing = {}

    for content_type, legacy in legacy_tables.items():
        existing[content_type] = {
            _identity(row.title, content_type, row.release_year, row.language)
            for row in connection.execute(
                sa.select(
                    legacy.c.title,
                    legacy.c.release_year,
                    legacy.c.language,
                )
            )
        }

    catalog_rows = list(connection.execute(sa.select(titles)).mappings())

    # Check first so downgrade cannot partially copy rows before failing.
    for row in catalog_rows:
        content_type = row.content_type
        identity = _identity(
            row.title,
            content_type,
            row.release_year,
            row.language,
        )

        if (
            content_type == "web_series"
            and identity not in existing[content_type]
            and row.number_of_seasons is None
        ):
            raise RuntimeError(
                f"Cannot downgrade title {row.id}: "
                "web series has no number_of_seasons."
            )

    for row in catalog_rows:
        content_type = row.content_type
        identity = _identity(
            row.title,
            content_type,
            row.release_year,
            row.language,
        )

        if identity in existing[content_type]:
            continue

        values = {
            "title": row.title,
            "description": row.description,
            "release_year": row.release_year,
            "language": row.language,
        }

        if content_type == "movie":
            values["duration_minutes"] = row.duration_minutes
        else:
            values["number_of_seasons"] = row.number_of_seasons

        if row.created_at is not None:
            values["created_at"] = row.created_at

        connection.execute(
            sa.insert(legacy_tables[content_type]).values(**values)
        )
        existing[content_type].add(identity)