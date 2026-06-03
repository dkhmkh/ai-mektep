from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
from app.database import engine, Base
from app.routers import auth, journal, schedule, attendance, ai_router, users, notifications, analytics, pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AI Mektep",
    description="Национальная AI-платформа образования Казахстана",
    version="1.0.0",
    lifespan=lifespan
)

app.mount("/static", StaticFiles(directory="static"), name="static")

# Register routers
app.include_router(pages.router)
app.include_router(auth.router)
app.include_router(journal.router)
app.include_router(schedule.router)
app.include_router(attendance.router)
app.include_router(ai_router.router)
app.include_router(users.router)
app.include_router(notifications.router)
app.include_router(analytics.router)
