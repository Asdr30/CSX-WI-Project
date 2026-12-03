from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.ingest import IngestRequest, IngestResponse
from app.services.pipeline import (
    lead_to_ingest_response,
    process_lead,
)


router = APIRouter(tags=["ingestion"])


@router.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_lead(
    payload: IngestRequest,
    db: Session = Depends(get_db),
) -> IngestResponse:
    """Public endpoint for external lead ingestion."""

    try:
        lead = await process_lead(db, payload)
        return lead_to_ingest_response(lead)

    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The lead could not be processed safely.",
        ) from error