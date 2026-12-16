from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import ValidationError

from src.models.profile import Profile
from src.schemas.profile import ProfileCreate, ProfileUpdate


MAX_PROFILES_PER_USER = 5


class ProfileNotFoundError(Exception):
    pass


class ProfileConflictError(Exception):
    pass


class ProfileValidationError(Exception):
    pass


def list_profiles(db: Session, user_id: int) -> list[Profile]:
    return (
        db.query(Profile)
        .filter(Profile.user_id == user_id)
        .order_by(Profile.is_default.desc(), Profile.id)
        .all()
    )


def get_profile(db: Session, user_id: int, profile_id: int) -> Profile | None:
    return (
        db.query(Profile)
        .filter(Profile.user_id == user_id, Profile.id == profile_id)
        .first()
    )


def create_profile(db: Session, user_id: int, data: ProfileCreate) -> Profile:
    count = db.query(Profile).filter(Profile.user_id == user_id).count()
    if count >= MAX_PROFILES_PER_USER:
        raise ProfileConflictError("An account can have at most 5 profiles")

    duplicate = (
        db.query(Profile)
        .filter(
            Profile.user_id == user_id,
            func.lower(Profile.name) == data.name.lower(),
        )
        .first()
    )
    if duplicate:
        raise ProfileConflictError("A profile with this name already exists")

    profile = Profile(
        user_id=user_id,
        name=data.name,
        is_kids_profile=data.is_kids_profile,
        max_age=data.max_age,
        is_default=False,
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProfileConflictError("A profile with this name already exists") from exc
    db.refresh(profile)
    return profile


def update_profile(
    db: Session,
    user_id: int,
    profile_id: int,
    data: ProfileUpdate,
) -> Profile | None:
    profile = get_profile(db, user_id, profile_id)
    if profile is None:
        return None

    changes = data.model_dump(exclude_unset=True)
    try:
        combined = ProfileCreate.model_validate(
            {
                "name": changes.get("name", profile.name),
                "is_kids_profile": changes.get(
                    "is_kids_profile", profile.is_kids_profile
                ),
                "max_age": changes.get("max_age", profile.max_age),
            }
        )
    except ValidationError as exc:
        raise ProfileValidationError(str(exc)) from exc

    duplicate = (
        db.query(Profile)
        .filter(
            Profile.user_id == user_id,
            Profile.id != profile_id,
            func.lower(Profile.name) == combined.name.lower(),
        )
        .first()
    )
    if duplicate:
        raise ProfileConflictError("A profile with this name already exists")

    profile.name = combined.name
    profile.is_kids_profile = combined.is_kids_profile
    profile.max_age = combined.max_age
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProfileConflictError("Profile update conflicts with account rules") from exc
    db.refresh(profile)
    return profile


def delete_profile(db: Session, user_id: int, profile_id: int) -> bool:
    profile = get_profile(db, user_id, profile_id)
    if profile is None:
        return False
    if profile.is_default:
        raise ProfileConflictError("The default profile cannot be deleted")
    db.delete(profile)
    db.commit()
    return True
