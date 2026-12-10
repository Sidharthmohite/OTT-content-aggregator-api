from sqlalchemy.orm import Session

from src.models.genre import Genre
from src.models.title import Title


def _like_pattern(text: str) -> str:
    escaped = (
        text.strip()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return f"%{escaped}%"


def search_movies(db: Session, title: str) -> list[Title]:
    return (
        db.query(Title)
        .filter(
            Title.content_type == "movie",
            Title.title.ilike(_like_pattern(title), escape="\\"),
        )
        .order_by(Title.title)
        .all()
    )


def search_web_series(db: Session, title: str) -> list[Title]:
    return (
        db.query(Title)
        .filter(
            Title.content_type == "web_series",
            Title.title.ilike(_like_pattern(title), escape="\\"),
        )
        .order_by(Title.title)
        .all()
    )


def _titles_by_type(db: Session, genre_id: int, content_type: str) -> list[Title]:
    return (
        db.query(Title)
        .filter(
            Title.genres.any(Genre.id == genre_id),
            Title.content_type == content_type,
        )
        .order_by(Title.title)
        .all()
    )


def _genre_content(db: Session, genre: Genre) -> dict:
    return {
        "genre_id": genre.id,
        "genre_name": genre.name,
        "movies": _titles_by_type(db, genre.id, "movie"),
        "web_series": _titles_by_type(db, genre.id, "web_series"),
    }


def get_genre_content_by_id(db: Session, genre_id: int) -> dict | None:
    genre = db.query(Genre).filter(Genre.id == genre_id).first()
    return _genre_content(db, genre) if genre else None


def get_genre_content_by_name(db: Session, name: str) -> dict | None:
    genre = db.query(Genre).filter(Genre.name == name.strip()).first()
    return _genre_content(db, genre) if genre else None
