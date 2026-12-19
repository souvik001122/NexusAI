from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    media_type: str
    created_at: datetime
    chunk_count: int


class DocumentDetail(DocumentSummary):
    pass


class DocumentUploadResult(BaseModel):
    document_id: str
    filename: str
    chunk_count: int
    status: str
