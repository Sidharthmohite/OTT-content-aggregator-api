from sqlalchemy import and_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.models.genre import Genre
from src.models.platform import Platform
from src.models.title import Title
from src.schemas.title import TitleCreate, TitleUpdate


class DuplicateTitleError(Exception):
    pass


class NotFoundError(Exception):
    pass


def commit_title(db: Session):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )
        sqlite_duplicate = (
            "UNIQUE constraint failed: titles.title, "
            "titles.content_type, titles.release_year, titles.language"
        )

        if (
            constraint_name == "uq_titles_identity"
            or sqlite_duplicate in str(exc.orig)
        ):
            raise DuplicateTitleError(
                "A title with the same name, content type, "
                "release year, and language already exists."
            ) from exc

        raise


def get_titles(
    db: Session,
    q: str | None = None,
    year: int | None = None,
    language: str | None = None,
    content_type: str | None = None,
    platform_id: int | None = None,
    genre_id: int | None = None,
    skip: int = 0,
    limit: int = 20,
    *,
    platform_name: str | None = None,
    max_age: int | None = None,
):
    query = db.query(Title).options(
        selectinload(Title.platforms),
        selectinload(Title.genres),
    )

    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.filter(Title.title.ilike(f"%{escaped}%", escape="\\"))

    if year is not None:
        query = query.filter(Title.release_year == year)

    if language:
        query = query.filter(func.lower(Title.language) == language.strip().lower())

    if content_type:
        query = query.filter(Title.content_type == content_type)

    if max_age is not None:
        query = query.filter(Title.minimum_age <= max_age)

    platform_filters = []
    if platform_id is not None:
        platform_filters.append(Platform.id == platform_id)
    if platform_name is not None:
        platform_filters.append(Platform.name == platform_name)
    if platform_filters:
        query = query.filter(Title.platforms.any(and_(*platform_filters)))

    if genre_id is not None:
        query = query.filter(Title.genres.any(Genre.id == genre_id))

    return query.order_by(Title.id).offset(skip).limit(limit).all()


def get_title(db: Session, title_id: int):
    return db.query(Title).filter(Title.id == title_id).first()


def create_title(db: Session, title_data: TitleCreate):
    new_title = Title(**title_data.model_dump())

    db.add(new_title)
    commit_title(db)
    db.refresh(new_title)

    return new_title


def update_title(
    db: Session,
    title_id: int,
    title_data: TitleUpdate,
):
    title = get_title(db, title_id)

    if title is None:
        return None

    changes = title_data.model_dump(exclude_unset=True)

    current_data = {
        field: getattr(title, field)
        for field in TitleCreate.model_fields
    }

    validated = TitleCreate.model_validate({
        **current_data,
        **changes,
    })

    for field in changes:
        setattr(title, field, getattr(validated, field))

    commit_title(db)
    db.refresh(title)

    return title


def delete_title(db: Session, title_id: int):
    title = get_title(db, title_id)

    if title is None:
        return False

    db.delete(title)
    db.commit()

    return True


# ---- Title <-> Platform / Genre links ----

def _add_link(db: Session, title_id: int, model, related_id: int,
              relation: str, label: str):
    title = get_title(db, title_id)
    if title is None:
        raise NotFoundError("Title not found")

    related = db.get(model, related_id)
    if related is None:
        raise NotFoundError(f"{label} not found")

    items = getattr(title, relation)
    if related not in items:
        items.append(related)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()

    db.refresh(title)
    return title


def _remove_link(db: Session, title_id: int, model, related_id: int,
                 relation: str, label: str):
    title = get_title(db, title_id)
    if title is None:
        raise NotFoundError("Title not found")

    related = db.get(model, related_id)
    if related is None:
        raise NotFoundError(f"{label} not found")

    items = getattr(title, relation)
    if related not in items:
        raise NotFoundError(f"Title is not linked to this {label.lower()}")

    items.remove(related)
    db.commit()
    db.refresh(title)
    return title


def add_platform(db: Session, title_id: int, platform_id: int):
    return _add_link(db, title_id, Platform, platform_id, "platforms", "Platform")


def remove_platform(db: Session, title_id: int, platform_id: int):
    return _remove_link(db, title_id, Platform, platform_id, "platforms", "Platform")


def add_genre(db: Session, title_id: int, genre_id: int):
    return _add_link(db, title_id, Genre, genre_id, "genres", "Genre")


def remove_genre(db: Session, title_id: int, genre_id: int):
    return _remove_link(db, title_id, Genre, genre_id, "genres", "Genre")