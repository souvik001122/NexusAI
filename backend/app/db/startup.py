from sqlalchemy import select

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import DocumentChunk
from app.services.vector_store import get_vector_store


def initialize_database_and_index() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        records = db.execute(
            select(
                DocumentChunk.id,
                DocumentChunk.embedding,
                DocumentChunk.embedding_model,
            )
        ).all()
        get_vector_store().rebuild(
            [
                (chunk_id, embedding, model_name)
                for chunk_id, embedding, model_name in records
            ]
        )
