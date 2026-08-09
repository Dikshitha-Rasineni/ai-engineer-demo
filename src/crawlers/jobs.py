import asyncio
from datetime import datetime, timezone
from typing import Any

import aiohttp

from src.schemas.models import JobData, JobEntity
from src.utils.storage import save_json


# =========================================================
# SOURCE URLS
# =========================================================

ARBEITNOW_API_URL = (
    "https://www.arbeitnow.com/api/job-board-api"
)

HIMALAYAS_API_URL = (
    "https://himalayas.app/jobs/api"
)

JOBICY_API_URL = (
    "https://jobicy.com/api/v2/remote-jobs"
)

REMOTE_OK_API_URL = (
    "https://remoteok.com/api"
)

REMOTIVE_API_URL = (
    "https://remotive.com/api/remote-jobs"
)


# =========================================================
# AI KEYWORDS
# =========================================================

AI_ROLE_KEYWORDS = {
    "artificial intelligence",
    "machine learning",
    "deep learning",
    "data scientist",
    "data science",
    "natural language processing",
    "computer vision",
    "large language model",
    "llm",
    "generative ai",
    "genai",
    "robotics",
    "ai engineer",
    "machine learning engineer",
    "ml engineer",
    "research scientist",
    "research engineer",
}


ROLE_FAMILY_RULES = {
    "AI/ML": {
        "artificial intelligence",
        "machine learning",
        "deep learning",
        "large language model",
        "llm",
        "generative ai",
        "genai",
        "ai engineer",
        "machine learning engineer",
        "ml engineer",
        "ai/ml",
        "ai-native",
    },
    "Data Science": {
        "data scientist",
        "data science",
        "data analyst",
        "analytics",
    },
    "NLP": {
        "natural language processing",
        "nlp",
        "language model",
    },
    "Computer Vision": {
        "computer vision",
        "vision engineer",
        "visual recognition",
    },
    "Robotics": {
        "robotics",
        "robotics engineer",
        "robotics scientist",
    },
    "Research": {
        "research scientist",
        "research engineer",
        "researcher",
    },
}


# =========================================================
# JOB CRAWLER
# =========================================================

class JobsCrawler:

    def __init__(
        self,
        api_url: str = ARBEITNOW_API_URL,
    ):
        self.api_url = api_url

    # =====================================================
    # GENERIC HTTP JSON FETCH
    # =====================================================

    async def fetch_json(
        self,
        session: aiohttp.ClientSession,
        url: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:

        try:
            async with session.get(
                url,
                params=params,
                timeout=aiohttp.ClientTimeout(
                    total=30
                ),
            ) as response:

                response.raise_for_status()

                return await response.json(
                    content_type=None
                )

        except Exception as exc:

            print(
                f"ERROR fetching {url}: {exc}"
            )

            return None

    # =====================================================
    # ARBEITNOW
    # =====================================================

    async def fetch_jobs(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:

        data = await self.fetch_json(
            session,
            self.api_url,
        )

        if not isinstance(data, dict):
            return []

        jobs = data.get(
            "data",
            [],
        )

        if not isinstance(jobs, list):
            return []

        return jobs

    # =====================================================
    # HIMALAYAS
    # =====================================================

    async def fetch_himalayas(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:

        data = await self.fetch_json(
            session,
            HIMALAYAS_API_URL,
        )

        if not isinstance(data, dict):
            return []

        jobs = data.get(
            "jobs",
            [],
        )

        if not isinstance(jobs, list):
            return []

        return jobs

    # =====================================================
    # JOBICY
    # =====================================================

    async def fetch_jobicy(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:

        data = await self.fetch_json(
            session,
            JOBICY_API_URL,
        )

        if not isinstance(data, dict):
            return []

        jobs = data.get(
            "jobs",
            [],
        )

        if not isinstance(jobs, list):
            return []

        return jobs

    # =====================================================
    # REMOTE OK
    # =====================================================

    async def fetch_remote_ok(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:

        data = await self.fetch_json(
            session,
            REMOTE_OK_API_URL,
        )

        if not isinstance(data, list):
            return []

        # RemoteOK sometimes includes metadata objects.
        return [
            job
            for job in data
            if isinstance(job, dict)
            and job.get("position")
        ]

    # =====================================================
    # REMOTIVE
    # =====================================================

    async def fetch_remotive(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:

        data = await self.fetch_json(
            session,
            REMOTIVE_API_URL,
        )

        if not isinstance(data, dict):
            return []

        jobs = data.get(
            "jobs",
            [],
        )

        if not isinstance(jobs, list):
            return []

        return jobs

    # =====================================================
    # DATE PARSER
    # =====================================================

    @staticmethod
    def parse_date(
        value: Any,
    ) -> datetime | None:

        if value is None:
            return None

        if isinstance(
            value,
            datetime,
        ):

            if value.tzinfo is None:
                return value.replace(
                    tzinfo=timezone.utc
                )

            return value

        if isinstance(
            value,
            (int, float),
        ):

            try:
                return datetime.fromtimestamp(
                    value,
                    tz=timezone.utc,
                )
            except (ValueError, OSError):
                return None

        if isinstance(
            value,
            str,
        ):

            value = value.strip()

            if not value:
                return None

            if value.isdigit():

                try:
                    return datetime.fromtimestamp(
                        int(value),
                        tz=timezone.utc,
                    )
                except (ValueError, OSError):
                    return None

            try:

                parsed = datetime.fromisoformat(
                    value.replace(
                        "Z",
                        "+00:00",
                    )
                )

                if parsed.tzinfo is None:
                    parsed = parsed.replace(
                        tzinfo=timezone.utc
                    )

                return parsed

            except ValueError:
                pass

            # Common date-only format
            try:

                parsed = datetime.strptime(
                    value,
                    "%Y-%m-%d",
                )

                return parsed.replace(
                    tzinfo=timezone.utc
                )

            except ValueError:
                return None

        return None

    # =====================================================
    # NORMALIZE TITLE
    # =====================================================

    @staticmethod
    def normalize_title(
        job: dict[str, Any],
    ) -> str:

        title = (
            job.get("title")
            or job.get("position")
            or job.get("job_title")
            or ""
        )

        return str(title).strip()

    # =====================================================
    # NORMALIZE DESCRIPTION
    # =====================================================

    @staticmethod
    def normalize_description(
        job: dict[str, Any],
    ) -> str:

        description = (
            job.get("description")
            or job.get("jobDescription")
            or job.get("job_description")
            or ""
        )

        return str(description).strip()

    # =====================================================
    # NORMALIZE TAGS
    # =====================================================

    @staticmethod
    def normalize_tags(
        job: dict[str, Any],
    ) -> set[str]:

        tags = (
            job.get("tags")
            or job.get("keywords")
            or []
        )

        if isinstance(
            tags,
            str,
        ):
            tags = [
                tag.strip()
                for tag in tags.split(",")
                if tag.strip()
            ]

        if not isinstance(
            tags,
            list,
        ):
            return set()

        return {
            str(tag).strip().lower()
            for tag in tags
            if str(tag).strip()
        }

    # =====================================================
    # AI JOB DETECTION
    # =====================================================

    @staticmethod
    def is_ai_job(
        job: dict[str, Any],
    ) -> bool:

        title = JobsCrawler.normalize_title(
            job
        ).lower()

        tags = JobsCrawler.normalize_tags(
            job
        )

        # -------------------------------------------------
        # Explicit AI titles
        # -------------------------------------------------

        strong_title_keywords = {
            "ai engineer",
            "artificial intelligence engineer",
            "machine learning engineer",
            "ml engineer",
            "machine learning scientist",
            "data scientist",
            "data science",
            "deep learning engineer",
            "computer vision engineer",
            "nlp engineer",
            "nlp scientist",
            "natural language processing",
            "llm engineer",
            "research scientist",
            "ai researcher",
            "machine learning researcher",
            "robotics engineer",
            "robotics scientist",
            "generative ai",
            "genai",
            "ai/ml",
            "ai-native",
        }

        if any(
            keyword in title
            for keyword
            in strong_title_keywords
        ):
            return True

        # -------------------------------------------------
        # Research Engineer is ambiguous.
        # Require an AI-related tag.
        # -------------------------------------------------

        if "research engineer" in title:

            research_ai_tags = {
                "machine learning",
                "deep learning",
                "artificial intelligence",
                "computer vision",
                "natural language processing",
                "nlp",
                "large language model",
                "llm",
                "generative ai",
                "genai",
                "robotics",
            }

            if tags.intersection(
                research_ai_tags
            ):
                return True

        # -------------------------------------------------
        # Generic Software Engineer +
        # explicit Machine Learning tag.
        #
        # This preserves the existing unit test.
        # -------------------------------------------------

        if (
            "software engineer" in title
            and "machine learning" in tags
        ):
            return True

        return False

    # =====================================================
    # ROLE FAMILY
    # =====================================================

    @staticmethod
    def determine_role_family(
        job: dict[str, Any],
    ) -> str:

        title = JobsCrawler.normalize_title(
            job
        ).lower()

        description = (
            JobsCrawler.normalize_description(
                job
            ).lower()
        )

        tags = JobsCrawler.normalize_tags(
            job
        )

        # -------------------------------------------------
        # TITLE HAS PRIORITY
        # -------------------------------------------------

        if (
            "computer vision" in title
            or "vision engineer" in title
        ):
            return "Computer Vision"

        if (
            "nlp engineer" in title
            or "nlp scientist" in title
            or "natural language processing" in title
            or "language model engineer" in title
        ):
            return "NLP"

        if (
            "robotics" in title
            or "robotics engineer" in title
            or "robotics scientist" in title
        ):
            return "Robotics"

        if (
            "research scientist" in title
            or "ai researcher" in title
            or "machine learning researcher" in title
        ):
            return "Research"

        if (
            "data scientist" in title
            or "data science" in title
            or "data analyst" in title
        ):
            return "Data Science"

        if (
            "ai engineer" in title
            or "artificial intelligence engineer" in title
            or "machine learning engineer" in title
            or "ml engineer" in title
            or "machine learning scientist" in title
            or "deep learning engineer" in title
            or "llm engineer" in title
            or "generative ai" in title
            or "genai" in title
            or "ai/ml" in title
            or "ai-native" in title
        ):
            return "AI/ML"

        # -------------------------------------------------
        # Research Engineer
        # -------------------------------------------------

        if "research engineer" in title:

            research_tags = {
                "machine learning",
                "deep learning",
                "artificial intelligence",
                "computer vision",
                "natural language processing",
                "nlp",
                "large language model",
                "llm",
                "generative ai",
                "genai",
                "robotics",
            }

            if tags.intersection(
                research_tags
            ):
                return "Research"

        # -------------------------------------------------
        # Software Engineer + ML tag
        # -------------------------------------------------

        if (
            "software engineer" in title
            and "machine learning" in tags
        ):
            return "AI/ML"

        # -------------------------------------------------
        # Description-based classification
        #
        # Only use this after checking the title.
        # -------------------------------------------------

        if (
            "computer vision" in description
            and "engineer" in title
        ):
            return "Computer Vision"

        if (
            (
                "natural language processing"
                in description
            )
            and "engineer" in title
        ):
            return "NLP"

        if (
            "machine learning" in description
            and (
                "engineer" in title
                or "scientist" in title
            )
        ):
            return "AI/ML"

        return "Other"

    # =====================================================
    # COMPANY
    # =====================================================

    @staticmethod
    def normalize_company(
        job: dict[str, Any],
    ) -> str:

        company = (
            job.get("company_name")
            or job.get("company")
            or job.get("companyName")
            or job.get("employer")
        )

        if isinstance(
            company,
            dict,
        ):
            company = (
                company.get("name")
                or company.get("title")
            )

        return str(
            company or "Unknown"
        ).strip()

    # =====================================================
    # REMOTE
    # =====================================================

    @staticmethod
    def normalize_remote(
        job: dict[str, Any],
    ) -> bool:

        value = (
            job.get("remote")
            if "remote" in job
            else job.get("is_remote")
        )

        if isinstance(
            value,
            bool,
        ):
            return value

        if isinstance(
            value,
            str,
        ):

            return value.lower().strip() in {
                "true",
                "yes",
                "remote",
                "1",
            }

        return bool(value)

    # =====================================================
    # URL
    # =====================================================

    @staticmethod
    def normalize_url(
        job: dict[str, Any],
    ) -> str:

        url = (
            job.get("url")
            or job.get("job_url")
            or job.get("link")
            or ""
        )

        return str(url).strip()

    # =====================================================
    # DATE
    # =====================================================

    @staticmethod
    def normalize_date(
        job: dict[str, Any],
    ) -> datetime | None:

        for key in (
            "created_at",
            "publication_date",
            "published_at",
            "date",
            "pubDate",
        ):

            value = job.get(key)

            if value is not None:

                result = JobsCrawler.parse_date(
                    value
                )

                if result is not None:
                    return result

        return None

    # =====================================================
    # SOURCE
    # =====================================================

    @staticmethod
    def normalize_source(
        job: dict[str, Any],
        default: str = "Unknown",
    ) -> str:

        source = (
            job.get("source")
            or job.get("source_name")
            or job.get("board")
            or default
        )

        return str(
            source
        ).strip() or default

    # =====================================================
    # DEDUPLICATION
    # =====================================================

    @staticmethod
    def deduplicate(
        jobs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        unique: dict[str, dict[str, Any]] = {}

        for job in jobs:

            slug = job.get(
                "slug"
            )

            if slug:

                key = (
                    f"slug:"
                    f"{str(slug).strip().lower()}"
                )

                if key not in unique:
                    unique[key] = job

                continue

            url = JobsCrawler.normalize_url(
                job
            )

            if url:

                key = (
                    f"url:"
                    f"{url.lower()}"
                )

                if key not in unique:
                    unique[key] = job

                continue

            fallback_key = (
                f"{JobsCrawler.normalize_company(job).lower()}|"
                f"{JobsCrawler.normalize_title(job).lower()}|"
                f"{job.get('created_at', '')}"
            )

            if fallback_key not in unique:
                unique[fallback_key] = job

        return list(
            unique.values()
        )

    # =====================================================
    # NORMALIZE SOURCE-SPECIFIC JOB
    # =====================================================

    @staticmethod
    def normalize_job(
        job: dict[str, Any],
        source: str,
    ) -> dict[str, Any]:

        normalized = dict(job)

        normalized["title"] = (
            JobsCrawler.normalize_title(job)
        )

        normalized["description"] = (
            JobsCrawler.normalize_description(job)
        )

        normalized["tags"] = list(
            JobsCrawler.normalize_tags(job)
        )

        normalized["company_name"] = (
            JobsCrawler.normalize_company(job)
        )

        normalized["url"] = (
            JobsCrawler.normalize_url(job)
        )

        normalized["remote"] = (
            JobsCrawler.normalize_remote(job)
        )

        normalized["created_at"] = (
            JobsCrawler.normalize_date(job)
        )

        normalized["source"] = source

        return normalized

    # =====================================================
    # RUN CRAWLER
    # =====================================================

    async def run(
        self,
    ) -> list[JobEntity]:

        headers = {
            "User-Agent":
                "ai-engineer-demo/1.0"
        }

        async with aiohttp.ClientSession(
            headers=headers
        ) as session:

            results = await asyncio.gather(
                self.fetch_jobs(session),
                self.fetch_himalayas(session),
                self.fetch_jobicy(session),
                self.fetch_remote_ok(session),
                self.fetch_remotive(session),
                return_exceptions=True,
            )

        source_names = [
            "Arbeitnow",
            "Himalayas",
            "Jobicy",
            "Remote OK",
            "Remotive",
        ]

        all_jobs: list[dict[str, Any]] = []

        print(
            f"Fetched jobs across sources."
        )

        print(
            "\nSource counts:"
        )

        for source, result in zip(
            source_names,
            results,
        ):

            if isinstance(
                result,
                Exception,
            ):

                print(
                    f"{source}: ERROR - {result}"
                )

                continue

            jobs = (
                result
                if isinstance(
                    result,
                    list,
                )
                else []
            )

            print(
                f"{source}: {len(jobs)}"
            )

            for job in jobs:

                if not isinstance(
                    job,
                    dict,
                ):
                    continue

                all_jobs.append(
                    self.normalize_job(
                        job,
                        source,
                    )
                )

        print(
            f"\nFetched "
            f"{len(all_jobs)} jobs across sources."
        )

        # -------------------------------------------------
        # AI FILTER
        # -------------------------------------------------

        ai_jobs = [
            job
            for job in all_jobs
            if self.is_ai_job(job)
        ]

        print(
            f"AI-related jobs: "
            f"{len(ai_jobs)}"
        )

        # -------------------------------------------------
        # DEDUPLICATION
        # -------------------------------------------------

        ai_jobs = self.deduplicate(
            ai_jobs
        )

        print(
            f"After deduplication: "
            f"{len(ai_jobs)}"
        )

        # -------------------------------------------------
        # SCHEMA CREATION
        # -------------------------------------------------

        entities: list[JobEntity] = []

        for job in ai_jobs:

            date = (
                job.get("created_at")
            )

            if not isinstance(
                date,
                datetime,
            ):
                continue

            title = (
                self.normalize_title(
                    job
                )
            )

            url = (
                self.normalize_url(
                    job
                )
            )

            if not title or not url:
                continue

            source = (
                self.normalize_source(
                    job
                )
            )

            data = JobData(
                company=(
                    self.normalize_company(
                        job
                    )
                ),
                title=title,
                date=date,
                is_remote=(
                    self.normalize_remote(
                        job
                    )
                ),
                role_family=(
                    self.determine_role_family(
                        job
                    )
                ),
                url=url,
                source=source,
            )

            entities.append(
                JobEntity(
                    content=data
                )
            )

        return entities


# =========================================================
# MAIN
# =========================================================

async def main():

    print(
        "Fetching AI jobs from multiple sources..."
    )

    crawler = JobsCrawler()

    jobs = await crawler.run()

    output = [
        job.model_dump(
            mode="json"
        )
        for job in jobs
    ]

    save_json(
        output,
        "data/processed/jobs.json",
    )

    print(
        f"\nSaved {len(output)} AI jobs to "
        "data/processed/jobs.json"
    )

    sources = sorted(
        {
            job["content"].get(
                "source",
                "Unknown",
            )
            for job in output
        }
    )

    print(
        f"Distinct sources in final dataset: "
        f"{len(sources)}"
    )

    print(
        f"Sources: {sources}"
    )

    print(
        "\nSample jobs:"
    )

    for job in output[:10]:

        content = job["content"]

        print(
            f"Company: "
            f"{content['company']}"
        )

        print(
            f"Title: "
            f"{content['title']}"
        )

        print(
            f"Date: "
            f"{content['date']}"
        )

        print(
            f"Remote: "
            f"{content['is_remote']}"
        )

        print(
            f"Role family: "
            f"{content['role_family']}"
        )

        print(
            f"Source: "
            f"{content['source']}"
        )

        print(
            f"URL: "
            f"{content['url']}"
        )

        print(
            "-" * 60
        )


if __name__ == "__main__":
    asyncio.run(main())