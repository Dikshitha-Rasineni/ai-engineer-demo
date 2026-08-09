import re


def normalize_url(url: str) -> str:
    """
    Convert Markdown-style URLs to plain URLs.

    Example:
    [https://example.com](https://example.com)
    ->
    https://example.com
    """

    if not url:
        return url

    url = str(url).strip()

    # If this is a Markdown link, extract the URL inside it.
    markdown_match = re.search(
        r"\]\((https?://[^)]+)\)",
        url,
    )

    if markdown_match:
        return markdown_match.group(1)

    # Otherwise, return the original URL.
    return url
