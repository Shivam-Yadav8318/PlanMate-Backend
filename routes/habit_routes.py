
import logging

from datetime import date, datetime, timezone, timedelta

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import PyMongoError

from database import db
from models.habit import HabitCreate, HabitUpdate, HabitCheckIn
from routes.task_routes import get_current_user



logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/habits",
    tags=["Habits"]
)

habits_collection = db["habits"]


# -----------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------

def calculate_streak(completed_dates, today):
    dates = {
        date.fromisoformat(d)
        for d in completed_dates
    }

    current_streak = 0

    check_date = (
        today if today in dates
        else today - timedelta(days=1)
    )

    while check_date in dates:
        current_streak += 1
        check_date -= timedelta(days=1)

    best_streak = 0
    running_streak = 0
    previous_date = None

    for completed_date in sorted(dates):
        if (
            previous_date is not None
            and completed_date == previous_date + timedelta(days=1)
        ):
            running_streak += 1
        else:
            running_streak = 1

        best_streak = max(best_streak, running_streak)
        previous_date = completed_date

    return current_streak, best_streak


def calculate_habit_data(habit, today):
    completed_dates = habit.get("completed_dates", [])

    completed_set = set(completed_dates)

    start_date = date.fromisoformat(
        habit.get("start_date", today.isoformat())
    )

    # Current streak and best streak
    current_streak, best_streak = calculate_streak(
        completed_dates,
        today
    )

    # Weekly progress: Monday to Sunday
    monday = today - timedelta(days=today.weekday())

    weekly_progress = []

    for index in range(7):
        current_date = monday + timedelta(days=index)
        date_string = current_date.isoformat()

        weekly_progress.append({
            "date": date_string,
            "day": current_date.strftime("%a"),
            "completed": date_string in completed_set,
            "isToday": current_date == today
        })

    # Missed days: all incomplete dates before today.
    # Limit the returned alert history to the latest 30 days.
    missed_dates = []

    check_date = max(
        start_date,
        today - timedelta(days=30)
    )

    yesterday = today - timedelta(days=1)

    while check_date <= yesterday:
        date_string = check_date.isoformat()

        if date_string not in completed_set:
            missed_dates.append(date_string)

        check_date += timedelta(days=1)

    completed_today = today.isoformat() in completed_set

    return {
        "id": str(habit["_id"]),
        "title": habit.get("title", ""),
        "category": habit.get("category", "Health"),
        "description": habit.get("description", ""),
        "goalDays": habit.get("goal_days", 7),
        "reminderTime": habit.get("reminder_time"),
        "startDate": habit.get("start_date"),
        "completedToday": completed_today,
        "completedDates": sorted(completed_dates),
        "streak": current_streak,
        "bestStreak": best_streak,
        "weeklyProgress": weekly_progress,
        "missedDays": missed_dates,
        "createdAt": habit.get("createdAt").isoformat()
        if isinstance(habit.get("createdAt"), datetime)
        else None
    }


async def find_user_habit(habit_id, user_id):
    if not ObjectId.is_valid(habit_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid habit ID"
        )

    habit = await habits_collection.find_one({
        "_id": ObjectId(habit_id),
        "user_id": str(user_id)
    })

    if not habit:
        raise HTTPException(
            status_code=404,
            detail="Habit not found"
        )

    return habit


# -----------------------------------------
# CREATE HABIT
# -----------------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_habit(
    habit: HabitCreate,
    current_user: dict = Depends(get_current_user)
):
    habit_data = {
        "user_id": str(current_user["_id"]),
        "title": habit.title,
        "category": habit.category,
        "description": habit.description,
        "goal_days": habit.goal_days,
        "reminder_time": habit.reminder_time,
        "start_date": habit.start_date.isoformat(),
        "completed_dates": [],
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    }

    try:
        result = await habits_collection.insert_one(habit_data)

        saved_habit = await habits_collection.find_one({
            "_id": result.inserted_id
        })

        return {
            "message": "Habit created successfully",
            "habit": calculate_habit_data(
                saved_habit,
                date.today()
            )
        }

    except PyMongoError:
        logger.exception("Habit creation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to create habit"
        )


# -----------------------------------------
# GET ALL HABITS
# -----------------------------------------

@router.get("/")
async def get_habits(
    today: date = Query(default=None),
    current_user: dict = Depends(get_current_user)
):
    current_date = today or date.today()

    try:
        cursor = habits_collection.find({
            "user_id": str(current_user["_id"])
        }).sort("createdAt", -1)

        habits = await cursor.to_list(length=500)

        formatted_habits = [
            calculate_habit_data(habit, current_date)
            for habit in habits
        ]

        completed_count = sum(
            1 for habit in formatted_habits
            if habit["completedToday"]
        )

        missed_habits = [
            {
                "id": habit["id"],
                "title": habit["title"],
                "missedDays": habit["missedDays"]
            }
            for habit in formatted_habits
            if habit["missedDays"]
        ]

        return {
            "total": len(formatted_habits),
            "completedToday": completed_count,
            "pendingToday": len(formatted_habits) - completed_count,
            "habits": formatted_habits,
            "missedHabits": missed_habits
        }

    except PyMongoError:
        logger.exception("Fetching habits failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch habits"
        )


# -----------------------------------------
# GET SINGLE HABIT
# -----------------------------------------

@router.get("/{habit_id}")
async def get_habit(
    habit_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        habit = await find_user_habit(
            habit_id,
            current_user["_id"]
        )

        return {
            "habit": calculate_habit_data(
                habit,
                date.today()
            )
        }

    except PyMongoError:
        logger.exception("Fetching habit failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch habit"
        )


# -----------------------------------------
# UPDATE HABIT
# -----------------------------------------

@router.patch("/{habit_id}")
async def update_habit(
    habit_id: str,
    habit: HabitUpdate,
    current_user: dict = Depends(get_current_user)
):
    updates = habit.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    try:
        await find_user_habit(
            habit_id,
            current_user["_id"]
        )

        updates["updatedAt"] = datetime.now(timezone.utc)

        result = await habits_collection.update_one(
            {
                "_id": ObjectId(habit_id),
                "user_id": str(current_user["_id"])
            },
            {
                "$set": updates
            }
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Habit not found"
            )

        updated_habit = await habits_collection.find_one({
            "_id": ObjectId(habit_id),
            "user_id": str(current_user["_id"])
        })

        return {
            "message": "Habit updated successfully",
            "habit": calculate_habit_data(
                updated_habit,
                date.today()
            )
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Habit update failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to update habit"
        )


# -----------------------------------------
# DAILY CHECK-IN
# -----------------------------------------

@router.post("/{habit_id}/checkins")
async def update_habit_checkin(
    habit_id: str,
    checkin: HabitCheckIn,
    current_user: dict = Depends(get_current_user)
):
    try:
        habit = await find_user_habit(
            habit_id,
            current_user["_id"]
        )

        checkin_date = checkin.habit_date.isoformat()

        if checkin_date < habit.get("start_date", checkin_date):
            raise HTTPException(
                status_code=400,
                detail="Check-in date is before the habit start date"
            )

        if checkin.completed:
            update_operation = {
                "$addToSet": {
                    "completed_dates": checkin_date
                },
                "$set": {
                    "updatedAt": datetime.now(timezone.utc)
                }
            }
        else:
            update_operation = {
                "$pull": {
                    "completed_dates": checkin_date
                },
                "$set": {
                    "updatedAt": datetime.now(timezone.utc)
                }
            }

        await habits_collection.update_one(
            {
                "_id": ObjectId(habit_id),
                "user_id": str(current_user["_id"])
            },
            update_operation
        )

        updated_habit = await habits_collection.find_one({
            "_id": ObjectId(habit_id),
            "user_id": str(current_user["_id"])
        })

        return {
            "message": (
                "Habit completed successfully"
                if checkin.completed
                else "Habit marked incomplete"
            ),
            "habit": calculate_habit_data(
                updated_habit,
                checkin.habit_date
            )
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Habit check-in failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to update habit progress"
        )


# -----------------------------------------
# DELETE HABIT
# -----------------------------------------

@router.delete("/{habit_id}")
async def delete_habit(
    habit_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        await find_user_habit(
            habit_id,
            current_user["_id"]
        )

        result = await habits_collection.delete_one({
            "_id": ObjectId(habit_id),
            "user_id": str(current_user["_id"])
        })

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Habit not found"
            )

        return {
            "message": "Habit deleted successfully"
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Habit deletion failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to delete habit"
        )
