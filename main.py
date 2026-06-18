from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
import os
from dotenv import load_dotenv

# Force reload uvicorn
load_dotenv(override=True)

from app.routers import ingestion, scoring, viral_finder, hook_generator, admin, interactions

app = FastAPI(
    title="Reachvo AI Gateway",
    description="Internal AI microservice. Not publicly exposed.",
    version="1.0.0",
    docs_url=None if os.environ.get("ENVIRONMENT") == "production" else "/docs",
    redoc_url=None,
)

# Register routers
app.include_router(ingestion.router, prefix="/internal")
app.include_router(scoring.router, prefix="/internal")
app.include_router(viral_finder.router, prefix="/internal")
app.include_router(hook_generator.router, prefix="/internal")
app.include_router(admin.router, prefix="/internal")
app.include_router(interactions.router, prefix="/internal")

@app.get("/health")
def health_check():
    return {"status": "ok"}

