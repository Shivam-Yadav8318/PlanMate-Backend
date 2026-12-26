
from pydantic import BaseModel, Field
from typing import List


class DailyActivity(BaseModel):
    id: str
    title: str = Field(min_length=1, max_length=100)
    time: str = ""
    category: str = "Personal"


class Routine(BaseModel):
    wakeUp: str = "6:00 AM"
    sleepTime: str = "11:00 PM"
    officeHours: str = "9:00 AM – 5:00 PM"
    travelTime: str = "30 minutes"

    # New: user-defined daily activities
    extraActivities: List[DailyActivity] = Field(default_factory=list)


class Goals(BaseModel):
    longTerm: List[str] = Field(default_factory=list)
    shortTerm: List[str] = Field(default_factory=list)
    immediate: List[str] = Field(default_factory=list)


class Preferences(BaseModel):
    notifications: bool = True
    emailSummary: bool = True
    theme: str = "emerald"


class SetupData(BaseModel):
    intentions: str = ""
    routine: Routine = Field(default_factory=Routine)
    goals: Goals = Field(default_factory=Goals)
    preferences: Preferences = Field(default_factory=Preferences)
