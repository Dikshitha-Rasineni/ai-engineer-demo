import pytest

from src.llm.chunker import TextChunker


def test_chunk_text_empty():
    chunker = TextChunker()

    assert chunker.chunk_text("") == []


def test_chunk_text_whitespace():
    chunker = TextChunker()

    assert chunker.chunk_text("   ") == []


def test_chunk_text_short_text():
    chunker = TextChunker(
        chunk_size=100,
        overlap=10,
    )

    text = "Hello world"

    assert chunker.chunk_text(text) == [
        "Hello world"
    ]


def test_chunk_text_splits_long_text():
    chunker = TextChunker(
        chunk_size=10,
        overlap=2,
    )

    text = "abcdefghijklmnopqrstuvwxyz"

    chunks = chunker.chunk_text(
        text
    )

    assert len(chunks) > 1
    assert "".join(
        chunk[:]
        for chunk in chunks
    )


def test_chunk_text_has_overlap():
    chunker = TextChunker(
        chunk_size=10,
        overlap=2,
    )

    text = "abcdefghijklmnopqrstuvwxyz"

    chunks = chunker.chunk_text(
        text
    )

    assert chunks[0][-2:] == chunks[1][:2]


def test_invalid_chunk_size():
    with pytest.raises(
        ValueError
    ):
        TextChunker(
            chunk_size=0
        )


def test_invalid_overlap():
    with pytest.raises(
        ValueError
    ):
        TextChunker(
            chunk_size=10,
            overlap=-1,
        )


def test_overlap_must_be_smaller():
    with pytest.raises(
        ValueError
    ):
        TextChunker(
            chunk_size=10,
            overlap=10,
        )


def test_chunk_record():
    chunker = TextChunker(
        chunk_size=100,
        overlap=5,
    )

    record = {
        "recordType": "NEWS",
        "content": {
            "title": "AI News",
            "summary": (
                "Artificial intelligence "
                "continues to evolve."
            ),
        },
    }

    chunks = chunker.chunk_record(
        record
    )

    assert len(chunks) == 1
    assert chunks[0]["chunkIndex"] == 0
    assert "AI News" in chunks[0]["text"]
    assert (
        chunks[0]["record"]
        == record
    )


def test_chunk_record_custom_fields():
    chunker = TextChunker()

    record = {
        "recordType": "CUSTOM",
        "content": {
            "title": "Title",
            "description": "Description",
            "other": "Other",
        },
    }

    chunks = chunker.chunk_record(
        record,
        text_fields=["other"],
    )

    assert len(chunks) == 1
    assert chunks[0]["text"] == "Other"


def test_chunk_record_missing_content():
    chunker = TextChunker()

    record = {
        "recordType": "NEWS"
    }

    assert (
        chunker.chunk_record(record)
        == []
    )


def test_chunk_records():
    chunker = TextChunker()

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "First",
            },
        },
        {
            "recordType": "NEWS",
            "content": {
                "title": "Second",
            },
        },
    ]

    chunks = chunker.chunk_records(
        records
    )

    assert len(chunks) == 2
    assert chunks[0]["text"] == "First"
    assert chunks[1]["text"] == "Second"