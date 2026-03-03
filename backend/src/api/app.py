from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import datasets, export, golden, labeling, matching, review, training
from src.config import settings
from src.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="MatchCraft",
    description="Record deduplication and entity resolution API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


app.include_router(datasets.router)
app.include_router(matching.router)
app.include_router(labeling.router)
app.include_router(training.router)
app.include_router(review.router)
app.include_router(golden.router)
app.include_router(export.router)
