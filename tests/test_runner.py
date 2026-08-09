import json

import pytest

from src.llm.chunker import TextChunker
from src.llm.orchestrator import LLMOrchestrator
from src.llm.providers import MockLLMProvider
from src.pipeline.runner import PipelineRunner


def create_runner():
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

    return PipelineRunner(
        chunker=chunker,
        orchestrator=orchestrator,
    )


def test_load_json(tmp_path):
    path = tmp_path / "input.json"

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "AI News",
            },
        }
    ]

    path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    runner = create_runner()

    result = runner.load_json(path)

    assert result == records


def test_load_json_missing_file(tmp_path):
    runner = create_runner()

    with pytest.raises(
        FileNotFoundError
    ):
        runner.load_json(
            tmp_path / "missing.json"
        )


def test_load_json_requires_list(
    tmp_path,
):
    path = tmp_path / "input.json"

    path.write_text(
        json.dumps(
            {
                "recordType": "NEWS"
            }
        ),
        encoding="utf-8",
    )

    runner = create_runner()

    with pytest.raises(
        ValueError
    ):
        runner.load_json(path)


def test_resolve_records():
    runner = create_runner()

    records = [
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "OpenAI",
            },
        }
    ]

    result = runner.resolve_records(
        records
    )

    assert len(result) == 1
    assert (
        result[0]["entityKey"]
        == "startup:openai"
    )


def test_chunk_records():
    runner = create_runner()

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "AI News",
            },
        }
    ]

    result = runner.chunk_records(
        records
    )

    assert len(result) == 1
    assert result[0]["text"] == "AI News"


@pytest.mark.asyncio
async def test_process_records():
    runner = create_runner()

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "AI News",
            },
        }
    ]

    result = await runner.process_records(
        records
    )

    assert len(result) == 1
    assert (
        result[0]["response"]
        == "Summary"
    )

    assert (
        result[0]["record"]["entityKey"]
        == "news:"
    )


@pytest.mark.asyncio
async def test_process_records_requires_orchestrator():
    runner = PipelineRunner()

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "AI News",
            },
        }
    ]

    with pytest.raises(
        RuntimeError
    ):
        await runner.process_records(
            records
        )


@pytest.mark.asyncio
async def test_process_file(
    tmp_path,
):
    input_path = (
        tmp_path / "input.json"
    )

    output_path = (
        tmp_path / "output.json"
    )

    records = [
        {
            "recordType": "NEWS",
            "content": {
                "title": "AI News",
            },
        }
    ]

    input_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    runner = create_runner()

    result = await runner.process_file(
        input_path=input_path,
        output_path=output_path,
    )

    assert len(result) == 1
    assert output_path.exists()

    saved = json.loads(
        output_path.read_text(
            encoding="utf-8"
        )
    )

    assert saved == result


def test_save_json(tmp_path):
    output_path = (
        tmp_path
        / "nested"
        / "output.json"
    )

    data = [
        {
            "hello": "world"
        }
    ]

    PipelineRunner.save_json(
        data,
        output_path,
    )

    assert output_path.exists()

    saved = json.loads(
        output_path.read_text(
            encoding="utf-8"
        )
    )

    assert saved == data