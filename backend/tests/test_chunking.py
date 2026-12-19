import pytest

from app.services.chunking import split_text


def test_split_text_preserves_content_and_applies_overlap() -> None:
    text = "alpha beta gamma delta epsilon zeta"

    chunks = split_text(text, chunk_size=18, overlap=5)

    assert chunks == [
        "alpha beta gamma",
        "gamma delta",
        "delta epsilon zeta",
    ]


def test_split_text_returns_empty_for_whitespace() -> None:
    assert split_text(" \n\t ", chunk_size=20, overlap=2) == []


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(0, 0), (5, -1), (5, 5)],
)
def test_split_text_rejects_invalid_chunk_configuration(
    chunk_size: int,
    overlap: int,
) -> None:
    with pytest.raises(ValueError):
        split_text("content", chunk_size, overlap)
