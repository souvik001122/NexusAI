import hashlib
import io
from pathlib import PurePath
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.document import Document, DocumentChunk
from app.schemas.documents import (
    DocumentDetail,
    DocumentSummary,
    DocumentUploadResult,
)
from app.services.chunking import split_text
from app.services.vector_store import get_vector_store

router = APIRouter(prefix="/documents", tags=["documents"])
SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def _extract_text(filename: str, content: bytes) -> str:
    extension = PurePath(filename).suffix.lower()
    if extension in {".txt", ".md"}:
        try:
            return content.decode("utf-8-sig").strip()
        except UnicodeDecodeError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Text documents must be UTF-8 encoded.",
            ) from error

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Password-protected PDFs are not supported.",
            )
        return "\n\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except PdfReadError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded PDF could not be read.",
        ) from error


@router.post("", response_model=DocumentUploadResult, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DocumentUploadResult:
    supplied_name = (file.filename or "").replace("\\", "/")
    filename = PurePath(supplied_name).name
    extension = PurePath(filename).suffix.lower()
    if not filename or extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported document types are .txt, .md, and .pdf.",
        )

    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Document exceeds the {settings.max_upload_bytes}-byte upload limit.",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded document is empty.",
        )

    file_hash = hashlib.sha256(content).hexdigest()
    if db.scalar(select(Document.id).where(Document.file_hash == file_hash)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This document has already been uploaded.",
        )

    text = _extract_text(filename, content)
    chunks = split_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No searchable text was found in the document.",
        )

    vector_store = get_vector_store()
    vectors = vector_store.embed_texts(chunks)
    document = Document(
        id=str(uuid4()),
        filename=filename,
        media_type=file.content_type or "application/octet-stream",
        file_hash=file_hash,
    )
    try:
        db.add(document)
        db.flush()
        records = [
            DocumentChunk(
                document_id=document.id,
                chunk_index=index,
                text=chunk,
                embedding=vector.tobytes(),
                embedding_model=settings.embedding_model,
            )
            for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
        ]
        db.add_all(records)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This document has already been uploaded.",
        ) from error

    vector_store.add_vectors([record.id for record in records], vectors)
    return DocumentUploadResult(
        document_id=document.id,
        filename=document.filename,
        chunk_count=len(records),
        status="ready",
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentSummary]:
    rows = db.execute(
        select(
            Document.id,
            Document.filename,
            Document.media_type,
            Document.created_at,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    ).all()
    return [
        DocumentSummary(
            id=row.id,
            filename=row.filename,
            media_type=row.media_type,
            created_at=row.created_at,
            chunk_count=row.chunk_count,
        )
        for row in rows
    ]


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentDetail:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    chunk_count = db.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.document_id == document_id
        )
    )
    return DocumentDetail(
        id=document.id,
        filename=document.filename,
        media_type=document.media_type,
        created_at=document.created_at,
        chunk_count=chunk_count or 0,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> None:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    chunk_ids = list(
        db.scalars(
            select(DocumentChunk.id).where(
                DocumentChunk.document_id == document_id
            )
        )
    )
    db.delete(document)
    db.commit()
    get_vector_store().remove_vectors(chunk_ids)
