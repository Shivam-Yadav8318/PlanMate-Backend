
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.command("ping")

    await db["users"].create_index("email", unique=True)

    await db["tasks"].create_index([
        ("user_id", 1),
        ("createdAt", -1)
    ])

    print("MongoDB Connected Successfully!")

    yield

    await client.close()


app = FastAPI(
    title="PlanMate API",
    description="PlanMate Backend",
    version="1.0.0",
    lifespan=lifespan
)


frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        frontend_url
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
async def home():
    return {
        "message": "Welcome to PlanMate API",
        "status": "running"
    }


app.include_router(user_router)
app.include_router(task_router)
app.include_router(setup_router)
app.include_router(goal_router)
app.include_router(habit_router)
app.include_router(calendar_routes.router)
