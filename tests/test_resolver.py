from src.entity.resolver import EntityResolver


def test_normalize_name():
    assert (
        EntityResolver.normalize_name(
            "OpenAI, Inc."
        )
        == "openai"
    )


def test_normalize_name_whitespace():
    assert (
        EntityResolver.normalize_name(
            "  OpenAI   "
        )
        == "openai"
    )


def test_normalize_name_accents():
    assert (
        EntityResolver.normalize_name(
            "Café AI"
        )
        == "cafe ai"
    )


def test_entity_key():
    assert (
        EntityResolver.entity_key(
            "STARTUP",
            "OpenAI",
        )
        == "startup:openai"
    )


def test_startup_entity_name():
    record = {
        "recordType": "STARTUP",
        "content": {
            "entityName": "OpenAI",
        },
    }

    assert (
        EntityResolver.get_entity_name(
            record
        )
        == "OpenAI"
    )


def test_product_entity_name():
    record = {
        "recordType": "PRODUCT",
        "content": {
            "startupName": "OpenAI",
        },
    }

    assert (
        EntityResolver.get_entity_name(
            record
        )
        == "OpenAI"
    )


def test_job_entity_name():
    record = {
        "recordType": "JOB",
        "content": {
            "company": "OpenAI",
        },
    }

    assert (
        EntityResolver.get_entity_name(
            record
        )
        == "OpenAI"
    )


def test_news_entity_name():
    record = {
        "recordType": "NEWS",
        "content": {
            "source": "TechCrunch",
        },
    }

    assert (
        EntityResolver.get_entity_name(
            record
        )
        == "TechCrunch"
    )


def test_research_paper_entity_name():
    record = {
        "recordType": "RESEARCH_PAPER",
        "content": {
            "title": "A New AI Model",
        },
    }

    assert (
        EntityResolver.get_entity_name(
            record
        )
        == "A New AI Model"
    )


def test_resolve_record():
    record = {
        "recordType": "STARTUP",
        "content": {
            "entityName": "OpenAI, Inc.",
        },
    }

    result = EntityResolver.resolve_record(
        record
    )

    assert result["entityType"] == "STARTUP"
    assert result["entityName"] == "OpenAI, Inc."
    assert (
        result["entityKey"]
        == "startup:openai"
    )


def test_resolve_does_not_modify_original():
    record = {
        "recordType": "STARTUP",
        "content": {
            "entityName": "OpenAI",
        },
    }

    original = dict(record)

    EntityResolver.resolve_record(
        record
    )

    assert record == original


def test_group_by_entity():
    records = [
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "OpenAI",
            },
        },
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "OpenAI, Inc.",
            },
        },
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "Anthropic",
            },
        },
    ]

    groups = EntityResolver.group_by_entity(
        records
    )

    assert "startup:openai" in groups
    assert "startup:anthropic" in groups

    assert len(
        groups["startup:openai"]
    ) == 2


def test_unique_entities():
    records = [
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "OpenAI",
            },
        },
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "OpenAI, Inc.",
            },
        },
        {
            "recordType": "STARTUP",
            "content": {
                "entityName": "Anthropic",
            },
        },
    ]

    result = (
        EntityResolver.unique_entities(
            records
        )
    )

    assert len(result) == 2