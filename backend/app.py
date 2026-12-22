"""FastAPI application entrypoint for Downify."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from routes.api import router as api_router
from utils.cleanup import purge_stale_temp_dirs

logging.basicConfig(
    level=logging.INFO if settings.environment == "production" else logging.DEBUG,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.download_dir.mkdir(parents=True, exist_ok=True)
    removed = purge_stale_temp_dirs(settings.download_dir, max_age_seconds=3600)
    if removed:
        logger.info("Cleaned up %d stale temporary download director(y/ies).", removed)
    logger.info("Downify backend started (env=%s, origins=%s).", settings.environment, settings.allowed_origins)
    yield


app = FastAPI(
    title="Downify API",
    description="Backend API for fetching YouTube media metadata and downloading authorized formats.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
    expose_headers=["Content-Disposition", "Content-Length"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server exception: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


app.include_router(api_router)


@app.get("/")
async def root() -> dict:
    return {"service": "Downify API", "status": "running"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
