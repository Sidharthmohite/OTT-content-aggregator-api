from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


AgeLimit = Literal[0, 7, 13, 16, 18]


class ProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    is_kids_profile: bool = False
    max_age: AgeLimit = 18

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Profile name must not be blank")
        return value

    @model_validator(mode="after")
    def validate_kids_limit(self):
        if self.is_kids_profile and self.max_age > 13:
            raise ValueError("Kids profiles cannot allow content above age 13")
        return self


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    is_kids_profile: Optional[bool] = None
    max_age: Optional[AgeLimit] = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Profile name must not be blank")
        return value


class ProfileResponse(BaseModel):
    id: int
    name: str
    is_kids_profile: bool
    max_age: AgeLimit
    is_default: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
