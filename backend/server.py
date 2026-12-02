import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter
from app.models.common import ApiInfoResponse, HealthResponse
from fastapi.security import HTTPBearer
from starlette.middleware.cors import CORSMiddleware

#from app.db import db
from app.api.auth_router import auth_router
from app.api.google_auth_router import google_auth_router
from app.api.users_router import users_router
from app.api.playgroups_router import playgroups_router
from app.api.library_router import library_router
from app.api.notifications_router import notifications_router
from app.api.gamesessions_router import gamesessions_router
from app.api.boardgames_router import boardgames_router
from app.api.bgg_router import  bgg_router
from app.api.calendar_router import calendar_router
from app.services.deadline_scheduler import start_scheduler, shutdown_scheduler
from app.config import check_required_settings
from app.logging_config import configure_logging, shutdown_logging
from app.request_logging import RequestLoggingMiddleware

# Outside development the server does not start without a real JWT_SECRET
# (F1-14); checked here and not in app.config so migrations do not need it.
check_required_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()
        # last: the scheduler logs while it stops
        shutdown_logging()


# Create the main app
app = FastAPI(title="Board Game Organizer API", lifespan=lifespan)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

#Auth
api_router.include_router(auth_router)
api_router.include_router(google_auth_router)
#Users
api_router.include_router(users_router)
#Playgroups
api_router.include_router(playgroups_router)
#boardgames
api_router.include_router(boardgames_router)
#Library
api_router.include_router(library_router)
#Notifications
api_router.include_router(notifications_router)
#GameSessions
api_router.include_router(gamesessions_router)
#BGG
api_router.include_router(bgg_router)
#Calendar feeds
api_router.include_router(calendar_router)

# Security
security = HTTPBearer(auto_error=False)

# Logging
# Console, plus Seq when SEQ_URL is set; every record is redacted (F7-01,
# F7-04, docs/LOGGING.md)
configure_logging()
logger = logging.getLogger(__name__)

# ==================== ROOT ====================

@api_router.get("/", response_model=ApiInfoResponse)
async def root():
    return {"message": "Board Game Organizer API", "version": "1.0.0"}

@api_router.get("/health", response_model=HealthResponse)
async def health():
    return {"status": "healthy"}

# Include the router in the main app
app.include_router(api_router)

# CORS — never combine allow_credentials=True with a wildcard origin: the
# browser silently drops the response. Origins must come from an explicit
# allowlist in the environment.
_cors_origins = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "").split(",")
    if o.strip()
]

# Request log and unhandled errors (F7-02). Added before CORS, so it runs
# inside it: a 500 still carries the CORS headers (the browser can read it)
# and preflight requests are not logged.
app.add_middleware(RequestLoggingMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    # readable by the frontend, to quote it when reporting an error
    expose_headers=["X-Request-ID"],
)

# @app.on_event("shutdown")
# async def shutdown_db_client():
#     db.client.close()
