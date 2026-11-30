from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.title import Title
from src.schemas.title import TitleCreate, TitleUpdate


class DuplicateTitleError(Exception):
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
    skip: int = 0,
    limit: int = 20,
):
    query = db.query(Title)

    if q:
        # % ani _ he LIKE che special characters aahet, mhanun escape karto
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.filter(Title.title.ilike(f"%{escaped}%", escape="\\"))

    if year is not None:
        query = query.filter(Title.release_year == year)

    if language:
        query = query.filter(func.lower(Title.language) == language.strip().lower())

    if content_type:
        query = query.filter(Title.content_type == content_type)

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