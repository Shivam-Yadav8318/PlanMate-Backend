
from pydantic import BaseModel, Field
from typing import Literal

GoalCategory = Literal["Long Term", "Short Term", "Immediate"]


class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    category: GoalCategory
    description: str = Field(default="", max_length=1000)
    progress: int = Field(default=0, ge=0, le=100)


class GoalProgressUpdate(BaseModel):
    progress: int = Field(ge=0, le=100)
