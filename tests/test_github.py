from src.crawlers.github import GitHubEnricher


def test_github_enricher():
    enricher = GitHubEnricher()

    assert enricher._normalize_title(
        "Hello, World! AI"
    ) == "hello world ai"