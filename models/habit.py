
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


class HabitCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="Health", max_length=50)
    description: str = Field(default="", max_length=500)
    goal_days: int = Field(default=7, ge=1, le=365)
    reminder_time: Optional[str] = None
    start_date: date = Field(default_factory=date.today)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Habit title cannot be empty")
        return value

    @field_validator("category")
    @classmethod
    def validate_category(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Category cannot be empty")
        return value


class HabitUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = Field(default=None, max_length=500)
    goal_days: Optional[int] = Field(default=None, ge=1, le=365)
    reminder_time: Optional[str] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Habit title cannot be empty")
        return value

    @field_validator("category")
    @classmethod
    def validate_category(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Category cannot be empty")
        return value


class HabitCheckIn(BaseModel):
    habit_date: date
    completed: bool
