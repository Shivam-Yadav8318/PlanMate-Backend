
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId
from datetime import datetime, timezone
import jwt
import os

from dotenv import load_dotenv
from database import db
from models.goal import GoalCreate, GoalProgressUpdate

load_dotenv()

router = APIRouter(prefix="/api/goals", tags=["Goals"])

goals_collection = db["goals"]

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")


# Authenticate the user using JWT
async def get_current_user(token: str = Depends(
    __import__("fastapi").security.OAuth2PasswordBearer(
        tokenUrl="/api/users/login/user"
    )
)):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id or not ObjectId.is_valid(user_id):
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token"
            )

        return user_id

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )


def format_goal(goal):
    return {
        "id": str(goal["_id"]),
        "title": goal["title"],
        "category": goal["category"],
        "duration": goal["duration"],
        "description": goal.get("description", ""),
        "progress": goal.get("progress", 0),
        "createdAt": goal["createdAt"].isoformat()
    }


def get_duration(category):
    if category == "Immediate":
        return "This Week"

    if category == "Short Term":
        return "1-6 months"

    return "6+ months"


# GET ALL GOALS FOR LOGGED-IN USER
@router.get("/")
async def get_goals(user_id: str = Depends(get_current_user)):

    cursor = goals_collection.find({
        "userId": user_id
    }).sort("createdAt", -1)

    goals = []

    async for goal in cursor:
        goals.append(format_goal(goal))

    return {
        "success": True,
        "count": len(goals),
        "goals": goals
    }


# CREATE NEW GOAL
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_goal(
    goal: GoalCreate,
    user_id: str = Depends(get_current_user)
):
    goal_data = goal.model_dump()

    new_goal = {
        **goal_data,
        "userId": user_id,
        "duration": get_duration(goal.category),
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    }

    result = await goals_collection.insert_one(new_goal)

    saved_goal = await goals_collection.find_one({
        "_id": result.inserted_id
    })

    return {
        "success": True,
        "message": "Goal created successfully",
        "goal": format_goal(saved_goal)
    }


# UPDATE GOAL PROGRESS
@router.patch("/{goal_id}/progress")
async def update_goal_progress(
    goal_id: str,
    data: GoalProgressUpdate,
    user_id: str = Depends(get_current_user)
):
    if not ObjectId.is_valid(goal_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid goal ID"
        )

    result = await goals_collection.update_one(
        {
            "_id": ObjectId(goal_id),
            "userId": user_id
        },
        {
            "$set": {
                "progress": data.progress,
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Goal not found"
        )

    updated_goal = await goals_collection.find_one({
        "_id": ObjectId(goal_id),
        "userId": user_id
    })

    return {
        "success": True,
        "message": "Goal progress updated",
        "goal": format_goal(updated_goal)
    }


# DELETE GOAL
@router.delete("/{goal_id}")
async def delete_goal(
    goal_id: str,
    user_id: str = Depends(get_current_user)
):
    if not ObjectId.is_valid(goal_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid goal ID"
        )

    result = await goals_collection.delete_one({
        "_id": ObjectId(goal_id),
        "userId": user_id
    })

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Goal not found"
        )

    return {
        "success": True,
        "message": "Goal deleted successfully"
    }
