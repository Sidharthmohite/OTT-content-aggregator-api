from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.schemas.movie import MovieResponse
from src.schemas.web_series import WebSeriesResponse
from src.services import search_service

router = APIRouter()


class GenreTitleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    content_type: str
    release_year: int
    language: str
    duration_minutes: int | None = None
    number_of_seasons: int | None = None
    created_at: datetime | None = None


class GenreContentResponse(BaseModel):
    genre_id: int
    genre_name: str
    movies: list[GenreTitleResponse]
    web_series: list[GenreTitleResponse]


@router.get(
    "/movies/search",
    response_model=list[MovieResponse],
    tags=["Movies"],
    summary="Search movies by title (partial, case-insensitive)",
    responses={
        400: {"description": "Search title cannot be empty"},
        404: {"description": "No movies found"},
    },
)
def search_movies(
    title: str = Query(..., min_length=1, description="Full or partial movie title"),
    db: Session = Depends(get_db),
):
    if not title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search title cannot be empty",
        )
    movies = search_service.search_movies(db, title)
    if not movies:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No movies found matching '{title.strip()}'",
        )
    return movies


@router.get(
    "/web-series/search",
    response_model=list[WebSeriesResponse],
    tags=["Web Series"],
    summary="Search web series by title (partial, case-insensitive)",
    responses={
        400: {"description": "Search title cannot be empty"},
        404: {"description": "No web series found"},
    },
)
def search_web_series(
    title: str = Query(..., min_length=1, description="Full or partial web series title"),
    db: Session = Depends(get_db),
):
    if not title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search title cannot be empty",
        )
    series = search_service.search_web_series(db, title)
    if not series:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No web series found matching '{title.strip()}'",
        )
    return series


@router.get(
    "/genres/{genre_id}/content",
    response_model=GenreContentResponse,
    tags=["Genres"],
    summary="Get movies and web series of a genre by ID",
    responses={404: {"description": "Genre not found"}},
)
def get_content_by_genre_id(genre_id: int, db: Session = Depends(get_db)):
    result = search_service.get_genre_content_by_id(db, genre_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Genre not found with id: {genre_id}",
        )
    return result


@router.get(
    "/genres/content/by-name",
    response_model=GenreContentResponse,
    tags=["Genres"],
    summary="Get movies and web series of a genre by name",
    responses={
        400: {"description": "Genre name cannot be empty"},
        404: {"description": "Genre not found"},
    },
)
def get_content_by_genre_name(
    name: str = Query(..., min_length=1, description="Genre name, e.g. Sci-Fi"),
    db: Session = Depends(get_db),
):
    if not name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Genre name cannot be empty",
        )
    result = search_service.get_genre_content_by_name(db, name)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Genre not found with name: {name.strip()}",
        )
    return result
