
from datetime import datetime
from typing import Optional, Literal

from pydantic import BaseModel, Field, ConfigDict, field_validator


EventCategory = Literal[
    "Work",
    "Personal",
    "Health",
    "Learning",
    "Fitness",
    "Other"
]


class CalendarEventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(default="", max_length=500)
    category: EventCategory = "Personal"
    start: datetime
    end: datetime
    all_day: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Event title cannot be empty")
        return value

    @field_validator("end")
    @classmethod
    def validate_end(cls, value, info):
        start = info.data.get("start")
        if start and value <= start:
            raise ValueError("End time must be after start time")
        return value


class CalendarEventUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    category: Optional[EventCategory] = None
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    all_day: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Event title cannot be empty")
        return value
