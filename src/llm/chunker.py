from typing import Any


class TextChunker:
    """
    Splits text into deterministic, overlapping chunks suitable
    for LLM processing.

    The chunker supports the different record structures used
    throughout the project, including:

    - Research papers
    - News
    - Jobs
    - Startups
    - Products

    The original record is preserved in every generated chunk.
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        overlap: int = 100,
    ):
        if chunk_size <= 0:
            raise ValueError(
                "chunk_size must be greater than 0"
            )

        if overlap < 0:
            raise ValueError(
                "overlap cannot be negative"
            )

        if overlap >= chunk_size:
            raise ValueError(
                "overlap must be smaller than chunk_size"
            )

        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(
        self,
        text: str,
    ) -> list[str]:
        """
        Split text into overlapping chunks.

        Example:

            chunk_size = 10
            overlap = 2

        Produces chunks where consecutive chunks
        share two characters.
        """

        if not text:
            return []

        text = str(text).strip()

        if not text:
            return []

        chunks: list[str] = []

        start = 0
        text_length = len(text)

        while start < text_length:

            end = min(
                start + self.chunk_size,
                text_length,
            )

            chunk = text[
                start:end
            ].strip()

            if chunk:
                chunks.append(chunk)

            if end >= text_length:
                break

            start = (
                end - self.overlap
            )

        return chunks

    @staticmethod
    def _value_to_text(
        value: Any,
    ) -> str:
        """
        Convert supported field values into clean text.

        Lists such as author names are converted into a
        comma-separated string.
        """

        if value is None:
            return ""

        if isinstance(
            value,
            list,
        ):
            values = []

            for item in value:
                item_text = str(
                    item
                ).strip()

                if item_text:
                    values.append(
                        item_text
                    )

            return ", ".join(
                values
            )

        if isinstance(
            value,
            dict,
        ):
            values = []

            for key, item in value.items():

                item_text = str(
                    item
                ).strip()

                if item_text:
                    values.append(
                        f"{key}: {item_text}"
                    )

            return ", ".join(
                values
            )

        return str(
            value
        ).strip()

    def chunk_record(
        self,
        record: dict[str, Any],
        text_fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Convert a record into LLM-ready chunks.

        The original record is preserved in each chunk.

        If text_fields is not supplied, fields from all supported
        record types are considered.
        """

        if not isinstance(
            record,
            dict,
        ):
            raise TypeError(
                "record must be a dictionary"
            )

        if text_fields is None:
            text_fields = [
                # Research papers / news / generic records
                "title",
                "description",
                "summary",
                "content",

                # Startups
                "entityName",
                "employeeCount",

                # Products
                "productName",
                "startupName",
                "pricingModel",

                # Jobs
                "company",
                "date",
                "is_remote",
                "role_family",

                # Research papers
                "authors",
                "paper_url",
                "github_url",
                "github_stars",
                "published_date",

                # News
                "source",
                "url",
                "published_at",
            ]

        content = record.get(
            "content",
            {},
        )

        if not isinstance(
            content,
            dict,
        ):
            content = {}

        text_parts: list[str] = []

        for field in text_fields:

            value = content.get(
                field
            )

            if value is None:
                continue

            value_text = self._value_to_text(
                value
            )

            if value_text:
                text_parts.append(
                    value_text
                )

        combined_text = "\n".join(
            text_parts
        )

        chunks = self.chunk_text(
            combined_text
        )

        return [
            {
                "chunkIndex": index,
                "text": chunk,
                "record": record,
            }
            for index, chunk in enumerate(
                chunks
            )
        ]

    def chunk_records(
        self,
        records: list[dict[str, Any]],
        text_fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Chunk multiple records while preserving order.
        """

        results: list[dict[str, Any]] = []

        for record in records:

            results.extend(
                self.chunk_record(
                    record,
                    text_fields=text_fields,
                )
            )

        return results