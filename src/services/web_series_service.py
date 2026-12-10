"""Compatibility operations for series backed by the shared Title catalog."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models.title import Title
from src.schemas.web_series import WebSeriesCreate, WebSeriesUpdate
from src.services.catalog_service import DuplicateTitleError, commit_title


def _series_query(db: Session):
    return db.query(Title).filter(Title.content_type == "web_series")


def get_web_series_list(db: Session):
    return _series_query(db).order_by(Title.id).all()


def get_web_series(db: Session, series_id: int):
    return _series_query(db).filter(Title.id == series_id).first()


def is_duplicate_web_series(
    db: Session,
    title: str,
    release_year: int,
    language: str,
    exclude_id: int | None = None,
):
    query = _series_query(db).filter(
        func.lower(Title.title) == func.lower(title.strip()),
        Title.release_year == release_year,
        func.lower(Title.language) == func.lower(language.strip()),
    )
    if exclude_id is not None:
        query = query.filter(Title.id != exclude_id)
    return query.first() is not None


def create_web_series(db: Session, series_data: WebSeriesCreate):
    values = series_data.model_dump()
    if is_duplicate_web_series(
        db, values["title"], values["release_year"], values["language"]
    ):
        return None

    series = Title(content_type="web_series", **values)
    db.add(series)
    try:
        commit_title(db)
    except DuplicateTitleError:
        return None
    db.refresh(series)
    return series


def update_web_series(
    db: Session,
    series_id: int,
    series_data: WebSeriesUpdate,
):
    series = get_web_series(db, series_id)
    if series is None:
        return None

    changes = series_data.model_dump(exclude_unset=True)
    if is_duplicate_web_series(
        db,
        changes.get("title", series.title),
        changes.get("release_year", series.release_year),
        changes.get("language", series.language),
        exclude_id=series_id,
    ):
        return "duplicate"

    for field, value in changes.items():
        setattr(series, field, value)
    try:
        commit_title(db)
    except DuplicateTitleError:
        return "duplicate"
    db.refresh(series)
    return series


def delete_web_series(db: Session, series_id: int):
    series = get_web_series(db, series_id)
    if series is None:
        return False
    db.delete(series)
    db.commit()
    return True
