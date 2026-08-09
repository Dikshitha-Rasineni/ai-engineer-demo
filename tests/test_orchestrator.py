import pytest

from src.llm.chunker import TextChunker
from src.llm.orchestrator import LLMOrchestrator
from src.llm.providers import MockLLMProvider


def test_build_prompt():
    prompt = LLMOrchestrator.build_prompt(
        text="AI is evolving.",
        task="summarize",
    )

    assert "Task: summarize" in prompt
    assert "AI is evolving." in prompt
    assert "Input:" in prompt


def test_build_prompt_empty_text():
    with pytest.raises(ValueError):
        LLMOrchestrator.build_prompt(
            text="",
            task="summarize",
        )


def test_build_prompt_empty_task():
    with pytest.raises(ValueError):
        LLMOrchestrator.build_prompt(
            text="Some text",
            task="",
        )


def test_orchestrator_requires_provider():
    with pytest.raises(TypeError):
        LLMOrchestrator(
            provider="not a provider"
        )


@pytest.mark.asyncio
async def test_process_text():
    provider = MockLLMProvider(
        response="Summary"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    result = await orchestrator.process_text(
        "AI is evolving."
    )

    assert result == "Summary"


@pytest.mark.asyncio
async def test_process_text_passes_kwargs():
    provider = MockLLMProvider(
        response="Done"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    result = await orchestrator.process_text(
        "AI text",
        temperature=0.2,
    )

    assert result == "Done"


@pytest.mark.asyncio
async def test_process_chunk():
    provider = MockLLMProvider(
        response="Chunk summary"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    chunk = {
        "chunkIndex": 2,
        "text": "AI research content.",
        "record": {
            "recordType": "NEWS"
        },
    }

    result = await orchestrator.process_chunk(
        chunk
    )

    assert result["chunkIndex"] == 2
    assert (
        result["text"]
        == "AI research content."
    )
    assert (
        result["response"]
        == "Chunk summary"
    )
    assert result["record"] == {
        "recordType": "NEWS"
    }


@pytest.mark.asyncio
async def test_process_chunk_missing_text():
    provider = MockLLMProvider()

    orchestrator = LLMOrchestrator(
        provider
    )

    with pytest.raises(ValueError):
        await orchestrator.process_chunk(
            {
                "chunkIndex": 0
            }
        )


@pytest.mark.asyncio
async def test_process_chunks():
    provider = MockLLMProvider(
        response="Summary"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    chunks = [
        {
            "chunkIndex": 0,
            "text": "First",
        },
        {
            "chunkIndex": 1,
            "text": "Second",
        },
    ]

    results = await orchestrator.process_chunks(
        chunks
    )

    assert len(results) == 2
    assert (
        results[0]["chunkIndex"] == 0
    )
    assert (
        results[1]["chunkIndex"] == 1
    )


@pytest.mark.asyncio
async def test_process_record():
    provider = MockLLMProvider(
        response="Summary"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    chunker = TextChunker(
        chunk_size=100,
        overlap=10,
    )

    record = {
        "recordType": "NEWS",
        "content": {
            "title": "AI News",
            "summary": (
                "Artificial intelligence "
                "is evolving."
            ),
        },
    }

    results = (
        await orchestrator.process_record(
            record=record,
            chunker=chunker,
        )
    )

    assert len(results) == 1
    assert (
        results[0]["response"]
        == "Summary"
    )


@pytest.mark.asyncio
async def test_process_records():
    provider = MockLLMProvider(
        response="Summary"
    )

    orchestrator = LLMOrchestrator(
        provider
    )

    chunker = TextChunker(
        chunk_size=100,
        overlap=10,
    )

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

    results = (
        await orchestrator.process_records(
            records=records,
            chunker=chunker,
        )
    )

    assert len(results) == 2
    assert (
        results[0]["text"]
        == "First"
    )
    assert (
        results[1]["text"]
        == "Second"
    )