from datetime import datetime, timezone

from src.schemas.models import (
    JobEntity,
    PricingModel,
    ProductEntity,
    ResearchPaperEntity,
    StartupEntity,
    Source,
    NewsData,
    NewsEntity,
)


def test_startup_schema():
    startup = StartupEntity(
        source=Source(
            name="Example Source",
            url="https://example.com/startup"
        ),
        content={
            "entityName": "Example AI",
            "employeeCount": 50
        },
        collectedAt=datetime.now(timezone.utc),
    )

    assert startup.recordType == "STARTUP"
    assert startup.content.entityName == "Example AI"


def test_product_schema():
    product = ProductEntity(
        source=Source(
            name="Example Source",
            url="https://example.com/product"
        ),
content={
    "productName": "Example Product",
    "startupName": "Example AI",
    "pricingModel": PricingModel.FREEMIUM,
},
        collectedAt=datetime.now(timezone.utc),
    )

    assert product.recordType == "PRODUCT"
    assert product.content.pricingModel == PricingModel.FREEMIUM


def test_research_paper_schema():
    paper = ResearchPaperEntity(
        content={
            "title": "Example AI Research Paper",
            "authors": ["Author One", "Author Two"],
            "paper_url": "https://arxiv.org/abs/example",
            "github_url": "https://github.com/example/repo",
            "github_stars": 125,
            "published_date": datetime.now(timezone.utc),
        }
    )

    assert paper.recordType == "RESEARCH_PAPER"
    assert paper.content.github_stars == 125


def test_job_schema():
    job = JobEntity(
        content={
            "company": "Example AI",
            "title": "Machine Learning Engineer",
            "date": datetime.now(timezone.utc),
            "is_remote": True,
            "role_family": "Engineering",
            "url": "https://example.com/jobs/ml-engineer",
        }
    )

    assert job.schemaVersion == "1.0"
    assert job.recordType == "JOB"
    assert job.content.company == "Example AI"
    assert job.content.title == "Machine Learning Engineer"
    assert job.content.is_remote is True
    assert job.content.role_family == "Engineering"
    assert job.content.url == (
        "https://example.com/jobs/ml-engineer"
    )

def test_news_schema():
    data = NewsData(
        title="New AI Model Released",
        source="Test Source",
        url="https://example.com/article",
        published_at=datetime.now(),
    )

    entity = NewsEntity(
        content=data
    )

    assert entity.recordType == "NEWS"
    assert entity.content.title == "New AI Model Released"
    assert entity.content.source == "Test Source"
    assert entity.content.url == "https://example.com/article"