
import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.errors import PyMongoError

from database import db
from models.calendar import CalendarEventCreate, CalendarEventUpdate
from routes.task_routes import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/calendar",
    tags=["Calendar"]
)

events_collection = db["calendar_events"]


def format_event(event):
    return {
        "id": str(event["_id"]),
        "title": event.get("title", ""),
        "description": event.get("description", ""),
        "category": event.get("category", "Personal"),
        "start": event["start"].isoformat(),
        "end": event["end"].isoformat(),
        "all_day": event.get("all_day", False),
        "createdAt": (
            event["createdAt"].isoformat()
            if isinstance(event.get("createdAt"), datetime)
            else None
        )
    }


async def find_event(event_id: str, user_id: str):
    if not ObjectId.is_valid(event_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid event ID"
        )

    event = await events_collection.find_one({
        "_id": ObjectId(event_id),
        "user_id": str(user_id)
    })

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Calendar event not found"
        )

    return event


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def create_event(
    event: CalendarEventCreate,
    current_user: dict = Depends(get_current_user)
):
    if event.end <= event.start:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time"
        )

    event_data = event.model_dump()

    event_data.update({
        "user_id": str(current_user["_id"]),
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    })

    try:
        result = await events_collection.insert_one(event_data)

        saved_event = await events_collection.find_one({
            "_id": result.inserted_id
        })

        return {
            "message": "Event created successfully",
            "event": format_event(saved_event)
        }

    except PyMongoError:
        logger.exception("Calendar event creation failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to create calendar event"
        )


@router.get("/events")
async def get_events(
    start: datetime = Query(...),
    end: datetime = Query(...),
    current_user: dict = Depends(get_current_user)
):
    if end <= start:
        raise HTTPException(
            status_code=400,
            detail="Invalid calendar date range"
        )

    try:
        cursor = events_collection.find({
            "user_id": str(current_user["_id"]),
            "start": {"$lt": end},
            "end": {"$gt": start}
        }).sort("start", 1)

        events = await cursor.to_list(length=1000)

        return {
            "total": len(events),
            "events": [format_event(item) for item in events]
        }

    except PyMongoError:
        logger.exception("Fetching calendar events failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch calendar events"
        )


@router.patch("/events/{event_id}")
async def update_event(
    event_id: str,
    event: CalendarEventUpdate,
    current_user: dict = Depends(get_current_user)
):
    updates = event.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    try:
        existing = await find_event(
            event_id,
            current_user["_id"]
        )

        new_start = updates.get("start", existing["start"])
        new_end = updates.get("end", existing["end"])

        if new_end <= new_start:
            raise HTTPException(
                status_code=400,
                detail="End time must be after start time"
            )

        updates["updatedAt"] = datetime.now(timezone.utc)

        await events_collection.update_one(
            {
                "_id": ObjectId(event_id),
                "user_id": str(current_user["_id"])
            },
            {"$set": updates}
        )

        updated = await find_event(
            event_id,
            current_user["_id"]
        )

        return {
            "message": "Event updated successfully",
            "event": format_event(updated)
        }

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Calendar event update failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to update calendar event"
        )


@router.delete("/events/{event_id}")
async def delete_event(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        await find_event(
            event_id,
            current_user["_id"]
        )

        result = await events_collection.delete_one({
            "_id": ObjectId(event_id),
            "user_id": str(current_user["_id"])
        })

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Calendar event not found"
            )

        return {"message": "Event deleted successfully"}

    except HTTPException:
        raise

    except PyMongoError:
        logger.exception("Calendar event deletion failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to delete calendar event"
        )
