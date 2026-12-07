from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core import cache as title_cache
from src.core.security import get_current_user, require_superuser
from src.schemas.platform import PlatformCreate, PlatformResponse, PlatformUpdate
from src.schemas.title import TitleResponse
from src.services import catalog_service, platform_service


router = APIRouter(prefix="/platforms", tags=["OTT Platforms"])


@router.get("/", response_model=list[PlatformResponse])
def read_platforms(db: Session = Depends(get_db)):
    return platform_service.get_platforms(db)


@router.get(
    "/{platform_id}",
    response_model=PlatformResponse,
    responses={404: {"description": "Platform not found"}},
)
def read_platform(platform_id: int, db: Session = Depends(get_db)):
    platform = platform_service.get_platform(db, platform_id)
    if platform is None:
        raise HTTPException(status_code=404, detail="Platform not found")
    return platform


@router.get(
    "/{platform_id}/titles",
    response_model=list[TitleResponse],
    responses={404: {"description": "Platform not found"}},
)
def read_platform_titles(
    platform_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if platform_service.get_platform(db, platform_id) is None:
        raise HTTPException(status_code=404, detail="Platform not found")
    return catalog_service.get_titles(
        db, platform_id=platform_id, skip=skip, limit=limit
    )


@router.post(
    "/",
    response_model=PlatformResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"description": "Not authenticated"},
        409: {"description": "Platform name already exists"},
    },
)
def create_platform(
    platform_data: PlatformCreate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        created = platform_service.create_platform(db, platform_data)
        title_cache.invalidate_titles_list_cache()
        return created
    except (platform_service.DuplicatePlatformError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch(
    "/{platform_id}",
    response_model=PlatformResponse,
    responses={
        401: {"description": "Not authenticated"},
        404: {"description": "Platform not found"},
        409: {"description": "Platform name already exists"},
    },
)
def update_platform(
    platform_id: int,
    platform_data: PlatformUpdate,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        platform = platform_service.update_platform(
            db, platform_id, platform_data
        )
    except (platform_service.DuplicatePlatformError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if platform is None:
        raise HTTPException(status_code=404, detail="Platform not found")
    title_cache.invalidate_titles_list_cache()
    return platform


@router.delete(
    "/{platform_id}",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Superuser required"},
        404: {"description": "Platform not found"},
    },
)
def delete_platform(
    platform_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_superuser),
):
    if not platform_service.delete_platform(db, platform_id):
        raise HTTPException(status_code=404, detail="Platform not found")
    title_cache.invalidate_titles_list_cache()
    return {"message": "Platform deleted successfully"}
