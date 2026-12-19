from pydantic import BaseModel, ConfigDict


class Citation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    filename: str
    chunk_index: int
    text: str
    score: float
