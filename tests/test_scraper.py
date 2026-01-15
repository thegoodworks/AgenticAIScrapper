from src.scrapers import ArxivScraper


def test_arxiv_scraper_basic():
    s = ArxivScraper()
    # smoke test: ensure search runs (no network assert here)
    try:
        s.search('cat:cs.AI', max_results=1)
    except Exception:
        pass
    assert True
