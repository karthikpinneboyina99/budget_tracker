from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.merchant_identity import MerchantSuggestion, MergeRequest, MerchantIdentityResponse
from app.services.merchant_identity_service import get_suggestions, merge_identities

router = APIRouter(prefix="/merchant-identities", tags=["merchant-identities"])


@router.get("/suggestions", response_model=list[MerchantSuggestion])
def list_suggestions(limit: int = 20, db: Session = Depends(get_db)):
    return get_suggestions(db, limit=limit)


@router.post("/merge", response_model=MerchantIdentityResponse)
def merge(body: MergeRequest, db: Session = Depends(get_db)):
    identity = merge_identities(db, body.canonical_name, body.variants)
    return MerchantIdentityResponse.model_validate(identity)
