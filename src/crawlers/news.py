import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import aiohttp
import feedparser
from bs4 import BeautifulSoup

from src.schemas.models import NewsData, NewsEntity
from src.utils.storage import save_json
from src.utils.urls import normalize_url


NEWS_SOURCES = {
    "TechCrunch": (
        "https://techcrunch.com/feed/"
    ),

    "Ars Technica": (
        "https://feeds.arstechnica.com/arstechnica/index"
    ),

    "The Register": (
        "https://www.theregister.com/headlines.atom"
    ),

    "MIT Technology Review": (
        "https://www.technologyreview.com/topic/artificial-intelligence/feed/"
    ),

    "The Decoder": (
        "https://the-decoder.com/feed/"
    ),

    "MarkTechPost": (
        "https://www.marktechpost.com/feed/"
    ),

    "AI News": (
        "https://www.artificialintelligence-news.com/feed/"
    ),
}


AI_STRONG_TERMS = {
    "artificial intelligence",
    "ai safety",
    "ai model",
    "ai models",
    "ai agent",
    "ai agents",
    "generative ai",
    "machine learning",
    "deep learning",
    "large language model",
    "large language models",
    "llm",
    "llms",
    "openai",
    "anthropic",
    "claude",
    "chatgpt",
    "gpt",
    "gemini",
    "deepmind",
    "copilot",
    "neural network",
    "neural networks",
    "computer vision",
    "ai infrastructure",
    "ai chip",
    "ai chips",
    "ai coding",
    "ai developer",
    "ai developers",
    "ai research",
    "ai technology",
    "ai technologies",
}


AI_CONTEXT_TERMS = {
    "ai",
    "artificial",
    "machine learning",
    "model",
    "models",
    "automation",
    "algorithm",
    "neural",
    "generative",
    "agent",
    "agents",
}


class NewsCrawler:
    """
    Multi-source AI news crawler.

    Pipeline:

        RSS feeds
            ↓
        Parse
            ↓
        24-hour filter
            ↓
        AI relevance filter
            ↓
        Resolve publisher URL
            ↓
        Extract article text
            ↓
        Deduplicate
            ↓
        Canonical NEWS records
    """

    def __init__(
        self,
        sources: dict[str, str] | None = None,
        concurrency: int = 5,
        article_concurrency: int = 8,
    ):
        self.sources = (
            sources
            if sources is not None
            else NEWS_SOURCES
        )

        self.concurrency = concurrency
        self.article_concurrency = article_concurrency

    # =========================================================
    # FEEDS
    # =========================================================

    async def fetch_feed(
        self,
        session: aiohttp.ClientSession,
        source_name: str,
        feed_url: str,
    ) -> tuple[str, str]:

        async with session.get(
            feed_url,
            timeout=aiohttp.ClientTimeout(
                total=30
            ),
            allow_redirects=True,
        ) as response:

            response.raise_for_status()

            return (
                source_name,
                await response.text(),
            )

    @staticmethod
    def parse_feed(
        source_name: str,
        xml_data: str,
    ) -> list[dict[str, Any]]:

        feed = feedparser.parse(
            xml_data
        )

        articles = []

        for entry in feed.entries:

            published_at = None

            if entry.get(
                "published_parsed"
            ):
                published_at = datetime(
                    *entry.published_parsed[:6],
                    tzinfo=timezone.utc,
                )

            elif entry.get(
                "updated_parsed"
            ):
                published_at = datetime(
                    *entry.updated_parsed[:6],
                    tzinfo=timezone.utc,
                )

            if published_at is None:
                continue

            title = " ".join(
                str(
                    entry.get(
                        "title",
                        "",
                    )
                ).split()
            )

            summary = str(
                entry.get(
                    "summary",
                    "",
                )
            )

            url = normalize_url(
                entry.get(
                    "link",
                    "",
                )
            )

            if not title or not url:
                continue

            source = source_name

            original_source = entry.get(
                "source"
            )

            if isinstance(
                original_source,
                dict,
            ):
                source = (
                    original_source.get(
                        "title"
                    )
                    or source_name
                )

            articles.append(
                {
                    "title": title,
                    "source": source,
                    "url": url,
                    "published_at": published_at,
                    "summary": summary,
                    "full_text": "",
                }
            )

        return articles

    # =========================================================
    # FILTERING
    # =========================================================

    @staticmethod
    def filter_recent(
        articles: list[dict[str, Any]],
        hours: int = 24,
    ) -> list[dict[str, Any]]:

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(hours=hours)
        )

        return [
            article
            for article in articles
            if article["published_at"] >= cutoff
        ]

    @staticmethod
    def is_ai_related(
        article: dict[str, Any],
    ) -> bool:

        text = (
            f"{article.get('title', '')} "
            f"{article.get('summary', '')} "
            f"{article.get('full_text', '')}"
        ).lower()

        strong_score = sum(
            term in text
            for term in AI_STRONG_TERMS
        )

        context_score = sum(
            term in text
            for term in AI_CONTEXT_TERMS
        )

        if strong_score >= 1:
            return True

        return context_score >= 2

    # =========================================================
    # URL HANDLING
    # =========================================================

    @staticmethod
    def is_google_news_url(
        url: str,
    ) -> bool:

        try:
            hostname = (
                urlparse(url)
                .hostname
                or ""
            ).lower()

            return (
                hostname == "news.google.com"
                or hostname.endswith(
                    ".news.google.com"
                )
            )

        except Exception:
            return False

    @staticmethod
    def publisher_from_url(
        url: str,
    ) -> str | None:

        try:
            hostname = (
                urlparse(url)
                .hostname
                or ""
            ).lower()

            if not hostname:
                return None

            if hostname.startswith(
                "www."
            ):
                hostname = hostname[4:]

            mapping = {
                "techcrunch.com": "TechCrunch",
                "venturebeat.com": "VentureBeat",
                "arstechnica.com": "Ars Technica",
                "theregister.com": "The Register",
                "technologyreview.com":
                    "MIT Technology Review",
                "the-decoder.com": "The Decoder",
                "marktechpost.com": "MarkTechPost",
                "artificialintelligence-news.com":
                    "AI News",
            }

            return mapping.get(
                hostname
            )

        except Exception:
            return None

    @staticmethod
    async def resolve_article_url(
        session: aiohttp.ClientSession,
        url: str,
    ) -> str:

        if not url:
            return url

        # For ordinary publisher URLs, don't needlessly
        # perform another request.
        if not NewsCrawler.is_google_news_url(
            url
        ):
            return normalize_url(
                url
            )

        try:

            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(
                    total=20
                ),
                allow_redirects=True,
            ) as response:

                final_url = normalize_url(
                    str(response.url)
                )

                if (
                    final_url
                    and not NewsCrawler.is_google_news_url(
                        final_url
                    )
                ):
                    return final_url

        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
        ):
            pass

        return url

    # =========================================================
    # ARTICLE EXTRACTION
    # =========================================================

    @staticmethod
    def clean_text(
        text: str,
    ) -> str:

        text = re.sub(
            r"\s+",
            " ",
            text,
        )

        return text.strip()

    @staticmethod
    def extract_article_text(
        html: str,
    ) -> str:

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        for tag in soup(
            [
                "script",
                "style",
                "noscript",
                "svg",
                "nav",
                "footer",
                "header",
                "form",
                "aside",
            ]
        ):
            tag.decompose()

        candidates = []

        for selector in (
            "article",
            "main",
            '[role="main"]',
            ".article-content",
            ".article-body",
            ".entry-content",
            ".post-content",
            ".story-body",
        ):

            for element in soup.select(
                selector
            ):

                text = element.get_text(
                    " ",
                    strip=True,
                )

                if len(text) > 200:
                    candidates.append(
                        text
                    )

        if candidates:

            candidates.sort(
                key=len,
                reverse=True,
            )

            return NewsCrawler.clean_text(
                candidates[0]
            )

        paragraphs = []

        for paragraph in soup.find_all(
            "p"
        ):

            text = NewsCrawler.clean_text(
                paragraph.get_text(
                    " ",
                    strip=True,
                )
            )

            if len(text) >= 40:
                paragraphs.append(
                    text
                )

        return NewsCrawler.clean_text(
            " ".join(paragraphs)
        )

    async def fetch_article(
        self,
        session: aiohttp.ClientSession,
        article: dict[str, Any],
    ) -> dict[str, Any]:

        resolved_url = (
            await self.resolve_article_url(
                session,
                article["url"],
            )
        )

        article["url"] = (
            resolved_url
            or article["url"]
        )

        # If Google News could not be resolved,
        # don't attempt to treat the redirect page as
        # the actual article.
        if self.is_google_news_url(
            article["url"]
        ):
            return article

        try:

            async with session.get(
                article["url"],
                timeout=aiohttp.ClientTimeout(
                    total=25
                ),
                allow_redirects=True,
                headers={
                    "Accept": (
                        "text/html,"
                        "application/xhtml+xml"
                    ),
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(Macintosh; Intel Mac OS X) "
                        "AppleWebKit/537.36 "
                        "(KHTML, like Gecko) "
                        "Chrome/151.0 Safari/537.36"
                    ),
                },
            ) as response:

                if response.status != 200:
                    return article

                content_type = (
                    response.headers.get(
                        "Content-Type",
                        "",
                    ).lower()
                )

                if "html" not in content_type:
                    return article

                html = await response.text(
                    errors="ignore"
                )

                full_text = (
                    self.extract_article_text(
                        html
                    )
                )

                if full_text:
                    article["full_text"] = (
                        full_text
                    )

                final_url = normalize_url(
                    str(response.url)
                )

                if final_url:
                    article["url"] = final_url

                publisher = (
                    self.publisher_from_url(
                        article["url"]
                    )
                )

                if publisher:
                    article["source"] = publisher

        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
        ):
            pass

        return article

    async def enrich_articles(
        self,
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        semaphore = asyncio.Semaphore(
            self.article_concurrency
        )

        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(
                total=30
            ),
            headers={
                "User-Agent": (
                    "ai-engineer-demo/1.0"
                )
            },
        ) as session:

            async def worker(
                article: dict[str, Any],
            ) -> dict[str, Any]:

                async with semaphore:
                    return await self.fetch_article(
                        session,
                        article,
                    )

            results = await asyncio.gather(
                *[
                    worker(article)
                    for article in articles
                ],
                return_exceptions=True,
            )

        enriched = []

        for original, result in zip(
            articles,
            results,
        ):

            if isinstance(
                result,
                Exception,
            ):
                enriched.append(
                    original
                )
            else:
                enriched.append(
                    result
                )

        return enriched

    # =========================================================
    # DEDUPLICATION
    # =========================================================

    @staticmethod
    def deduplicate(
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        unique = {}

        for article in articles:

            url = normalize_url(
                article.get(
                    "url",
                    "",
                )
            )

            if not url:
                continue

            existing = unique.get(
                url
            )

            if existing is None:
                unique[url] = article
                continue

            current_length = len(
                article.get(
                    "full_text",
                    "",
                )
            )

            existing_length = len(
                existing.get(
                    "full_text",
                    "",
                )
            )

            if current_length > existing_length:
                unique[url] = article

        return list(
            unique.values()
        )

    # =========================================================
    # ENTITY CONVERSION
    # =========================================================

    @staticmethod
    def to_entity(
        article: dict[str, Any],
    ) -> NewsEntity:

        data = NewsData(
            title=article["title"],
            source=article["source"],
            url=article["url"],
            published_at=article["published_at"],
        )

        return NewsEntity(
            content=data
        )

    # =========================================================
    # MAIN PIPELINE
    # =========================================================

    async def run(
        self,
    ) -> list[NewsEntity]:

        connector = aiohttp.TCPConnector(
            limit=self.concurrency
        )

        timeout = aiohttp.ClientTimeout(
            total=30
        )

        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                "User-Agent":
                    "ai-engineer-demo/1.0"
            },
        ) as session:

            tasks = [
                self.fetch_feed(
                    session,
                    source_name,
                    feed_url,
                )
                for source_name, feed_url
                in self.sources.items()
            ]

            results = await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        articles = []

        print("\nFeed status:")

        for result in results:

            if isinstance(
                result,
                Exception,
            ):
                print(
                    f"ERROR: {result}"
                )
                continue

            source_name, xml_data = result

            parsed = self.parse_feed(
                source_name,
                xml_data,
            )

            recent = self.filter_recent(
                parsed,
                hours=24,
            )

            ai_recent = [
                article
                for article in recent
                if self.is_ai_related(
                    article
                )
            ]

            print(
                f"{source_name}: "
                f"{len(parsed)} parsed, "
                f"{len(recent)} within 24h, "
                f"{len(ai_recent)} AI-related"
            )

            articles.extend(
                ai_recent
            )

        print(
            f"\nAI articles before "
            f"deduplication: {len(articles)}"
        )

        articles = self.deduplicate(
            articles
        )

        print(
            f"After URL deduplication: "
            f"{len(articles)}"
        )

        print(
            "\nResolving publisher URLs "
            "and extracting full text..."
        )

        articles = await self.enrich_articles(
            articles
        )

        # Re-deduplicate after redirects.
        articles = self.deduplicate(
            articles
        )

        # If a Google News URL could not be resolved,
        # keep it only if there is no better publisher URL.
        with_full_text = sum(
            bool(
                article.get(
                    "full_text"
                )
            )
            for article in articles
        )

        publisher_urls = sum(
            not self.is_google_news_url(
                article.get(
                    "url",
                    "",
                )
            )
            for article in articles
        )

        print(
            f"Full-text extracted: "
            f"{with_full_text}/{len(articles)}"
        )

        print(
            f"Publisher URLs resolved: "
            f"{publisher_urls}/{len(articles)}"
        )

        # Final AI relevance check with full text.
        articles = [
            article
            for article in articles
            if self.is_ai_related(
                article
            )
        ]

        articles = self.deduplicate(
            articles
        )

        return [
            self.to_entity(article)
            for article in articles
        ]

    async def run_and_save(
        self,
        output_path: str = (
            "data/processed/news.json"
        ),
    ) -> list[NewsEntity]:

        entities = await self.run()

        payload = [
            entity.model_dump(
                mode="json"
            )
            for entity in entities
        ]

        save_json(
            payload,
            output_path,
        )

        print()
        print(
            f"Collected {len(entities)} "
            "AI news articles from the last 24 hours."
        )

        print(
            f"Saved to: {output_path}"
        )

        publisher_counts = {}

        for entity in entities:

            source = entity.content.source

            publisher_counts[source] = (
                publisher_counts.get(
                    source,
                    0,
                )
                + 1
            )

        print(
            "\nActual publisher summary:"
        )

        for source, count in sorted(
            publisher_counts.items()
        ):
            print(
                f"{source}: {count} articles"
            )

        print(
            f"\nDistinct publishers: "
            f"{len(publisher_counts)}"
        )

        print(
            "\nSample articles:"
        )

        for entity in entities[:5]:

            print(
                f"Title: "
                f"{entity.content.title}"
            )

            print(
                f"Source: "
                f"{entity.content.source}"
            )

            print(
                f"Published: "
                f"{entity.content.published_at}"
            )

            print(
                f"URL: "
                f"{entity.content.url}"
            )

            print(
                "-" * 70
            )

        return entities


async def main() -> None:

    crawler = NewsCrawler()

    await crawler.run_and_save()


if __name__ == "__main__":
    asyncio.run(main())