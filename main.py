#!/usr/bin/env python3
"""
Main CLI Application for arXiv Agent Scraper
Command-line interface for scraping and searching arXiv papers
"""

import argparse
import sys
import json
from pathlib import Path
from typing import List

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.scrapers.arxiv_scraper import ArxivScraper
from src.agents.search_agent import SearchAgent
from src.models.paper import Paper
from src.storage.cache import Cache


def scrape_command(args):
    """Execute scrape command"""
    print(f"🔍 Scraping {args.category} papers...")
    
    scraper = ArxivScraper(
        use_cache=not args.no_cache,
        cache_ttl=args.cache_ttl
    )
    
    if args.recent:
        papers = scraper.scrape_recent_papers(
            category=args.category,
            max_papers=args.max_papers
        )
    else:
        papers = scraper.scrape_new_papers(
            category=args.category,
            force_refresh=args.force_refresh
        )
    
    print(f"✅ Scraped {len(papers)} papers")
    
    # Save to file if specified
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(
                [p.to_dict() for p in papers],
                f,
                indent=2,
                ensure_ascii=False
            )
        print(f"💾 Saved to {args.output}")
    
    # Display sample
    if papers and not args.quiet:
        print(f"\n📄 Sample paper:")
        print(papers[0].get_summary())
    
    return papers


def search_command(args, papers: List[Paper] = None):
    """Execute search command"""
    # Load papers if not provided
    if papers is None:
        if args.input:
            print(f"📂 Loading papers from {args.input}...")
            with open(args.input, 'r', encoding='utf-8') as f:
                data = json.load(f)
                papers = [Paper.from_dict(d) for d in data]
        else:
            print("❌ Error: No papers provided. Use --input or run scrape first.")
            return
    
    print(f"🔎 Searching {len(papers)} papers...")
    
    # Initialize agent
    agent = SearchAgent(papers)
    
    # Execute search based on type
    if args.author:
        results = agent.search_by_author(args.query)
        print(f"📚 Found {len(results)} papers by author '{args.query}'")
    
    elif args.subject:
        results = agent.search_by_subject(args.query)
        print(f"📚 Found {len(results)} papers in subject '{args.query}'")
    
    elif args.ranked:
        scored_results = agent.search_with_ranking(args.query, top_k=args.max_results)
        results = [p for p, _ in scored_results]
        print(f"📚 Top {len(results)} ranked results for '{args.query}':")
        for i, (paper, score) in enumerate(scored_results, 1):
            print(f"\n{i}. [Score: {score}] {paper.title}")
            print(f"   Authors: {', '.join(paper.authors[:3])}")
    
    else:
        results = agent.search_by_keyword(args.query)
        print(f"📚 Found {len(results)} papers matching '{args.query}'")
    
    # Display results
    if results and not args.quiet and not args.ranked:
        for i, paper in enumerate(results[:args.max_results], 1):
            print(f"\n{i}. {paper.title}")
            print(f"   Authors: {', '.join(paper.authors[:3])}")
            print(f"   arXiv: {paper.arxiv_id}")
    
    # Save results if specified
    if args.output and results:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(
                [p.to_dict() for p in results],
                f,
                indent=2,
                ensure_ascii=False
            )
        print(f"\n💾 Saved {len(results)} results to {args.output}")
    
    return results


def filter_command(args):
    """Execute filter command"""
    # Load papers
    if not args.input:
        print("❌ Error: --input required for filter command")
        return
    
    print(f"📂 Loading papers from {args.input}...")
    with open(args.input, 'r', encoding='utf-8') as f:
        data = json.load(f)
        papers = [Paper.from_dict(d) for d in data]
    
    print(f"🔧 Filtering {len(papers)} papers...")
    
    # Initialize agent
    agent = SearchAgent(papers)
    
    # Build filter criteria
    criteria = {}
    
    if args.min_authors:
        criteria['min_authors'] = args.min_authors
    if args.max_authors:
        criteria['max_authors'] = args.max_authors
    if args.year:
        criteria['year'] = args.year
    if args.has_comments:
        criteria['has_comments'] = True
    if args.keywords:
        criteria['keywords_all'] = args.keywords.split(',')
    if args.author:
        criteria['author_filter'] = args.author
    
    # Apply filters
    results = agent.filter_papers(**criteria)
    
    print(f"✅ Filtered to {len(results)} papers")
    
    # Display results
    if results and not args.quiet:
        for i, paper in enumerate(results[:10], 1):
            print(f"\n{i}. {paper.title}")
            print(f"   Authors: {len(paper.authors)} - {', '.join(paper.authors[:2])}")
    
    # Save results
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(
                [p.to_dict() for p in results],
                f,
                indent=2,
                ensure_ascii=False
            )
        print(f"\n💾 Saved to {args.output}")
    
    return results


def stats_command(args):
    """Execute stats command"""
    # Load papers
    if args.input:
        with open(args.input, 'r', encoding='utf-8') as f:
            data = json.load(f)
            papers = [Paper.from_dict(d) for d in data]
    else:
        print("❌ Error: --input required for stats command")
        return
    
    # Initialize agent
    agent = SearchAgent(papers)
    stats = agent.get_statistics()
    
    print("\n📊 Statistics:")
    print(f"  Total papers: {stats['total_papers']}")
    print(f"  Unique authors: {stats['unique_authors']}")
    print(f"  Unique subjects: {stats['unique_subjects']}")
    print(f"  Unique keywords: {stats['unique_keywords']}")
    print(f"  Avg authors/paper: {stats['avg_authors_per_paper']:.1f}")
    
    year_range = stats['year_range']
    if year_range[0]:
        print(f"  Year range: {year_range[0]} - {year_range[1]}")


def cache_command(args):
    """Execute cache command"""
    cache = Cache()
    
    if args.clear:
        count = cache.clear()
        print(f"🗑️  Cleared {count} cache files")
    
    elif args.clear_expired:
        count = cache.clear_expired()
        print(f"🗑️  Cleared {count} expired cache files")
    
    else:
        stats = cache.get_stats()
        print("\n💾 Cache Statistics:")
        print(f"  Total files: {stats['total_files']}")
        print(f"  Total size: {stats['total_size_mb']:.2f} MB")
        print(f"  Max size: {stats['max_size_mb']} MB")
        print(f"  TTL: {stats['ttl_seconds']} seconds")
        print(f"  Cache dir: {stats['cache_dir']}")
        
        if stats['oldest_entry']:
            print(f"  Oldest entry: {stats['oldest_entry']}")
        if stats['newest_entry']:
            print(f"  Newest entry: {stats['newest_entry']}")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="🤖 Agentic AI arXiv Scraper - Intelligent paper search and analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Scrape command
    scrape_parser = subparsers.add_parser('scrape', help='Scrape papers from arXiv')
    scrape_parser.add_argument('--category', '-c', default='cs.AI', help='arXiv category (default: cs.AI)')
    scrape_parser.add_argument('--recent', action='store_true', help='Scrape recent papers instead of new')
    scrape_parser.add_argument('--max-papers', '-m', type=int, default=100, help='Max papers to scrape')
    scrape_parser.add_argument('--output', '-o', help='Output JSON file')
    scrape_parser.add_argument('--no-cache', action='store_true', help='Disable caching')
    scrape_parser.add_argument('--force-refresh', action='store_true', help='Force refresh cache')
    scrape_parser.add_argument('--cache-ttl', type=int, default=3600, help='Cache TTL in seconds')
    scrape_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')
    
    # Search command
    search_parser = subparsers.add_parser('search', help='Search papers')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--input', '-i', help='Input JSON file with papers')
    search_parser.add_argument('--author', action='store_true', help='Search by author')
    search_parser.add_argument('--subject', action='store_true', help='Search by subject')
    search_parser.add_argument('--ranked', action='store_true', help='Ranked search by relevance')
    search_parser.add_argument('--max-results', '-m', type=int, default=10, help='Max results to show')
    search_parser.add_argument('--output', '-o', help='Output JSON file for results')
    search_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')
    
    # Filter command
    filter_parser = subparsers.add_parser('filter', help='Filter papers')
    filter_parser.add_argument('--input', '-i', required=True, help='Input JSON file')
    filter_parser.add_argument('--min-authors', type=int, help='Minimum number of authors')
    filter_parser.add_argument('--max-authors', type=int, help='Maximum number of authors')
    filter_parser.add_argument('--year', type=int, help='Filter by year')
    filter_parser.add_argument('--has-comments', action='store_true', help='Only papers with comments')
    filter_parser.add_argument('--keywords', help='Comma-separated keywords (all must match)')
    filter_parser.add_argument('--author', help='Filter by author name')
    filter_parser.add_argument('--output', '-o', help='Output JSON file')
    filter_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')
    
    # Stats command
    stats_parser = subparsers.add_parser('stats', help='Show statistics')
    stats_parser.add_argument('--input', '-i', required=True, help='Input JSON file')
    
    # Cache command
    cache_parser = subparsers.add_parser('cache', help='Manage cache')
    cache_parser.add_argument('--clear', action='store_true', help='Clear all cache')
    cache_parser.add_argument('--clear-expired', action='store_true', help='Clear expired cache only')
    
    # Parse arguments
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Execute command
    try:
        if args.command == 'scrape':
            scrape_command(args)
        elif args.command == 'search':
            search_command(args)
        elif args.command == 'filter':
            filter_command(args)
        elif args.command == 'stats':
            stats_command(args)
        elif args.command == 'cache':
            cache_command(args)
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()