import argparse
import asyncio
from datetime import datetime
from typing import Any

import aiohttp
import feedparser

from src.crawlers.github import GitHubEnricher
from src.schemas.models import ResearchPaperData, ResearchPaperEntity
from src.utils.storage import save_json
from src.utils.urls import normalize_url


ARXIV_API_URL = "https://export.arxiv.org/api/query"


class ArxivCrawler:
    def __init__(
        self,
        category: str = "cs.AI",
        batch_size: int = 100,
        concurrency: int = 3,
    ):
        self.category = category
        self.batch_size = batch_size
        self.concurrency = concurrency

    async def fetch_batch(
        self,
        session: aiohttp.ClientSession,
        start: int,
        count: int,
    ) -> str:

        params = {
            "search_query": f"cat:{self.category}",
            "start": start,
            "max_results": count,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }

        async with session.get(
            ARXIV_API_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=60),
        ) as response:
            response.raise_for_status()
            return await response.text()

    def parse(
        self,
        xml_data: str,
    ) -> list[dict[str, Any]]:

        feed = feedparser.parse(xml_data)

        papers = []

        for entry in feed.entries:
            authors = [
                author.name
                for author in entry.get("authors", [])
            ]

            published = entry.get("published")

            published_date = None

            if published:
                published_date = datetime.fromisoformat(
                    published.replace("Z", "+00:00")
                )

            papers.append(
                {
                    "title": " ".join(
                        entry.title.split()
                    ),
                    "authors": authors,
                    "paper_url": normalize_url(
                        entry.link
                    ),
                    "published_date": published_date,
                }
            )

        return papers

    async def run(
        self,
        total: int,
    ) -> list[dict[str, Any]]:

        connector = aiohttp.TCPConnector(
            limit=self.concurrency
        )

        timeout = aiohttp.ClientTimeout(
            total=60
        )

        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
        ) as session:

            starts = list(
                range(
                    0,
                    total,
                    self.batch_size,
                )
            )

            semaphore = asyncio.Semaphore(
                self.concurrency
            )

            async def fetch_with_limit(
                start: int,
            ) -> list[dict[str, Any]]:

                async with semaphore:

                    count = min(
    self.batch_size,
    total - start,
)

                    xml_data = await self.fetch_batch(
                        session,
                        start,
                        count,
                    )

                    return self.parse(
                        xml_data
                    )

            tasks = [
                fetch_with_limit(start)
                for start in starts
            ]

            results = await asyncio.gather(
                *tasks
            )

        papers = []

        for batch in results:
            papers.extend(batch)

        # Remove duplicate papers using paper URL.
        unique_papers = {}

        for paper in papers:
            unique_papers[
                paper["paper_url"]
            ] = paper

        return list(
            unique_papers.values()
        )


async def enrich_papers(
    papers: list[dict[str, Any]],
    github_enricher: GitHubEnricher,
    concurrency: int = 5,
) -> list[ResearchPaperEntity]:

    connector = aiohttp.TCPConnector(
        limit=concurrency
    )

    semaphore = asyncio.Semaphore(
        concurrency
    )

    async with aiohttp.ClientSession(
        connector=connector
    ) as session:

        async def enrich_one(
            paper: dict[str, Any],
        ) -> ResearchPaperEntity:

            async with semaphore:

                github_data = (
                    await github_enricher.find_repository(
                        session,
                        paper["title"],
                    )
                )

            github_url = None
            github_stars = None

            if github_data:
                github_url = github_data.get(
                    "github_url"
                )
                github_stars = github_data.get(
                    "github_stars"
                )

            paper_data = ResearchPaperData(
                title=paper["title"],
                authors=paper["authors"],
                paper_url=paper["paper_url"],
                github_url=github_url,
                github_stars=github_stars,
                published_date=paper[
                    "published_date"
                ],
            )

            return ResearchPaperEntity(
                content=paper_data
            )

        tasks = [
            asyncio.create_task(
                enrich_one(paper)
            )
            for paper in papers
        ]

        results = []

        for index, task in enumerate(
            asyncio.as_completed(tasks),
            start=1,
        ):
            result = await task
            results.append(result)

            if index % 10 == 0 or index == len(tasks):
                print(
                    f"GitHub enrichment: "
                    f"{index}/{len(tasks)}"
                )

        return results


async def main(total: int):

    print(
        f"Fetching up to {total} research papers..."
    )

    crawler = ArxivCrawler(
        category="cs.AI",
        batch_size=100,
        concurrency=3,
    )

    papers = await crawler.run(
        total
    )

    print(
        f"Fetched {len(papers)} unique papers."
    )

    print(
        "Starting GitHub enrichment..."
    )

    github_enricher = GitHubEnricher(
        max_retries=3,
        concurrency=3,
    )

    enriched = await enrich_papers(
        papers,
        github_enricher,
        concurrency=3,
    )

    output = [
        paper.model_dump(mode="json")
        for paper in enriched
    ]

    save_json(
        output,
        "data/processed/research_papers.json",
    )

    print(
        f"Saved {len(output)} records to "
        "data/processed/research_papers.json"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Number of research papers to fetch",
    )

    args = parser.parse_args()

    asyncio.run(
        main(args.limit)
    )