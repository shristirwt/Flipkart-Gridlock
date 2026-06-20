# app/main.py

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import hotspots
from app.api.dependencies import hotspot_repository
from app.core.config import settings  # <-- Import your settings

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title=settings.PROJECT_NAME,      # <-- Used here
    version=settings.PROJECT_VERSION  # <-- Used here
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_CORS_ORIGINS,  # <-- Used here
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    # <-- Used here to cleanly load the path
    hotspot_repository.load_data(settings.SCORES_DATASET_PATH) 

app.include_router(hotspots.router, prefix=settings.API_PREFIX)