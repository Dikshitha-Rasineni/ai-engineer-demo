import asyncio
import json
import os
import random
import re
import time
from pathlib import Path
from typing import Optional

import aiohttp


GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
CACHE_PATH = Path("data/processed/github_cache.json")


class GitHubEnricher:
    def __init__(
        self,
        token: Optional[str] = None,
        max_retries: int = 3,
        concurrency: int = 3,
    ):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.max_retries = max_retries
        self.semaphore = asyncio.Semaphore(concurrency)
        self.cache = self._load_cache()
        self.cache_lock = asyncio.Lock()

    def _headers(self) -> dict:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-engineer-demo",
        }

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        return headers

    def _load_cache(self) -> dict:
        if not CACHE_PATH.exists():
            return {}

        try:
            with CACHE_PATH.open("r", encoding="utf-8") as file:
                return json.load(file)
        except (json.JSONDecodeError, OSError):
            return {}

    async def _save_cache(self) -> None:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)

        async with self.cache_lock:
            with CACHE_PATH.open("w", encoding="utf-8") as file:
                json.dump(
                    self.cache,
                    file,
                    indent=2,
                    ensure_ascii=False,
                )

    @staticmethod
    def _normalize_title(title: str) -> str:
        title = title.lower()
        title = re.sub(r"[^a-z0-9\s]", " ", title)
        title = re.sub(r"\s+", " ", title).strip()
        return title

    async def find_repository(
        self,
        session: aiohttp.ClientSession,
        title: str,
    ) -> Optional[dict]:

        query = self._normalize_title(title)

        # Cache first.
        if query in self.cache:
            return self.cache[query]

        params = {
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": 5,
        }

        async with self.semaphore:

            for attempt in range(self.max_retries):

                try:
                    async with session.get(
                        GITHUB_SEARCH_URL,
                        params=params,
                        headers=self._headers(),
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as response:

                        # Rate limited.
                        if response.status == 429:
                            retry_after = response.headers.get(
                                "Retry-After"
                            )

                            delay = (
                                float(retry_after)
                                if retry_after
                                else min(2 ** attempt, 10)
                            )

                            delay += random.uniform(0, 0.5)

                            print(
                                f"GitHub 429 for query "
                                f"'{title[:50]}...' "
                                f"— retrying in {delay:.1f}s"
                            )

                            await asyncio.sleep(delay)
                            continue

                        # GitHub can use 403 for rate limits.
                        if response.status == 403:
                            remaining = response.headers.get(
                                "X-RateLimit-Remaining"
                            )

                            if remaining == "0":
                                print(
                                    "GitHub rate limit exhausted. "
                                    "Skipping GitHub enrichment for this request."
                                )
                                return None

                                if reset:
                                    delay = max(
                                        int(reset) - int(time.time()),
                                        1,
                                    )
                                else:
                                    delay = min(
                                        2 ** attempt,
                                        10,
                                    )

                                delay += random.uniform(0, 0.5)

                                print(
                                    "GitHub rate limit reached — "
                                    f"retrying in {delay:.1f}s"
                                )

                                await asyncio.sleep(delay)
                                continue

                            return None

                        response.raise_for_status()

                        data = await response.json()

                    repositories = data.get("items", [])

                    if not repositories:
                        result = None
                    else:
                        repository = repositories[0]

                        result = {
                            "github_url": repository.get("html_url"),
                            "github_stars": repository.get(
                                "stargazers_count"
                            ),
                        }

                    self.cache[query] = result
                    await self._save_cache()

                    return result

                except (
                    aiohttp.ClientError,
                    asyncio.TimeoutError,
                ) as error:

                    if attempt == self.max_retries - 1:
                        print(
                            f"GitHub request failed for "
                            f"'{title[:50]}...': {error}"
                        )
                        return None

                    delay = min(2 ** attempt, 10)
                    delay += random.uniform(0, 0.5)

                    await asyncio.sleep(delay)

        return None