from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.user import User
from src.schemas.profile import ProfileCreate, ProfileResponse, ProfileUpdate
from src.schemas.title import TitleResponse
from src.services import catalog_service, profile_service


router = APIRouter(prefix="/profiles", tags=["Profiles"])


def _raise_profile_error(exc: Exception) -> None:
    if isinstance(exc, profile_service.ProfileNotFoundError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, profile_service.ProfileValidationError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/", response_model=list[ProfileResponse])
def read_profiles(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return profile_service.list_profiles(db, user.id)


@router.post(
    "/",
    response_model=ProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_profile(
    data: ProfileCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return profile_service.create_profile(db, user.id, data)
    except profile_service.ProfileConflictError as exc:
        _raise_profile_error(exc)


@router.get("/{profile_id}", response_model=ProfileResponse)
def read_profile(
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = profile_service.get_profile(db, user.id, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.patch("/{profile_id}", response_model=ProfileResponse)
def update_profile(
    profile_id: int,
    data: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        profile = profile_service.update_profile(db, user.id, profile_id, data)
    except (
        profile_service.ProfileConflictError,
        profile_service.ProfileValidationError,
    ) as exc:
        _raise_profile_error(exc)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.delete("/{profile_id}")
def remove_profile(
    profile_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        deleted = profile_service.delete_profile(db, user.id, profile_id)
    except profile_service.ProfileConflictError as exc:
        _raise_profile_error(exc)
    if not deleted:
        raise HTTPException(status_code=404, detail="Profile not found")
    return {"message": "Profile deleted successfully"}


@router.get("/{profile_id}/titles", response_model=list[TitleResponse])
def read_profile_titles(
    profile_id: int,
    q: Optional[str] = Query(None, min_length=1, max_length=100),
    year: Optional[int] = Query(None, ge=1888, le=2100),
    language: Optional[str] = Query(None, max_length=100),
    content_type: Optional[Literal["movie", "web_series"]] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = profile_service.get_profile(db, user.id, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    return catalog_service.get_titles(
        db,
        q=q,
        year=year,
        language=language,
        content_type=content_type,
        skip=skip,
        limit=limit,
        max_age=profile.max_age,
    )
