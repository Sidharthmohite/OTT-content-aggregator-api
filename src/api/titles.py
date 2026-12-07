from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core import cache as title_cache
from src.core.security import get_current_user, require_superuser
from src.schemas.title import TitleCreate, TitleResponse, TitleUpdate
from src.services import catalog_service


router = APIRouter(
    prefix="/titles",
    tags=["Titles"],
)


@router.get("/", response_model=list[TitleResponse])
def read_titles(
    q: Optional[str] = Query(
        None, min_length=1, max_length=100, description="Search in title"
    ),
    year: Optional[int] = Query(None, ge=1888, le=2100),
    language: Optional[str] = Query(None, max_length=100),
    content_type: Optional[Literal["movie", "web_series"]] = None,
    platform_id: Optional[int] = Query(None, ge=1),
    platform_name: Optional[str] = Query(
        None,
        min_length=1,
        max_length=150,
        description="Exact platform name (case-sensitive)",
    ),
    genre_id: Optional[int] = Query(None, ge=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    cache_params = {
        "q": q, "year": year, "language": language,
        "content_type": content_type, "platform_id": platform_id,
        "platform_name": platform_name, "genre_id": genre_id,
        "skip": skip, "limit": limit,
    }
    cache_key = title_cache.make_titles_list_cache_key(cache_params)
    if cache_key is not None:
        cached_titles = title_cache.get_cached_titles(cache_key)
        if cached_titles is not None:
            return cached_titles

    titles = catalog_service.get_titles(
        db,
        q=q,
        year=year,
        language=language,
        content_type=content_type,
        platform_id=platform_id,
        platform_name=platform_name,
        genre_id=genre_id,
        skip=skip,
        limit=limit,
    )
    if cache_key is not None:
        title_cache.cache_titles(cache_key, titles)
    return titles


@router.get(
    "/{title_id}",
    response_model=TitleResponse,
    responses={404: {"description": "Title not found"}},
)
def read_title(title_id: int, db: Session = Depends(get_db)):
    title = catalog_service.get_title(db, title_id)

    if title is None:
        raise HTTPException(status_code=404, detail="Title not found")

    return title


@router.post(
    "/",
    response_model=TitleResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"description": "Not authenticated"},
        409: {"description": "Duplicate title identity"},
    },
)
def create_title(
    title_data: TitleCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        title = catalog_service.create_title(db, title_data)
        title_cache.invalidate_titles_list_cache()
        return title
    except catalog_service.DuplicateTitleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch(
    "/{title_id}",
    response_model=TitleResponse,
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Title not found"},
        409: {"description": "Duplicate title identity"},
    },
)
def update_title(
    title_id: int,
    title_data: TitleUpdate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        title = catalog_service.update_title(db, title_id, title_data)
    except catalog_service.DuplicateTitleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        errors = [
            {**error, "loc": ("body", *error["loc"])}
            for error in exc.errors()
        ]
        raise RequestValidationError(errors) from exc

    if title is None:
        raise HTTPException(status_code=404, detail="Title not found")

    title_cache.invalidate_titles_list_cache()
    return title


@router.delete(
    "/{title_id}",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Superuser required"},
        404: {"description": "Title not found"},
    },
)
def delete_title(
    title_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_superuser),
):
    deleted = catalog_service.delete_title(db, title_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Title not found")

    title_cache.invalidate_titles_list_cache()
    return {"message": "Title deleted successfully"}


# ---- Title <-> Platform links ----

@router.put(
    "/{title_id}/platforms/{platform_id}",
    response_model=TitleResponse,
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Title or platform not found"},
    },
)
def add_platform_to_title(
    title_id: int,
    platform_id: int,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        title = catalog_service.add_platform(db, title_id, platform_id)
        title_cache.invalidate_titles_list_cache()
        return title
    except catalog_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete(
    "/{title_id}/platforms/{platform_id}",
    response_model=TitleResponse,
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Superuser required"},
        404: {"description": "Title, platform or link not found"},
    },
)
def remove_platform_from_title(
    title_id: int,
    platform_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_superuser),
):
    try:
        title = catalog_service.remove_platform(db, title_id, platform_id)
        title_cache.invalidate_titles_list_cache()
        return title
    except catalog_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---- Title <-> Genre links ----

@router.put(
    "/{title_id}/genres/{genre_id}",
    response_model=TitleResponse,
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Title or genre not found"},
    },
)
def add_genre_to_title(
    title_id: int,
    genre_id: int,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        title = catalog_service.add_genre(db, title_id, genre_id)
        title_cache.invalidate_titles_list_cache()
        return title
    except catalog_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete(
    "/{title_id}/genres/{genre_id}",
    response_model=TitleResponse,
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Superuser required"},
        404: {"description": "Title, genre or link not found"},
    },
)
def remove_genre_from_title(
    title_id: int,
    genre_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_superuser),
):
    try:
        title = catalog_service.remove_genre(db, title_id, genre_id)
        title_cache.invalidate_titles_list_cache()
        return title
    except catalog_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
