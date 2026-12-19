from collections.abc import Mapping, Sequence

import pytest

pytest.importorskip("langgraph")

from app.schemas.search import Citation
from app.services.research_graph import ResearchGraph


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = iter(responses)

    def complete(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        json_mode: bool = False,
    ) -> str:
        return next(self.responses)


def test_research_graph_runs_agents_and_returns_verified_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    citation = Citation(
        document_id="12345678-1234-5678-1234-567812345678",
        filename="wetlands.md",
        chunk_index=0,
        text="Blue herons forage in wetlands.",
        score=0.9,
    )
    monkeypatch.setattr(
        "app.services.research_graph.retrieve_chunks",
        lambda query, db, top_k: [citation],
    )
    llm = FakeLLM(
        [
            '{"search_query":"blue heron wetlands"}',
            "Blue herons forage in wetlands [12345678-1234-5678-1234-567812345678:0].",
            '{"supported":true}',
        ]
    )

    result = ResearchGraph(db=None, llm=llm).invoke("Where do blue herons forage?")

    assert "Blue herons forage in wetlands" in result.answer
    assert result.citations == [citation]


def test_research_graph_falls_back_to_excerpts_when_answer_is_not_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    citation = Citation(
        document_id="12345678-1234-5678-1234-567812345678",
        filename="wetlands.md",
        chunk_index=2,
        text="The marsh is home to blue herons.",
        score=0.8,
    )
    monkeypatch.setattr(
        "app.services.research_graph.retrieve_chunks",
        lambda query, db, top_k: [citation],
    )
    llm = FakeLLM(
        [
            '{"search_query":"blue heron marsh"}',
            "Blue herons live in deserts [12345678-1234-5678-1234-567812345678:2].",
            '{"supported":false}',
        ]
    )

    result = ResearchGraph(db=None, llm=llm).invoke("Where do blue herons live?")

    assert "couldn't verify" in result.answer
    assert citation.text in result.answer


def test_research_graph_does_not_accept_unknown_citation_markers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    citation = Citation(
        document_id="12345678-1234-5678-1234-567812345678",
        filename="wetlands.md",
        chunk_index=0,
        text="Blue herons forage in wetlands.",
        score=0.9,
    )
    monkeypatch.setattr(
        "app.services.research_graph.retrieve_chunks",
        lambda query, db, top_k: [citation],
    )
    llm = FakeLLM(
        [
            '{"search_query":"blue heron wetlands"}',
            "Blue herons forage in wetlands [aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa:9].",
        ]
    )

    result = ResearchGraph(db=None, llm=llm).invoke("Where do blue herons forage?")

    assert "couldn't verify" in result.answer
    assert citation.text in result.answer
