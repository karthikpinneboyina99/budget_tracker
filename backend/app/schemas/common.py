from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    db: str
    stalled_documents: int
