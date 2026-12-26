
from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import client, db
from routes.user_routes import router as user_router
from routes.task_routes import router as task_router
from routes.setup_routes import router as setup_router
from routes.goal_routes import router as goal_router
from routes.habit_routes import router as habit_router
from routes import calendar_routes


# MongoDB connection and application lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):

    # Check MongoDB connection (synchronous PyMongo)
    db.command("ping")

    # Create indexes
    db["users"].create_index("email", unique=True)

    db["tasks"].create_index([
        ("user_id", 1),
        ("createdAt", -1)
    ])

    print("MongoDB Connected Successfully!")

    yield

    # Close MongoDB connection
    client.close()


# Initialize FastAPI
app = FastAPI(
    title="PlanMate API",
    description="PlanMate Backend",
    version="1.0.0",
    lifespan=lifespan
)


# Allowed frontend domains
frontend_url = os.getenv(
    "FRONTEND_URL",
    "https://plan-mate-frontend.vercel.app"
)

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://plan-mate-frontend.vercel.app",
    "https://planyourday.com",
    "https://www.planyourday.com",
]

# Include additional frontend URL from Render environment
if frontend_url not in allowed_origins:
    allowed_origins.append(frontend_url)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Home route
@app.get("/")
async def home():
    return {
        "message": "Welcome to PlanMate API",
        "status": "running"
    }


# Register API routers
app.include_router(user_router)
app.include_router(task_router)
app.include_router(setup_router)
app.include_router(goal_router)
app.include_router(habit_router)
app.include_router(calendar_routes.router)
