
import re
import logging
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status
)
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)
from pymongo.errors import PyMongoError
import jwt

from database import users_collection, db
from models.task import TaskCreate, TaskUpdate
from utils.auth import decode_access_token


# -----------------------------------
# CONFIGURATION
# -----------------------------------

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/tasks",
    tags=["Tasks"]
)

tasks_collection = db["tasks"]

security = HTTPBearer(auto_error=False)


# -----------------------------------
# AUTHENTICATION
# -----------------------------------

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Verify JWT token and return authenticated user.
    This function is also used by the Habits API.
    """

    # Check whether token exists
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization token missing",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Decode JWT
    try:
        payload = decode_access_token(
            credentials.credentials
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    except Exception:
        logger.exception("JWT decoding failed")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Validate token payload
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication payload"
        )

    # Extract user ID
    user_id = payload.get("sub")

    if (
        not isinstance(user_id, str)
        or not ObjectId.is_valid(user_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing user ID in token"
        )

    # Find user in MongoDB
    try:
        user = await users_collection.find_one(
            {"_id": ObjectId(user_id)}
        )

    except PyMongoError:
        logger.exception("User database lookup failed")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable"
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    return user


# -----------------------------------
# FORMAT TASK
# -----------------------------------

def format_task(task):
    """
    Convert MongoDB task document into JSON response.
    """

    created_at = task.get("createdAt")

    return {
        "id": str(task["_id"]),
        "title": task.get("title", ""),
        "priority": task.get("priority", "medium"),
        "completed": task.get("completed", False),
        "createdAt": (
            created_at.isoformat()
            if isinstance(created_at, datetime)
            else None
        )
    }


# -----------------------------------
# CREATE TASK
# -----------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new task for the authenticated user.
    """

    title = task.title.strip()

    if not title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Task title cannot be empty"
        )

    task_data = {
        "user_id": str(current_user["_id"]),
        "title": title,
        "priority": task.priority,
        "completed": False,
        "createdAt": datetime.now(timezone.utc)
    }

    try:
        result = await tasks_collection.insert_one(task_data)

        saved_task = await tasks_collection.find_one(
            {"_id": result.inserted_id}
        )

        if not saved_task:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Task saved but could not be retrieved"
            )

        return {
            "message": "Task created successfully",
            "task": format_task(saved_task)
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Task creation failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save task"
        )


# -----------------------------------
# GET ALL TASKS / SEARCH TASKS
# -----------------------------------

@router.get("/")
async def get_tasks(
    q: str = Query(default="", max_length=100),
    current_user: dict = Depends(get_current_user)
):
    """
    Get all tasks belonging to the logged-in user.
    Supports searching by task title.
    """

    query = {
        "user_id": str(current_user["_id"])
    }

    if q.strip():
        query["title"] = {
            "$regex": re.escape(q.strip()),
            "$options": "i"
        }

    try:
        cursor = tasks_collection.find(query).sort(
            "createdAt", -1
        )

        tasks = await cursor.to_list(length=500)

        return {
            "total": len(tasks),
            "tasks": [
                format_task(task)
                for task in tasks
            ]
        }

    except PyMongoError:
        logger.exception("Fetching tasks failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to fetch tasks"
        )


# -----------------------------------
# UPDATE TASK
# -----------------------------------

@router.patch("/{task_id}")
async def update_task(
    task_id: str,
    task: TaskUpdate,
    current_user: dict = Depends(get_current_user)
):
    """
    Update an existing task.
    Users can only update their own tasks.
    """

    if not ObjectId.is_valid(task_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid task ID"
        )

    updates = task.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update data provided"
        )

    # Validate title
    if "title" in updates:

        if not isinstance(updates["title"], str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Task title must be text"
            )

        updates["title"] = updates["title"].strip()

        if not updates["title"]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Task title cannot be empty"
            )

    try:
        result = await tasks_collection.update_one(
            {
                "_id": ObjectId(task_id),
                "user_id": str(current_user["_id"])
            },
            {
                "$set": updates
            }
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Task not found"
            )

        updated_task = await tasks_collection.find_one(
            {
                "_id": ObjectId(task_id),
                "user_id": str(current_user["_id"])
            }
        )

        return {
            "message": "Task updated successfully",
            "task": format_task(updated_task)
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Task update failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update task"
        )


# -----------------------------------
# DELETE TASK
# -----------------------------------

@router.delete("/{task_id}")
async def delete_task(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a task belonging to the authenticated user.
    """

    if not ObjectId.is_valid(task_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid task ID"
        )

    try:
        result = await tasks_collection.delete_one(
            {
                "_id": ObjectId(task_id),
                "user_id": str(current_user["_id"])
            }
        )

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Task not found"
            )

        return {
            "message": "Task deleted successfully"
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Task deletion failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete task"
        )
