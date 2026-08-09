import json
from pathlib import Path
from typing import Any

from src.entity.resolver import EntityResolver
from src.llm.chunker import TextChunker
from src.llm.orchestrator import LLMOrchestrator


class PipelineRunner:
    """
    Coordinates the complete processing pipeline:

        JSON records
            ↓
        Entity resolution
            ↓
        Text chunking
            ↓
        LLM processing
            ↓
        Output JSON

    Also supports resumable processing so previously
    completed records can be preserved.
    """

    def __init__(
        self,
        resolver: EntityResolver | None = None,
        chunker: TextChunker | None = None,
        orchestrator: LLMOrchestrator | None = None,
    ):
        self.resolver = (
            resolver
            or EntityResolver()
        )

        self.chunker = (
            chunker
            or TextChunker(
                chunk_size=1000,
                overlap=100,
            )
        )

        self.orchestrator = orchestrator

    def load_json(
        self,
        path: str | Path,
    ) -> list[dict[str, Any]]:
        """
        Load a JSON file containing a list of records.
        """

        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(
                f"Input file not found: {path}"
            )

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)

        if not isinstance(
            data,
            list,
        ):
            raise ValueError(
                "Input JSON must contain a list"
            )

        return data

    def resolve_records(
        self,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Add entity-resolution metadata.
        """

        return self.resolver.resolve(
            records
        )

    def chunk_records(
        self,
        records: list[dict[str, Any]],
        text_fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Convert resolved records into chunks.
        """

        return self.chunker.chunk_records(
            records,
            text_fields=text_fields,
        )

    async def process_records(
        self,
        records: list[dict[str, Any]],
        task: str = "summarize",
        text_fields: list[str] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Run records through resolution, chunking,
        and LLM processing.
        """

        if self.orchestrator is None:
            raise RuntimeError(
                "LLM orchestrator is not configured"
            )

        resolved = self.resolve_records(
            records
        )

        return await self.orchestrator.process_records(
            records=resolved,
            chunker=self.chunker,
            task=task,
            text_fields=text_fields,
            **kwargs,
        )

    async def process_file(
        self,
        input_path: str | Path,
        output_path: str | Path,
        task: str = "summarize",
        text_fields: list[str] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Load, process, and save records.
        """

        records = self.load_json(
            input_path
        )

        results = await self.process_records(
            records=records,
            task=task,
            text_fields=text_fields,
            **kwargs,
        )

        self.save_json(
            results,
            output_path,
        )

        return results

    @staticmethod
    def record_key(
        record: dict[str, Any],
    ) -> str:
        """
        Create a stable key for a source record.

        The entityKey is preferred because it is generated
        during entity resolution.

        A deterministic JSON representation is used as
        a fallback.
        """

        entity_key = record.get(
            "entityKey"
        )

        if entity_key:
            return str(
                entity_key
            )

        record_type = str(
            record.get(
                "recordType",
                "",
            )
        )

        content = record.get(
            "content",
            {},
        )

        try:
            content_json = json.dumps(
                content,
                sort_keys=True,
                ensure_ascii=False,
                default=str,
            )
        except TypeError:
            content_json = str(
                content
            )

        return (
            f"{record_type}:"
            f"{content_json}"
        )

    @staticmethod
    def result_record_key(
        result: dict[str, Any],
    ) -> str:
        """
        Extract the stable source-record key from
        a previously generated pipeline result.
        """

        record = result.get(
            "record",
            {},
        )

        if not isinstance(
            record,
            dict,
        ):
            return ""

        return PipelineRunner.record_key(
            record
        )

    @classmethod
    def load_existing_results(
        cls,
        path: str | Path,
    ) -> list[dict[str, Any]]:
        """
        Load previously generated results.

        Missing output files are treated as an empty
        result set, which makes the first run simple.
        """

        path = Path(path)

        if not path.exists():
            return []

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)

        if not isinstance(
            data,
            list,
        ):
            raise ValueError(
                "Existing pipeline output must "
                "contain a list"
            )

        return data

    @classmethod
    def filter_unprocessed_records(
        cls,
        records: list[dict[str, Any]],
        existing_results: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Return only records that do not already have
        a saved LLM result.
        """

        completed_keys = {
            cls.result_record_key(
                result
            )
            for result in existing_results
        }

        completed_keys.discard("")

        return [
            record
            for record in records
            if cls.record_key(
                record
            ) not in completed_keys
        ]

    async def process_records_resumable(
        self,
        records: list[dict[str, Any]],
        output_path: str | Path,
        task: str = "summarize",
        text_fields: list[str] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Process records while preserving previously completed
        results.

        This method:

        1. Loads existing results.
        2. Skips records that are already completed.
        3. Processes only new records.
        4. Saves the combined results.
        """

        if self.orchestrator is None:
            raise RuntimeError(
                "LLM orchestrator is not configured"
            )

        output_path = Path(
            output_path
        )

        existing_results = (
            self.load_existing_results(
                output_path
            )
        )

        pending_records = (
            self.filter_unprocessed_records(
                records=records,
                existing_results=existing_results,
            )
        )

        print(
            f"Existing results: "
            f"{len(existing_results)}"
        )

        print(
            f"Pending records: "
            f"{len(pending_records)}"
        )

        if not pending_records:
            print(
                "Nothing new to process."
            )

            return existing_results

        new_results = await self.process_records(
            records=pending_records,
            task=task,
            text_fields=text_fields,
            **kwargs,
        )

        combined_results = (
            existing_results
            + new_results
        )

        self.save_json(
            combined_results,
            output_path,
        )

        print(
            f"Saved total results: "
            f"{len(combined_results)}"
        )

        return combined_results

    @staticmethod
    def save_json(
        data: list[dict[str, Any]],
        path: str | Path,
    ) -> None:
        """
        Save pipeline results as JSON.
        """

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with path.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                data,
                file,
                indent=2,
                ensure_ascii=False,
            )