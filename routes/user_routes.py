from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError

from database import users_collection
from models.user import UserRegister, UserLogin
from fastapi import APIRouter, HTTPException
from models.user import UserRegister
from utils.auth import hash_password

from utils.auth import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


# -------------------------
# REGISTER USER
# -------------------------

@router.post("/register")
async def register_user(user: UserRegister):

    email = user.email.lower()

    # Check if user already exists
    existing_user = await users_collection.find_one({
        "email": email
    })

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    # Hash password
    hashed_password = hash_password(user.password)

    # Save user in MongoDB
    user_data = {
        "name": user.name.strip(),
        "email": email,
        "password": hashed_password
    }

    try:
        result = await users_collection.insert_one(user_data)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    return {
        "message": "Registration successful",
        "user_id": str(result.inserted_id)
    }


# -------------------------
# LOGIN USER
# -------------------------

@router.post("/login/user")
async def login_user(user: UserLogin):

    email = user.email.lower()

    # Find user in MongoDB
    existing_user = await users_collection.find_one({
        "email": email
    })

    if not existing_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Verify password
    is_password_correct = verify_password(
        user.password,
        existing_user["password"]
    )

    if not is_password_correct:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Generate JWT token
    token = create_access_token(
        str(existing_user["_id"])
    )

    # Return user details
    return {
    "message": "Login successful",
    "token": token,
    "user": {
        "id": str(existing_user["_id"]),
        "firstName": existing_user["firstName"],
        "lastName": existing_user["lastName"],
        "mobileNo": existing_user["mobileNo"],
        "email": existing_user["email"],
        "profilePhoto": existing_user.get("profilePhoto", "")
    }
}



@router.post("/create/user")
async def create_user(user: UserRegister):

    email = user.email.lower()

    # Check existing user
    existing_user = await users_collection.find_one({
        "email": email
    })

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    # Prepare user data
    user_data = {
        "firstName": user.firstName.strip(),
        "lastName": user.lastName.strip(),
        "mobileNo": user.mobileNo.strip(),
        "email": email,
        "password": hash_password(user.password),
        "profilePhoto": user.profilePhoto
    }

    try:
        result = await users_collection.insert_one(user_data)

    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id)
    }