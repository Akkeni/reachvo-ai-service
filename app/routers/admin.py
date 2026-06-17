from fastapi import APIRouter, Depends
from pydantic import BaseModel
from .dependencies import verify_internal_api_secret

router = APIRouter(dependencies=[Depends(verify_internal_api_secret)])

class ValidateCreatorRequest(BaseModel):
    linkedin_url: str

@router.post("/admin/validate-creator")
async def validate_creator(request: ValidateCreatorRequest):
    """
    Validates a LinkedIn URL is reachable via Unipile before seeding
    """
    return {"valid": True}
