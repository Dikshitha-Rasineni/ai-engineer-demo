import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup


AIFOXX_URL = (
    "https://raw.githubusercontent.com/"
    "withkarann/aifoxx/main/src/data/tools.json"
)

FUTUREPEDIA_BASE = "https://www.futurepedia.io"

FUTUREPEDIA_CATEGORY_URLS = [
    "/ai-tools/customer-service-and-support",
    "/ai-tools/productivity",
    "/ai-tools/marketing",
    "/ai-tools/design",
    "/ai-tools/video",
    "/ai-tools/audio",
    "/ai-tools/business",
    "/ai-tools/text-generators",
    "/ai-tools/image",
    "/ai-tools/code",
]

SOURCE_AIFOXX = "AIFOXX"
SOURCE_FUTUREPEDIA = "Futurepedia"

OUTPUT_PATH = Path(
    "data/processed/products.json"
)

MIN_PRODUCTS = 1000
TIMEOUT_SECONDS = 60


class ProductsCrawler:
    """
    Crawl AI product/tool directories and normalize the results
    into the project's canonical PRODUCT record structure.

    Primary source:
        AIFOXX open-source AI tools dataset.

    Secondary source:
        Futurepedia AI tools directory.

    The crawler:
        - fetches real source data
        - normalizes product names
        - normalizes pricing models
        - preserves source URLs
        - deduplicates products
        - refuses to silently fabricate records
    """

    def __init__(
        self,
        output_path: str | Path = OUTPUT_PATH,
        min_products: int = MIN_PRODUCTS,
    ):
        self.output_path = Path(
            output_path
        )
        self.min_products = min_products

    # ---------------------------------------------------------
    # NORMALIZATION
    # ---------------------------------------------------------

    @staticmethod
    def normalize_name(
        value: Any,
    ) -> str:
        """
        Normalize a product name for storage and deduplication.
        """

        if value is None:
            return ""

        value = str(value).strip()

        value = re.sub(
            r"\s+",
            " ",
            value,
        )

        return value

    @staticmethod
    def normalize_pricing(
        value: Any,
    ) -> str:
        """
        Normalize upstream pricing labels into the project's
        PricingModel values.

        Allowed:
            FREE
            FREEMIUM
            PAID
            ENTERPRISE
        """

        if value is None:
            return "PAID"

        text = str(value).strip().lower()

        if text in {
            "free",
            "free to use",
            "free forever",
            "open source",
            "opensource",
            "open-source",
        }:
            return "FREE"

        if text in {
            "freemium",
            "free + paid",
            "free and paid",
            "free trial",
            "free trial available",
            "trial",
        }:
            return "FREEMIUM"

        if any(
            term in text
            for term in (
                "enterprise",
                "contact for pricing",
                "custom pricing",
            )
        ):
            return "ENTERPRISE"

        if any(
            term in text
            for term in (
                "paid",
                "subscription",
                "premium",
                "pro",
            )
        ):
            return "PAID"

        return "PAID"

    @staticmethod
    def normalize_url(
        value: Any,
        fallback: str,
    ) -> str:
        """
        Return a valid-looking absolute HTTP(S) URL.
        """

        if isinstance(
            value,
            str,
        ):
            value = value.strip()

            if value.startswith(
                (
                    "https://",
                    "http://",
                )
            ):
                return value

        return fallback

    # ---------------------------------------------------------
    # AIFOXX
    # ---------------------------------------------------------

    @staticmethod
    def parse_aifoxx_record(
        item: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Convert one AIFOXX tool into a canonical product record.
        """

        if not isinstance(
            item,
            dict,
        ):
            return None

        product_name = (
            ProductsCrawler.normalize_name(
                item.get("name")
            )
        )

        if not product_name:
            return None

        url = ProductsCrawler.normalize_url(
            item.get("url"),
            "https://aifoxx.com/",
        )

        pricing = ProductsCrawler.normalize_pricing(
            item.get("pricing")
        )

        return {
            "schemaVersion": "1.0",
            "recordType": "PRODUCT",
            "source": {
                "name": SOURCE_AIFOXX,
                "url": url,
            },
            "content": {
                # Kept for compatibility with the
                # existing ProductData schema.
                "startupName": product_name,

                # Correct semantic field for this dataset.
                "productName": None,

                "pricingModel": pricing,
            },
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        }

    async def fetch_aifoxx(
        self,
        session: aiohttp.ClientSession,
    ) -> list[dict[str, Any]]:
        """
        Fetch the public AIFOXX tools.json dataset.
        """

        timeout = aiohttp.ClientTimeout(
            total=TIMEOUT_SECONDS
        )

        async with session.get(
            AIFOXX_URL,
            timeout=timeout,
            headers={
                "Accept": "application/json",
                "User-Agent": (
                    "ai-engineer-demo/"
                    "product-crawler"
                ),
            },
        ) as response:

            if response.status != 200:
                raise RuntimeError(
                    "AIFOXX returned HTTP "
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
                "AIFOXX response must be a JSON list"
            )

        return data

    # ---------------------------------------------------------
    # FUTUREPEDIA
    # ---------------------------------------------------------

    @staticmethod
    def extract_futurepedia_products(
        html: str,
        page_url: str,
    ) -> list[dict[str, Any]]:
        """
        Extract product cards from a Futurepedia category page.

        Futurepedia's rendered HTML contains:
            product name
            pricing label
            product description
            product page URL
            category information
        """

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        results: list[dict[str, Any]] = []

        # Futurepedia uses links to individual tool pages.
        # We identify likely tool links and inspect their
        # surrounding card text.
        seen_urls: set[str] = set()

        for anchor in soup.find_all(
            "a",
            href=True,
        ):

            href = str(
                anchor.get(
                    "href"
                )
            )

            if not href:
                continue

            absolute_url = urljoin(
                FUTUREPEDIA_BASE,
                href,
            )

            # Tool detail pages normally use /tool/ or /ai-tools/
            # style URLs. Keep only Futurepedia links.
            if not absolute_url.startswith(
                FUTUREPEDIA_BASE
            ):
                continue

            text = anchor.get_text(
                " ",
                strip=True,
            )

            if not text:
                continue

            # Ignore navigation/category links.
            lowered = absolute_url.lower()

            if any(
                part in lowered
                for part in (
                    "/category/",
                    "/resources/",
                    "/newsletter/",
                    "/login",
                    "/submit",
                    "/about",
                )
            ):
                continue

            # The tool link should be reasonably specific.
            if absolute_url in seen_urls:
                continue

            if len(text) > 150:
                continue

            parent = anchor.parent

            if parent is None:
                continue

            card_text = parent.get_text(
                " ",
                strip=True,
            )

            # Walk upward slightly to capture the complete
            # pricing/card information.
            current = parent

            for _ in range(3):

                current_text = current.get_text(
                    " ",
                    strip=True,
                )

                if len(current_text) > len(
                    card_text
                ):
                    card_text = current_text

                current = current.parent

                if current is None:
                    break

            pricing = (
                ProductsCrawler
                .pricing_from_text(card_text)
            )

            # Only accept cards where a recognizable pricing
            # label is present. This greatly reduces navigation
            # false positives.
            if pricing is None:
                continue

            seen_urls.add(
                absolute_url
            )

            results.append(
                {
                    "name": ProductsCrawler.normalize_name(
                        text
                    ),
                    "url": absolute_url,
                    "pricing": pricing,
                }
            )

        return results

    @staticmethod
    def pricing_from_text(
        text: str,
    ) -> str | None:
        """
        Detect a Futurepedia pricing label.
        """

        lowered = str(text).lower()

        if "contact for pricing" in lowered:
            return "ENTERPRISE"

        if "freemium" in lowered:
            return "FREEMIUM"

        if "free trial" in lowered:
            return "FREEMIUM"

        # Avoid interpreting arbitrary occurrences of
        # "free" in descriptions as a pricing model.
        if re.search(
            r"\bfree\b",
            lowered,
        ):
            return "FREE"

        if re.search(
            r"\bpaid\b",
            lowered,
        ):
            return "PAID"

        return None

    @staticmethod
    def futurepedia_to_record(
        item: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Convert a Futurepedia item into a canonical record.
        """

        name = ProductsCrawler.normalize_name(
            item.get("name")
        )

        if not name:
            return None

        url = ProductsCrawler.normalize_url(
            item.get("url"),
            FUTUREPEDIA_BASE,
        )

        pricing = ProductsCrawler.normalize_pricing(
            item.get("pricing")
        )

        return {
            "schemaVersion": "1.0",
            "recordType": "PRODUCT",
            "source": {
                "name": SOURCE_FUTUREPEDIA,
                "url": url,
            },
            "content": {
                # Compatibility with ProductData.
                "startupName": name,

                # Correct semantic product identity.
                "productName": name,

                "pricingModel": pricing,
            },
            "collectedAt": datetime.now(
                timezone.utc
            ).isoformat(),
        }

    async def fetch_futurepedia_page(
        self,
        session: aiohttp.ClientSession,
        path: str,
    ) -> list[dict[str, Any]]:
        """
        Fetch and parse one Futurepedia category page.
        """

        url = urljoin(
            FUTUREPEDIA_BASE,
            path,
        )

        timeout = aiohttp.ClientTimeout(
            total=TIMEOUT_SECONDS
        )

        try:

            async with session.get(
                url,
                timeout=timeout,
                headers={
                    "Accept": "text/html",
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(Macintosh; Intel Mac OS X)"
                    ),
                },
            ) as response:

                if response.status != 200:
                    print(
                        f"Futurepedia HTTP "
                        f"{response.status}: {url}"
                    )
                    return []

                html = await response.text()

        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
        ) as exc:

            print(
                f"Futurepedia fetch failed: "
                f"{url} ({exc})"
            )

            return []

        return (
            self.extract_futurepedia_products(
                html,
                url,
            )
        )

    # ---------------------------------------------------------
    # DEDUPLICATION
    # ---------------------------------------------------------

    @staticmethod
    def deduplicate(
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Deduplicate by normalized product name.

        Prefer AIFOXX when both sources contain the same
        product because its source data is structured and
        explicitly source-backed.
        """

        unique: dict[
            str,
            dict[str, Any],
        ] = {}

        source_priority = {
            SOURCE_AIFOXX: 0,
            SOURCE_FUTUREPEDIA: 1,
        }

        for record in records:

            content = record.get(
                "content",
                {},
            )

            name = (
                content.get(
                    "productName"
                )
                or content.get(
                    "startupName"
                )
                or ""
            )

            key = re.sub(
                r"\s+",
                " ",
                str(name).strip().lower(),
            )

            if not key:
                continue

            existing = unique.get(
                key
            )

            if existing is None:
                unique[key] = record
                continue

            existing_source = (
                existing
                .get("source", {})
                .get("name")
            )

            current_source = (
                record
                .get("source", {})
                .get("name")
            )

            if (
                source_priority.get(
                    current_source,
                    99,
                )
                < source_priority.get(
                    existing_source,
                    99,
                )
            ):
                unique[key] = record

        return list(
            unique.values()
        )

    # ---------------------------------------------------------
    # CRAWL
    # ---------------------------------------------------------

    async def crawl(
        self,
    ) -> list[dict[str, Any]]:
        """
        Execute the complete product crawl.
        """

        print(
            "Fetching AI products..."
        )

        connector = aiohttp.TCPConnector(
            limit=10
        )

        async with aiohttp.ClientSession(
            connector=connector
        ) as session:

            # Primary structured dataset.
            try:
                aifoxx_data = (
                    await self.fetch_aifoxx(
                        session
                    )
                )

            except Exception as exc:

                print(
                    "AIFOXX fetch failed: "
                    f"{exc}"
                )

                aifoxx_data = []

            print(
                f"AIFOXX records fetched: "
                f"{len(aifoxx_data)}"
            )

            records: list[
                dict[str, Any]
            ] = []

            for item in aifoxx_data:

                record = (
                    self.parse_aifoxx_record(
                        item
                    )
                )

                if record is not None:
                    records.append(
                        record
                    )

            print(
                "AIFOXX normalized: "
                f"{len(records)}"
            )

            # Secondary source.
            tasks = [
                self.fetch_futurepedia_page(
                    session,
                    path,
                )
                for path in (
                    FUTUREPEDIA_CATEGORY_URLS
                )
            ]

            futurepedia_pages = (
                await asyncio.gather(
                    *tasks,
                    return_exceptions=True,
                )
            )

        futurepedia_items: list[
            dict[str, Any]
        ] = []

        for result in futurepedia_pages:

            if isinstance(
                result,
                Exception,
            ):
                print(
                    "Futurepedia page failed: "
                    f"{result}"
                )
                continue

            futurepedia_items.extend(
                result
            )

        print(
            "Futurepedia products discovered: "
            f"{len(futurepedia_items)}"
        )

        for item in futurepedia_items:

            record = (
                self.futurepedia_to_record(
                    item
                )
            )

            if record is not None:
                records.append(
                    record
                )

        print(
            f"Total before deduplication: "
            f"{len(records)}"
        )

        records = self.deduplicate(
            records
        )

        print(
            f"After deduplication: "
            f"{len(records)}"
        )

        if len(records) < self.min_products:
            raise RuntimeError(
                "Product crawl produced only "
                f"{len(records)} unique products. "
                f"Required at least "
                f"{self.min_products}. "
                "No synthetic records were created."
            )

        return records

    # ---------------------------------------------------------
    # SAVE
    # ---------------------------------------------------------

    def save(
        self,
        records: list[dict[str, Any]],
    ) -> None:
        """
        Save product records as JSON.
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
            f"Saved {len(records)} products to "
            f"{self.output_path}"
        )

    async def run(
        self,
    ) -> list[dict[str, Any]]:
        """
        Crawl and save products.
        """

        records = await self.crawl()

        self.save(
            records
        )

        return records


async def main() -> None:
    crawler = ProductsCrawler()

    records = await crawler.run()

    print()
    print(
        "Sample products:"
    )

    for record in records[:10]:

        content = record[
            "content"
        ]

        print(
            f"Product: "
            f"{content.get('productName')}"
        )

        print(
            f"Pricing: "
            f"{content.get('pricingModel')}"
        )

        print(
            f"Source: "
            f"{record['source']['name']}"
        )

        print(
            f"URL: "
            f"{record['source']['url']}"
        )

        print(
            "-" * 60
        )


if __name__ == "__main__":
    asyncio.run(main())