from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
import os
from dotenv import load_dotenv

# Force reload uvicorn
load_dotenv(override=True)

from app.integrations.unipile.client import current_unipile_account_id
from app.routers import ingestion, scoring, viral_finder, hook_generator, admin, interactions, warmup, sentiment

app = FastAPI(
    title="Reachvo AI Gateway",
    description="Internal AI microservice. Not publicly exposed.",
    version="1.0.0",
    docs_url=None if os.environ.get("ENVIRONMENT") == "production" else "/docs",
    redoc_url=None,
)

@app.middleware("http")
async def set_unipile_account_id_context(request: Request, call_next):
    # Extract case-insensitive header
    account_id = request.headers.get("x-unipile-account-id")
    token = current_unipile_account_id.set(account_id)
    try:
        response = await call_next(request)
        return response
    finally:
        current_unipile_account_id.reset(token)


# Register routers
app.include_router(ingestion.router, prefix="/internal")
app.include_router(scoring.router, prefix="/internal")
app.include_router(viral_finder.router, prefix="/internal")
app.include_router(hook_generator.router, prefix="/internal")
app.include_router(admin.router, prefix="/internal")
app.include_router(interactions.router, prefix="/internal")
app.include_router(warmup.router, prefix="/internal")
app.include_router(sentiment.router, prefix="/internal")

@app.get("/health")
def health_check():
    return {"status": "ok"}


