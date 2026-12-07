from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core import cache as title_cache
from src.core.security import get_current_user, require_superuser
from src.schemas.genre import GenreCreate, GenreResponse, GenreUpdate
from src.schemas.title import TitleResponse
from src.services import catalog_service, genre_service

router = APIRouter(prefix="/genres", tags=["Genres"])


@router.get(
    "/",
    response_model=list[GenreResponse],
)
def get_genres(db: Session = Depends(get_db)):
    return genre_service.get_genres(db)


@router.get(
    "/{genre_id}",
    response_model=GenreResponse,
    responses={404: {"description": "Genre not found"}},
)
def get_genre(genre_id: int, db: Session = Depends(get_db)):
    genre = genre_service.get_genre(db, genre_id)

    if genre is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Genre not found",
        )

    return genre


@router.get(
    "/{genre_id}/titles",
    response_model=list[TitleResponse],
    responses={404: {"description": "Genre not found"}},
)
def get_genre_titles(
    genre_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if genre_service.get_genre(db, genre_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Genre not found",
        )

    return catalog_service.get_titles(
        db, genre_id=genre_id, skip=skip, limit=limit
    )


@router.post(
    "/",
    response_model=GenreResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"description": "Not authenticated"},
        409: {"description": "Genre name already exists"},
    },
)
def create_genre(
    genre: GenreCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        created = genre_service.create_genre(db, genre)
        title_cache.invalidate_titles_list_cache()
        return created
    except (genre_service.DuplicateGenreError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{genre_id}",
    response_model=GenreResponse,
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Genre not found"},
        409: {"description": "Genre name already exists"},
    },
)
def update_genre(
    genre_id: int,
    genre: GenreUpdate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        updated_genre = genre_service.update_genre(db, genre_id, genre)

        if updated_genre is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Genre not found",
            )

        title_cache.invalidate_titles_list_cache()
        return updated_genre

    except (genre_service.DuplicateGenreError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.delete(
    "/{genre_id}",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Superuser required"},
        404: {"description": "Genre not found"},
    },
)
def delete_genre(
    genre_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_superuser),
):
    if not genre_service.delete_genre(db, genre_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Genre not found",
        )

    title_cache.invalidate_titles_list_cache()
    return {"message": "Genre deleted successfully"}
