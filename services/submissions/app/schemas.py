from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Gender(str, Enum):
    male = "male"
    female = "female"
    non_binary = "non_binary"
    other = "other"
    prefer_not_to_say = "prefer_not_to_say"


class SubmissionCreateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    age: int
    place_of_living: str
    gender: str
    country_of_origin: str
    description: str | None
    photo_url: str
    classification_label: str
    classification_confidence: float
    classification_details: str | None
    created_at: datetime


class SubmissionListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    age: int
    place_of_living: str
    gender: str
    country_of_origin: str
    description: str | None
    photo_url: str
    classification_label: str
    classification_confidence: float
    created_at: datetime


class UserSubmissionSummary(BaseModel):
    submissions_used: int
    submissions_max: int
    submissions_remaining: int
    hourly_limit: int
    hourly_remaining: int
    latest_classification: str | None = None
    latest_submitted_at: datetime | None = None


class AdminStatsResponse(BaseModel):
    total_submissions: int
    average_age: float | None
    by_gender: list[dict]
    by_country: list[dict]
    by_classification: list[dict]
    submissions_last_7_days: int


class AdminSubmissionFilter(BaseModel):
    min_age: int | None = None
    max_age: int | None = None
    gender: str | None = None
    place_of_living: str | None = None
    country_of_origin: str | None = None
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=200)
