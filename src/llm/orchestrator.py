from typing import Any

from src.llm.providers import LLMProvider


class LLMOrchestrator:
    """
    Coordinates prompt construction and LLM execution.

    The orchestrator is independent of any specific LLM provider.
    """

    def __init__(
        self,
        provider: LLMProvider,
    ):
        if not isinstance(provider, LLMProvider):
            raise TypeError(
                "provider must implement LLMProvider"
            )

        self.provider = provider

    @staticmethod
    def build_prompt(
        text: str,
        task: str = "summarize",
        record_type: str | None = None,
    ) -> str:
        """
        Build a deterministic, record-aware prompt.
        """

        text = str(text).strip()

        if not text:
            raise ValueError(
                "text cannot be empty"
            )

        task = str(task).strip()

        if not task:
            raise ValueError(
                "task cannot be empty"
            )

        normalized_type = (
            str(record_type).strip().upper()
            if record_type
            else None
        )

        if normalized_type == "RESEARCH_PAPER":
            instructions = (
                "You are summarizing a research paper record.\n"
                "Summarize the research topic and main idea "
                "using only information explicitly provided.\n"
                "If only the title is available, clearly state "
                "that the summary is based on the title and do "
                "not invent methods, results, datasets, or findings.\n"
                "Keep the response concise and factual."
            )

        elif normalized_type == "NEWS":
            instructions = (
                "You are summarizing a news article record.\n"
                "Explain what the article is about and the main "
                "takeaway using only the information provided.\n"
                "Do not invent details that are not present in "
                "the input.\n"
                "Keep the response concise and factual."
            )

        elif normalized_type == "JOB":
            instructions = (
                "You are summarizing a job posting.\n"
                "Identify the role, company, remote status, and "
                "role family when those details are provided.\n"
                "Briefly describe the position using only the "
                "information available in the input.\n"
                "Do not invent responsibilities or qualifications."
            )

        elif normalized_type == "PRODUCT":
            instructions = (
                "You are summarizing a product record.\n"
                "Identify the startup or company and pricing model "
                "when provided.\n"
                "Use only information explicitly present in the input."
            )

        elif normalized_type == "STARTUP":
            instructions = (
                "You are summarizing a startup record.\n"
                "Identify the startup name and employee count "
                "when provided.\n"
                "Use only information explicitly present in the input."
            )

        elif normalized_type == "RESEARCH":
            instructions = (
                "You are summarizing a research record.\n"
                "Explain the main topic and purpose using only "
                "the information provided.\n"
                "Do not invent facts."
            )

        else:
            instructions = (
                "Summarize the provided record using only "
                "information explicitly present in the input.\n"
                "Do not invent facts, results, or details."
            )

        type_line = (
            f"Record type: {normalized_type}\n\n"
            if normalized_type
            else ""
        )

        return (
            f"Task: {task}\n\n"
            f"{type_line}"
            f"Instructions:\n"
            f"{instructions}\n\n"
            "Input:\n"
            f"{text}\n\n"
            "Return only the concise factual response."
        )

    @staticmethod
    def record_to_text(
        record: dict[str, Any],
    ) -> str:
        """
        Convert a structured record into useful LLM input.

        This is used internally for prompt construction.
        It does NOT replace the original chunk text.
        """

        if not isinstance(record, dict):
            raise TypeError(
                "record must be a dictionary"
            )

        content = record.get(
            "content",
            {},
        )

        if not isinstance(content, dict):
            content = {}

        parts: list[str] = []

        for key, value in content.items():

            if value is None:
                continue

            if isinstance(value, list):
                value = ", ".join(
                    str(item)
                    for item in value
                )

            parts.append(
                f"{key}: {value}"
            )

        for key in (
            "entityType",
            "entityName",
        ):
            value = record.get(key)

            if value:
                parts.append(
                    f"{key}: {value}"
                )

        return "\n".join(parts).strip()

    async def process_text(
        self,
        text: str,
        task: str = "summarize",
        record_type: str | None = None,
        **kwargs: Any,
    ) -> str:
        """
        Process a single text input through the configured provider.
        """

        prompt = self.build_prompt(
            text=text,
            task=task,
            record_type=record_type,
        )

        return await self.provider.generate(
            prompt,
            **kwargs,
        )

    async def process_chunk(
        self,
        chunk: dict[str, Any],
        task: str = "summarize",
        **kwargs: Any,
    ) -> dict[str, Any]:
        """
        Process a single chunk and preserve its metadata.
        """

        if not isinstance(chunk, dict):
            raise TypeError(
                "chunk must be a dictionary"
            )

        text = chunk.get("text")

        if text is None:
            raise ValueError(
                "chunk must contain 'text'"
            )

        record = chunk.get("record")

        record_type = None

        if isinstance(record, dict):
            record_type = record.get(
                "recordType"
            )

        # Keep the original chunk text for output.
        #
        # The richer structured record is used as the
        # actual LLM input when available.
        llm_text = str(text)

        if isinstance(record, dict):
            rich_text = self.record_to_text(
                record
            )

            if rich_text:
                llm_text = rich_text

        response = await self.process_text(
            text=llm_text,
            task=task,
            record_type=record_type,
            **kwargs,
        )

        return {
            "chunkIndex": chunk.get(
                "chunkIndex",
                0,
            ),
            "text": str(text),
            "response": response,
            "record": record,
        }

    async def process_chunks(
        self,
        chunks: list[dict[str, Any]],
        task: str = "summarize",
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Process multiple chunks sequentially.

        Sequential processing keeps ordering deterministic
        and avoids unnecessary pressure on an LLM provider.
        """

        results = []

        for chunk in chunks:
            result = await self.process_chunk(
                chunk=chunk,
                task=task,
                **kwargs,
            )

            results.append(result)

        return results

    async def process_record(
        self,
        record: dict[str, Any],
        chunker,
        task: str = "summarize",
        text_fields: list[str] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Chunk a record and process all resulting chunks.
        """

        if not isinstance(record, dict):
            raise TypeError(
                "record must be a dictionary"
            )

        # IMPORTANT:
        # Use the existing chunker behavior so that
        # chunk["text"] remains compatible with the
        # existing tests and pipeline.

        chunks = chunker.chunk_record(
            record,
            text_fields=text_fields,
        )

        return await self.process_chunks(
            chunks,
            task=task,
            **kwargs,
        )

    async def process_records(
        self,
        records: list[dict[str, Any]],
        chunker,
        task: str = "summarize",
        text_fields: list[str] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """
        Chunk and process multiple records.
        """

        if not isinstance(records, list):
            raise TypeError(
                "records must be a list"
            )

        results = []

        for record in records:

            record_results = (
                await self.process_record(
                    record=record,
                    chunker=chunker,
                    task=task,
                    text_fields=text_fields,
                    **kwargs,
                )
            )

            results.extend(
                record_results
            )

        return results