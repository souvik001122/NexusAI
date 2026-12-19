from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentChunk
from app.schemas.search import Citation
from app.services.vector_store import get_vector_store


def retrieve_chunks(query: str, db: Session, top_k: int) -> list[Citation]:
    hits = get_vector_store().search(query, top_k)
    chunk_ids = [chunk_id for chunk_id, _ in hits]
    if not chunk_ids:
        return []

    chunks = db.scalars(
        select(DocumentChunk).where(DocumentChunk.id.in_(chunk_ids))
    ).all()
    chunks_by_id = {chunk.id: chunk for chunk in chunks}

    citations: list[Citation] = []
    for chunk_id, score in hits:
        chunk = chunks_by_id.get(chunk_id)
        if chunk is None:
            continue
        document = db.get(Document, chunk.document_id)
        if document is None:
            continue
        citations.append(
            Citation(
                document_id=document.id,
                filename=document.filename,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                score=score,
            )
        )
    return citations
