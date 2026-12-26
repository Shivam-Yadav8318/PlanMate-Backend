
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException
from database import db
from models.setup import SetupData
from utils.auth import decode_access_token

router = APIRouter(prefix="/api/setup", tags=["User Setup"])

setup_collection = db["user_setups"]


async def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Login required")

    token = authorization.split(" ", 1)[1]
    payload = decode_access_token(token)

    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return payload["sub"]


@router.get("/me")
async def get_setup(authorization: str = Header(None)):
    user_id = await get_current_user(authorization)

    setup = await setup_collection.find_one(
        {"userId": user_id},
        {"_id": 0, "userId": 0}
    )

    if not setup:
        return {
            "exists": False,
            "message": "Setup not completed"
        }

    return {
        "exists": True,
        "data": setup
    }


@router.post("/")
async def save_setup(
    setup: SetupData,
    authorization: str = Header(None)
):
    user_id = await get_current_user(authorization)

    setup_data = setup.model_dump()
    now = datetime.now(timezone.utc)

    await setup_collection.update_one(
        {"userId": user_id},
        {
            "$set": {
                **setup_data,
                "updatedAt": now
            },
            "$setOnInsert": {
                "userId": user_id,
                "createdAt": now
            }
        },
        upsert=True
    )

    return {
        "success": True,
        "message": "Your setup has been saved successfully"
    }
