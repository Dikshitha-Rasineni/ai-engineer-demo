import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiohttp


API_URL = "https://yc-oss.github.io/api/companies/all.json"
SOURCE_NAME = "Y Combinator"
SOURCE_URL = "https://www.ycombinator.com/companies"
OUTPUT_PATH = Path("data/processed/startups.json")

REQUEST_TIMEOUT = 60
MIN_STARTUPS = 1000


class StartupsCrawler:
    """
    Crawls publicly available Y Combinator company data.

    The source contains thousands of publicly launched YC companies.
    The crawler normalizes the records into the project's canonical
    STARTUP schema and removes duplicate company names.
    """

    def __init__(
        self,
        api_url: str = API_URL,
        output_path: str | Path = OUTPUT_PATH,
        min_startups: int = MIN_STARTUPS,
    ):
        self.api_url = api_url
        self.output_path = Path(output_path)
        self.min_startups = min_startups

    @staticmethod
    def normalize_name(name: Any) -> str:
        """
        Normalize a startup name for deduplication.
        """

        if name is None:
            return ""

        value = str(name).strip()

        value = re.sub(
            r"\s+",
            " ",
            value,
        )

        return value

    @staticmethod
    def normalize_employee_count(
        value: Any,
    ) -> int | None:
        """
        Convert employee-count values into integers when possible.

        Examples:
            25 -> 25
            "25" -> 25
            "25 employees" -> 25
            "1,500" -> 1500
        """

        if value is None:
            return None

        if isinstance(
            value,
            bool,
        ):
            return None

        if isinstance(
            value,
            int,
        ):
            return value if value >= 0 else None

        text = str(value).strip()

        if not text:
            return None

        match = re.search(
            r"\d[\d,]*",
            text,
        )

        if not match:
            return None

        try:
            number = int(
                match.group(0).replace(
                    ",",
                    "",
                )
            )

            return number if number >= 0 else None

        except ValueError:
            return None

    @staticmethod
    def extract_employee_count(
        company: dict[str, Any],
    ) -> int | None:
        """
        Extract employee count from the different field names
        that may appear in the upstream YC dataset.
        """

        possible_fields = (
            "employee_count",
            "employees",
            "employeeCount",
            "team_size",
            "teamSize",
        )

        for field in possible_fields:

            value = company.get(field)

            normalized = (
                StartupsCrawler
                .normalize_employee_count(value)
            )

            if normalized is not None:
                return normalized

        return None

    @staticmethod
    def extract_company_url(
        company: dict[str, Any],
        name: str,
    ) -> str:
        """
        Return the most specific legitimate YC company URL
        available in the source.
        """

        possible_fields = (
            "url",
            "company_url",
            "yc_url",
            "website",
        )

        for field in possible_fields:

            value = company.get(field)

            if isinstance(
                value,
                str,
            ) and value.strip():

                return value.strip()

        slug = company.get("slug")

        if isinstance(
            slug,
            str,
        ) and slug.strip():

            return (
                "https://www.ycombinator.com/companies/"
                + slug.strip()
            )

        # Fallback to the YC directory when the upstream
        # record doesn't provide a company-specific URL.
        return SOURCE_URL

    @staticmethod
    def build_record(
        company: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Convert an upstream company object into the canonical
        STARTUP record format used by this project.
        """

        if not isinstance(
            company,
            dict,
        ):
            return None

        name = (
            company.get("name")
            or company.get("company_name")
            or company.get("companyName")
        )

        name = StartupsCrawler.normalize_name(
            name
        )

        if not name:
            return None

        employee_count = (
            StartupsCrawler
            .extract_employee_count(company)
        )

        company_url = (
            StartupsCrawler
            .extract_company_url(
                company,
                name,
            )
        )

        return {
            "schemaVersion": "1.0",
            "recordType": "STARTUP",
            "source": {
                "name": SOURCE_NAME,
                "url": company_url,
            },
            "content": {
                "entityName": name,
                "employeeCount": employee_count,
            },
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        }

    @staticmethod
    def deduplicate(
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Deduplicate startup records by normalized name.
        """

        unique: dict[str, dict[str, Any]] = {}

        for record in records:

            content = record.get(
                "content",
                {},
            )

            name = content.get(
                "entityName",
                "",
            )

            key = re.sub(
                r"\s+",
                " ",
                str(name).strip().lower(),
            )

            if not key:
                continue

            # Keep the first valid occurrence.
            if key not in unique:
                unique[key] = record

        return list(
            unique.values()
        )

    async def fetch_companies(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:
        """
        Fetch the complete company dataset.
        """

        timeout = aiohttp.ClientTimeout(
            total=REQUEST_TIMEOUT
        )

        for attempt in range(3):

            try:

                async with session.get(
                    self.api_url,
                    timeout=timeout,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": (
                            "ai-engineer-demo/"
                            "startup-crawler"
                        ),
                    },
                ) as response:

                    if response.status != 200:
                        raise RuntimeError(
                            "YC API returned HTTP "
                            f"{response.status}"
                        )

                    data = await response.json(
                        content_type=None
                    )

                    if not isinstance(
                        data,
                        list,
                    ):
                        raise ValueError(
                            "YC API response must "
                            "contain a JSON list"
                        )

                    return data

            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                RuntimeError,
            ) as exc:

                if attempt == 2:
                    raise RuntimeError(
                        "Failed to fetch YC companies "
                        f"after 3 attempts: {exc}"
                    ) from exc

                await asyncio.sleep(
                    2**attempt
                )

        return []

    async def crawl(
        self,
    ) -> list[dict[str, Any]]:
        """
        Execute the complete startup crawl.
        """

        print(
            "Fetching Y Combinator startups..."
        )

        async with aiohttp.ClientSession() as session:

            companies = await self.fetch_companies(
                session
            )

        print(
            f"Fetched {len(companies)} companies."
        )

        records = []

        for company in companies:

            record = self.build_record(
                company
            )

            if record is not None:
                records.append(
                    record
                )

        print(
            f"Parsed {len(records)} startup records."
        )

        records = self.deduplicate(
            records
        )

        print(
            f"After deduplication: {len(records)}"
        )

        if len(records) < self.min_startups:
            raise RuntimeError(
                "Startup source produced only "
                f"{len(records)} unique records; "
                f"required at least {self.min_startups}."
            )

        return records

    def save(
        self,
        records: list[dict[str, Any]],
    ) -> None:
        """
        Save normalized records to JSON.
        """

        self.output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with self.output_path.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                records,
                file,
                indent=2,
                ensure_ascii=False,
            )

        print(
            f"Saved {len(records)} startups to "
            f"{self.output_path}"
        )

    async def run(self) -> list[dict[str, Any]]:
        """
        Crawl and save startup records.
        """

        records = await self.crawl()

        self.save(
            records
        )

        return records


async def main() -> None:
    crawler = StartupsCrawler()

    records = await crawler.run()

    print()
    print("Sample startups:")

    for record in records[:10]:

        content = record["content"]

        print(
            f"Company: {content['entityName']}"
        )

        print(
            "Employees: "
            f"{content['employeeCount']}"
        )

        print(
            "Source: "
            f"{record['source']['url']}"
        )

        print(
            "-" * 60
        )


if __name__ == "__main__":
    asyncio.run(main())