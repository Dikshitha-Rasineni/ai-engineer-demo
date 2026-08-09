import re
import unicodedata
from collections import defaultdict
from typing import Any


class EntityResolver:
    """
    Deterministic entity resolver.

    Normalizes entity names and creates stable entity keys so that
    records referring to the same entity can be grouped together.
    """

    @staticmethod
    def normalize_name(name: Any) -> str:
        """
        Normalize an entity name for comparison.

        Examples:
            "OpenAI" -> "openai"
            " OpenAI, Inc. " -> "openai"
            "Microsoft Corporation" -> "microsoft"
        """

        if name is None:
            return ""

        value = str(name).strip()

        if not value:
            return ""

        # Normalize Unicode characters.
        value = unicodedata.normalize(
            "NFKD",
            value,
        )

        # Remove accents.
        value = "".join(
            char
            for char in value
            if not unicodedata.combining(char)
        )

        value = value.lower()

        # Replace common company suffixes.
        value = re.sub(
            r"\b(incorporated|inc|corp|corporation|"
            r"company|co|limited|ltd|llc|gmbh|plc)\b",
            "",
            value,
        )

        # Replace punctuation with spaces.
        value = re.sub(
            r"[^a-z0-9]+",
            " ",
            value,
        )

        # Collapse whitespace.
        value = re.sub(
            r"\s+",
            " ",
            value,
        ).strip()

        return value

    @classmethod
    def entity_key(
        cls,
        entity_type: str,
        name: Any,
    ) -> str:
        """
        Create a stable key for an entity.

        Example:
            entity_key("STARTUP", "OpenAI")
            -> "startup:openai"
        """

        normalized_type = (
            str(entity_type)
            .strip()
            .lower()
        )

        normalized_name = cls.normalize_name(
            name
        )

        return (
            f"{normalized_type}:"
            f"{normalized_name}"
        )

    @staticmethod
    def get_entity_type(
        record: dict[str, Any],
    ) -> str:
        """
        Extract the record type from a stored entity.
        """

        return str(
            record.get(
                "recordType",
                "UNKNOWN",
            )
        )

    @staticmethod
    def get_entity_name(
        record: dict[str, Any],
    ) -> str:
        """
        Extract the best available entity name
        from a record.
        """

        content = record.get(
            "content",
            {},
        )

        if not isinstance(
            content,
            dict,
        ):
            return ""

        record_type = (
            record.get(
                "recordType",
                "",
            )
            .upper()
        )

        if record_type == "STARTUP":
            return str(
                content.get(
                    "entityName",
                    "",
                )
            )

        if record_type == "PRODUCT":
            return str(
                content.get(
                    "startupName",
                    "",
                )
            )

        if record_type == "JOB":
            return str(
                content.get(
                    "company",
                    "",
                )
            )

        if record_type == "NEWS":
            return str(
                content.get(
                    "source",
                    "",
                )
            )

        if record_type == "RESEARCH_PAPER":
            # Research papers do not represent a company/entity
            # by default, so use the title as their identity.
            return str(
                content.get(
                    "title",
                    "",
                )
            )

        # Generic fallback.
        for field in (
            "name",
            "entityName",
            "company",
            "startupName",
            "title",
            "source",
        ):
            value = content.get(
                field
            )

            if value:
                return str(value)

        return ""

    @classmethod
    def resolve_record(
        cls,
        record: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Add deterministic entity metadata to a record.

        The original record is not modified.
        """

        result = dict(record)

        entity_type = cls.get_entity_type(
            record
        )

        entity_name = cls.get_entity_name(
            record
        )

        result["entityType"] = entity_type

        result["entityName"] = entity_name

        result["entityKey"] = cls.entity_key(
            entity_type,
            entity_name,
        )

        return result

    @classmethod
    def resolve(
        cls,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Resolve a list of records.

        Each returned record receives:
            entityType
            entityName
            entityKey
        """

        return [
            cls.resolve_record(record)
            for record in records
        ]

    @classmethod
    def group_by_entity(
        cls,
        records: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, Any]]]:
        """
        Group records by their deterministic entity key.
        """

        groups: dict[
            str,
            list[dict[str, Any]],
        ] = defaultdict(list)

        for record in cls.resolve(
            records
        ):
            groups[
                record["entityKey"]
            ].append(record)

        return dict(groups)

    @classmethod
    def unique_entities(
        cls,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Return one representative record per entity.
        """

        groups = cls.group_by_entity(
            records
        )

        return [
            records[0]
            for records in groups.values()
        ]