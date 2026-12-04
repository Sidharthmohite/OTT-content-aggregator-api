from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from src.core import cache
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


def _require_text(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} cannot be empty",
        )
    return cleaned


def _paged_search(
    response: Response,
    *,
    key_prefix: str,
    title: str,
    limit: int,
    offset: int,
    schema,
    count_fn,
    search_fn,
    db: Session,
    not_found: str,
):
    cleaned = _require_text(title, "Search title")
    key = f"{key_prefix}:{cleaned.lower()}:{limit}:{offset}"

    cached = cache.get_cached(key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        response.headers["X-Total-Count"] = str(cached["total"])
        return cached["items"]

    total = count_fn(db, cleaned)
    if total == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{not_found} '{cleaned}'",
        )

    rows = search_fn(db, cleaned, limit=limit, offset=offset)
    items = [
        schema.model_validate(row, from_attributes=True).model_dump(mode="json")
        for row in rows
    ]
    cache.set_cached(key, {"items": items, "total": total})
    response.headers["X-Cache"] = "MISS"
    response.headers["X-Total-Count"] = str(total)
    return items


def _genre_response(response: Response, key: str, loader, not_found: str):
    cached = cache.get_cached(key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    result = loader()
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=not_found,
        )

    payload = GenreContentResponse.model_validate(result).model_dump(mode="json")
    cache.set_cached(key, payload)
    response.headers["X-Cache"] = "MISS"
    return payload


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
    response: Response,
    title: str = Query(..., min_length=1, description="Full or partial movie title"),
    limit: int = Query(20, ge=1, le=100, description="Max results per page"),
    offset: int = Query(0, ge=0, description="Results to skip"),
    db: Session = Depends(get_db),
):
    return _paged_search(
        response,
        key_prefix="search:movies",
        title=title,
        limit=limit,
        offset=offset,
        schema=MovieResponse,
        count_fn=search_service.count_movies,
        search_fn=search_service.search_movies,
        db=db,
        not_found="No movies found matching",
    )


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
    response: Response,
    title: str = Query(..., min_length=1, description="Full or partial web series title"),
    limit: int = Query(20, ge=1, le=100, description="Max results per page"),
    offset: int = Query(0, ge=0, description="Results to skip"),
    db: Session = Depends(get_db),
):
    return _paged_search(
        response,
        key_prefix="search:series",
        title=title,
        limit=limit,
        offset=offset,
        schema=WebSeriesResponse,
        count_fn=search_service.count_web_series,
        search_fn=search_service.search_web_series,
        db=db,
        not_found="No web series found matching",
    )


@router.get(
    "/genres/{genre_id}/content",
    response_model=GenreContentResponse,
    tags=["Genres"],
    summary="Get movies and web series of a genre by ID",
    responses={404: {"description": "Genre not found"}},
)
def get_content_by_genre_id(
    genre_id: int,
    response: Response,
    limit: int = Query(20, ge=1, le=100, description="Max items per list"),
    offset: int = Query(0, ge=0, description="Items to skip per list"),
    db: Session = Depends(get_db),
):
    return _genre_response(
        response,
        f"genre:id:{genre_id}:{limit}:{offset}",
        lambda: search_service.get_genre_content_by_id(db, genre_id, limit, offset),
        f"Genre not found with id: {genre_id}",
    )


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
    response: Response,
    name: str = Query(..., min_length=1, description="Genre name, e.g. Sci-Fi"),
    limit: int = Query(20, ge=1, le=100, description="Max items per list"),
    offset: int = Query(0, ge=0, description="Items to skip per list"),
    db: Session = Depends(get_db),
):
    cleaned = _require_text(name, "Genre name")
    return _genre_response(
        response,
        f"genre:name:{cleaned}:{limit}:{offset}",
        lambda: search_service.get_genre_content_by_name(db, cleaned, limit, offset),
        f"Genre not found with name: {cleaned}",
    )
