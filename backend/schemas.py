"""Validated API request and response models."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.models import Room


class ReservationCreate(BaseModel):
    room: Room
    title: str = Field(min_length=2, max_length=120)
    owner: str = Field(min_length=2, max_length=80)
    starts_at: datetime
    ends_at: datetime

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_utc_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Az időpontnak időzónával kell rendelkeznie")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_interval(self) -> "ReservationCreate":
        if self.ends_at <= self.starts_at:
            raise ValueError("A foglalás vége legyen később, mint a kezdete")
        return self


class ReservationResponse(ReservationCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("starts_at", "ends_at", mode="before")
    @classmethod
    def restore_database_timezone(cls, value: datetime) -> datetime:
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class StatisticsResponse(BaseModel):
    total: int
    total_hours: float
    by_room: dict[str, int]


class ErrorResponse(BaseModel):
    detail: str

