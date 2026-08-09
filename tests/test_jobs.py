from datetime import datetime, timezone

from src.crawlers.jobs import JobsCrawler


def test_is_ai_job_with_ai_title():
    job = {
        "title": "Machine Learning Engineer",
        "description": "Build machine learning systems.",
        "tags": [],
    }

    assert JobsCrawler.is_ai_job(job) is True


def test_is_ai_job_with_non_ai_title():
    job = {
        "title": "Sales Development Representative",
        "description": "Work with customers and sales teams.",
        "tags": [],
    }

    assert JobsCrawler.is_ai_job(job) is False


def test_is_ai_job_with_ai_tag():
    job = {
        "title": "Software Engineer",
        "description": "Build software products.",
        "tags": ["Machine Learning"],
    }

    assert JobsCrawler.is_ai_job(job) is True


def test_determine_ai_ml_role_family():
    job = {
        "title": "Machine Learning Engineer",
        "description": "",
        "tags": [],
    }

    assert (
        JobsCrawler.determine_role_family(job)
        == "AI/ML"
    )


def test_determine_data_science_role_family():
    job = {
        "title": "Data Scientist",
        "description": "",
        "tags": [],
    }

    assert (
        JobsCrawler.determine_role_family(job)
        == "Data Science"
    )


def test_determine_robotics_role_family():
    job = {
        "title": "Robotics Engineer",
        "description": "",
        "tags": [],
    }

    assert (
        JobsCrawler.determine_role_family(job)
        == "Robotics"
    )


def test_normalize_remote_true():
    job = {
        "remote": True,
    }

    assert (
        JobsCrawler.normalize_remote(job)
        is True
    )


def test_normalize_remote_false():
    job = {
        "remote": False,
    }

    assert (
        JobsCrawler.normalize_remote(job)
        is False
    )


def test_normalize_remote_string():
    job = {
        "remote": "true",
    }

    assert (
        JobsCrawler.normalize_remote(job)
        is True
    )


def test_parse_unix_timestamp():
    timestamp = 1786300230

    result = JobsCrawler.parse_date(
        timestamp
    )

    assert result is not None
    assert result.tzinfo == timezone.utc


def test_parse_iso_date():
    result = JobsCrawler.parse_date(
        "2026-08-09T18:30:30Z"
    )

    assert result == datetime(
        2026,
        8,
        9,
        18,
        30,
        30,
        tzinfo=timezone.utc,
    )


def test_normalize_company():
    job = {
        "company_name": "Example AI"
    }

    assert (
        JobsCrawler.normalize_company(job)
        == "Example AI"
    )


def test_deduplicate_jobs():
    jobs = [
        {
            "slug": "job-1",
            "company_name": "Example AI",
            "title": "AI Engineer",
        },
        {
            "slug": "job-1",
            "company_name": "Example AI",
            "title": "AI Engineer",
        },
        {
            "slug": "job-2",
            "company_name": "Other AI",
            "title": "ML Engineer",
        },
    ]

    result = JobsCrawler.deduplicate(
        jobs
    )

    assert len(result) == 2