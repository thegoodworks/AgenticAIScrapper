from src.scrapers import ArxivScraper


def main():
    s = ArxivScraper()
    results = s.search('cat:cs.AI', max_results=5)
    print(f'Fetched {len(results)} results')

if __name__ == '__main__':
    main()
