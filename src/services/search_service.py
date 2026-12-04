from sqlalchemy.orm import Session

from src.models.genre import Genre
from src.models.movie import Movie
from src.models.title import Title
from src.models.web_series import WebSeries


def _like_pattern(text: str) -> str:
    escaped = (
        text.strip()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return f"%{escaped}%"


def _paginate(query, limit: int | None, offset: int):
    if offset:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)
    return query


def count_movies(db: Session, title: str) -> int:
    return (
        db.query(Movie)
        .filter(Movie.title.ilike(_like_pattern(title), escape="\\"))
        .count()
    )


def search_movies(
    db: Session, title: str, limit: int | None = None, offset: int = 0
) -> list[Movie]:
    query = (
        db.query(Movie)
        .filter(Movie.title.ilike(_like_pattern(title), escape="\\"))
        .order_by(Movie.title, Movie.id)
    )
    return _paginate(query, limit, offset).all()


def count_web_series(db: Session, title: str) -> int:
    return (
        db.query(WebSeries)
        .filter(WebSeries.title.ilike(_like_pattern(title), escape="\\"))
        .count()
    )


def search_web_series(
    db: Session, title: str, limit: int | None = None, offset: int = 0
) -> list[WebSeries]:
    query = (
        db.query(WebSeries)
        .filter(WebSeries.title.ilike(_like_pattern(title), escape="\\"))
        .order_by(WebSeries.title, WebSeries.id)
    )
    return _paginate(query, limit, offset).all()


def _titles_by_type(
    db: Session,
    genre_id: int,
    content_type: str,
    limit: int | None = None,
    offset: int = 0,
) -> list[Title]:
    query = (
        db.query(Title)
        .filter(
            Title.genres.any(Genre.id == genre_id),
            Title.content_type == content_type,
        )
        .order_by(Title.title, Title.id)
    )
    return _paginate(query, limit, offset).all()


def _genre_content(
    db: Session, genre: Genre, limit: int | None = None, offset: int = 0
) -> dict:
    return {
        "genre_id": genre.id,
        "genre_name": genre.name,
        "movies": _titles_by_type(db, genre.id, "movie", limit, offset),
        "web_series": _titles_by_type(db, genre.id, "web_series", limit, offset),
    }


def get_genre_content_by_id(
    db: Session, genre_id: int, limit: int | None = None, offset: int = 0
) -> dict | None:
    genre = db.query(Genre).filter(Genre.id == genre_id).first()
    return _genre_content(db, genre, limit, offset) if genre else None


def get_genre_content_by_name(
    db: Session, name: str, limit: int | None = None, offset: int = 0
) -> dict | None:
    genre = (
        db.query(Genre)
        .filter(Genre.name == name.strip())
        .first()
    )
    return _genre_content(db, genre, limit, offset) if genre else None
