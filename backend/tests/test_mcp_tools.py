import pytest

pytest.importorskip("mcp")

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.document import Document, DocumentChunk
from app.mcp import server


def test_document_search_delegates_to_the_live_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = [
        {
            "document_id": "doc-1",
            "filename": "research.md",
            "chunk_index": 0,
            "text": "A useful excerpt.",
            "score": 0.9,
        }
    ]
    calls: list[tuple[str, dict[str, object], float]] = []

    def fake_post(
        url: str,
        *,
        json: dict[str, object],
        timeout: float,
    ) -> httpx.Response:
        calls.append((url, json, timeout))
        return httpx.Response(200, json={"results": expected})

    monkeypatch.setattr(server.httpx, "post", fake_post)

    assert server.search_documents("research question", limit=3) == expected
    assert calls == [
        (
            "http://api:8000/search",
            {"query": "research question", "top_k": 3},
            30,
        )
    ]


def test_document_analytics_uses_read_only_aggregate_queries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with test_sessions() as db:
        document = Document(
            id="doc-1",
            filename="research.md",
            media_type="text/markdown",
            file_hash="a" * 64,
        )
        document.chunks.append(
            DocumentChunk(
                chunk_index=0,
                text="A useful excerpt.",
                embedding=b"vector",
                embedding_model="test-model",
            )
        )
        db.add(document)
        db.commit()
    monkeypatch.setattr(server, "SessionLocal", test_sessions)

    result = server.get_document_analytics(days=30)

    assert result["document_count"] == 1
    assert result["chunk_count"] == 1
    assert result["uploaded_in_period"] == 1
    assert result["largest_documents"] == [
        {"filename": "research.md", "chunk_count": 1}
    ]
    engine.dispose()


def test_mcp_tools_validate_limits_before_accessing_data() -> None:
    with pytest.raises(ValueError, match="query must not be empty"):
        server.search_documents("  ")
    with pytest.raises(ValueError, match="limit must be between 1 and 20"):
        server.search_documents("question", limit=21)
    with pytest.raises(ValueError, match="days must be between 1 and 3650"):
        server.get_document_analytics(days=0)
