"""Compatibility operations for movies backed by the shared Title catalog."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models.title import Title
from src.schemas.movie import MovieCreate, MovieUpdate
from src.services.catalog_service import DuplicateTitleError, commit_title


def _movie_query(db: Session):
    return db.query(Title).filter(Title.content_type == "movie")


def get_movies(db: Session):
    return _movie_query(db).order_by(Title.id).all()


def get_movie(db: Session, movie_id: int):
    return _movie_query(db).filter(Title.id == movie_id).first()


def is_duplicate_movie(
    db: Session,
    title: str,
    release_year: int,
    language: str,
    exclude_id: int | None = None,
):
    query = _movie_query(db).filter(
        func.lower(Title.title) == func.lower(title.strip()),
        Title.release_year == release_year,
        func.lower(Title.language) == func.lower(language.strip()),
    )
    if exclude_id is not None:
        query = query.filter(Title.id != exclude_id)
    return query.first() is not None


def create_movie(db: Session, movie_data: MovieCreate):
    values = movie_data.model_dump()
    if is_duplicate_movie(
        db, values["title"], values["release_year"], values["language"]
    ):
        return None

    movie = Title(content_type="movie", **values)
    db.add(movie)
    try:
        commit_title(db)
    except DuplicateTitleError:
        return None
    db.refresh(movie)
    return movie


def update_movie(db: Session, movie_id: int, movie_data: MovieUpdate):
    movie = get_movie(db, movie_id)
    if movie is None:
        return None

    changes = movie_data.model_dump(exclude_unset=True)
    if is_duplicate_movie(
        db,
        changes.get("title", movie.title),
        changes.get("release_year", movie.release_year),
        changes.get("language", movie.language),
        exclude_id=movie_id,
    ):
        return "duplicate"

    for field, value in changes.items():
        setattr(movie, field, value)
    try:
        commit_title(db)
    except DuplicateTitleError:
        return "duplicate"
    db.refresh(movie)
    return movie


def delete_movie(db: Session, movie_id: int):
    movie = get_movie(db, movie_id)
    if movie is None:
        return False
    db.delete(movie)
    db.commit()
    return True
