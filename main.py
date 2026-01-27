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
import time

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.scrapers.arxiv_scraper import ArxivScraper
from src.agents.search_agent import SearchAgent
from src.agents.selection_agent import SelectionAgent, SelectionResult
from src.agents.headline_agent import HeadlineAgent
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
    
    # Fetch abstracts if requested
    if args.fetch_abstracts:
        print(f"\n📝 Fetching abstracts for {len(papers)} papers...")
        papers = fetch_abstracts_for_papers(scraper, papers, args.max_abstracts)
    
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
        print(papers[0].get_summary(max_length=300))
    
    return papers


def fetch_abstracts_for_papers(scraper: ArxivScraper, papers: List[Paper], max_count: int = None) -> List[Paper]:
    """
    Fetch abstracts for papers that don't have them
    
    Args:
        scraper: ArxivScraper instance
        papers: List of papers
        max_count: Maximum number of abstracts to fetch (None = all)
        
    Returns:
        Papers with abstracts filled in
    """
    papers_to_fetch = [p for p in papers if not p.abstract or p.abstract == ""]
    
    if max_count:
        papers_to_fetch = papers_to_fetch[:max_count]
    
    total = len(papers_to_fetch)
    
    for i, paper in enumerate(papers_to_fetch, 1):
        try:
            print(f"  [{i}/{total}] Fetching abstract for {paper.arxiv_id}...", end='\r')
            abstract = scraper.get_paper_abstract(paper.arxiv_id)
            if abstract:
                paper.abstract = abstract
            time.sleep(0.5)  # Be nice to the server
        except Exception as e:
            print(f"\n  ⚠️  Error fetching abstract for {paper.arxiv_id}: {e}")
            continue
    
    print(f"\n✅ Fetched {total} abstracts")
    return papers


def view_command(args):
    """Execute view command to display paper details with abstract"""
    # Load papers
    if args.input:
        with open(args.input, 'r', encoding='utf-8') as f:
            data = json.load(f)
            papers = [Paper.from_dict(d) for d in data]
    else:
        print("❌ Error: --input required")
        return
    
    # Initialize agent for searching
    agent = SearchAgent(papers)
    
    # Find the paper
    if args.id:
        paper = agent.get_by_id(args.id)
        if not paper:
            print(f"❌ Paper {args.id} not found")
            return
    elif args.index is not None:
        if 0 <= args.index < len(papers):
            paper = papers[args.index]
        else:
            print(f"❌ Index {args.index} out of range (0-{len(papers)-1})")
            return
    else:
        print("❌ Error: Specify --id or --index")
        return
    
    # Fetch abstract if not available
    if not paper.abstract or paper.abstract == "":
        print("📝 Fetching abstract...")
        scraper = ArxivScraper(use_cache=not args.no_cache)
        abstract = scraper.get_paper_abstract(paper.arxiv_id)
        if abstract:
            paper.abstract = abstract
    
    # Display paper details
    print("\n" + "="*80)
    print(f"📄 {paper.title}")
    print("="*80)
    
    print(f"\n👥 Authors: {', '.join(paper.authors)}")
    print(f"🆔 arXiv ID: {paper.arxiv_id}")
    print(f"📚 Subjects: {', '.join(paper.subjects)}")
    
    if paper.comments:
        print(f"💬 Comments: {paper.comments}")
    
    if paper.year:
        print(f"📅 Year: {paper.year}")
    
    print(f"\n📝 Abstract:")
    print("-"*80)
    print(paper.abstract if paper.abstract else "No abstract available")
    print("-"*80)
    
    print(f"\n🔗 Links:")
    print(f"  PDF: {paper.pdf_url}")
    print(f"  Abstract: {paper.abs_url}")
    if paper.html_url:
        print(f"  HTML: {paper.html_url}")
    
    if args.citation:
        print(f"\n📖 Citation ({args.citation}):")
        print(paper.get_citation(args.citation))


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
        
        if not args.quiet:
            for i, (paper, score) in enumerate(scored_results, 1):
                print(f"\n{i}. [Score: {score}] {paper.title}")
                print(f"   Authors: {', '.join(paper.authors[:3])}")
                print(f"   ID: {paper.arxiv_id}")
                
                if args.show_abstracts and paper.abstract:
                    preview = paper.abstract[:200] + "..." if len(paper.abstract) > 200 else paper.abstract
                    print(f"   Abstract: {preview}")
    
    else:
        results = agent.search_by_keyword(args.query)
        print(f"📚 Found {len(results)} papers matching '{args.query}'")
    
    # Display results
    if results and not args.quiet and not args.ranked:
        display_count = min(len(results), args.max_results)
        for i, paper in enumerate(results[:display_count], 1):
            print(f"\n{i}. {paper.title}")
            print(f"   Authors: {', '.join(paper.authors[:3])}")
            print(f"   ID: {paper.arxiv_id}")
            
            if args.show_abstracts and paper.abstract:
                preview = paper.abstract[:200] + "..." if len(paper.abstract) > 200 else paper.abstract
                print(f"   Abstract: {preview}")
        
        if len(results) > display_count:
            print(f"\n... and {len(results) - display_count} more results")
    
    # Fetch abstracts if requested
    if args.fetch_abstracts and results:
        print(f"\n📝 Fetching abstracts...")
        scraper = ArxivScraper(use_cache=not args.no_cache)
        results = fetch_abstracts_for_papers(scraper, results, args.max_abstracts)
    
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
            print(f"   ID: {paper.arxiv_id}")
    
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
    
    # Count papers with abstracts
    with_abstracts = sum(1 for p in papers if p.abstract and p.abstract.strip())
    print(f"  Papers with abstracts: {with_abstracts}/{len(papers)} ({with_abstracts/len(papers)*100:.1f}%)")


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


def select_command(args):
    """Execute select command - use LLM to select top papers"""
    # Load papers
    if not args.input:
        print("❌ Error: --input required for select command")
        return

    print(f"📂 Loading papers from {args.input}...")
    with open(args.input, 'r', encoding='utf-8') as f:
        data = json.load(f)
        papers = [Paper.from_dict(d) for d in data]

    print(f"🤖 Selecting top {args.top_k} papers using LLM...")
    print(f"   Model: {args.model or 'default'}")

    try:
        # Initialize selection agent
        agent = SelectionAgent(
            api_key=args.api_key,
            model=args.model,
            top_k=args.top_k
        )

        # Run selection
        result = agent.select_papers(papers)

        print(f"\n✅ Selected {len(result.selected_papers)} papers\n")

        # Display results
        if not args.quiet:
            print("=" * 80)
            print("🏆 TOP SELECTED PAPERS")
            print("=" * 80)

            for selected in result.selected_papers:
                print(f"\n#{selected.rank}: {selected.paper.title}")
                print(f"   📰 Headline: {selected.headline}")
                print(f"   💡 Why: {selected.justification}")
                if selected.criteria_met:
                    print(f"   ✓ Criteria: {', '.join(selected.criteria_met)}")
                print(f"   🔗 arXiv: {selected.paper.arxiv_id}")
                print("-" * 80)

        # Save results
        if args.output:
            result.save_to_file(args.output)
            print(f"\n💾 Saved selection results to {args.output}")

        # Save just the selected papers as a regular papers JSON
        if args.output_papers:
            selected_papers = [s.paper for s in result.selected_papers]
            with open(args.output_papers, 'w', encoding='utf-8') as f:
                json.dump(
                    [p.to_dict() for p in selected_papers],
                    f,
                    indent=2,
                    ensure_ascii=False
                )
            print(f"💾 Saved selected papers to {args.output_papers}")

        return result

    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        print("   Set OPENROUTER_API_KEY environment variable or use --api-key")
        return None
    except Exception as e:
        print(f"❌ Selection failed: {e}")
        import traceback
        traceback.print_exc()
        return None


def headlines_command(args):
    """Execute headlines command - generate headlines and stories for selected papers"""
    # Load selection results
    if not args.input:
        print("❌ Error: --input required for headlines command")
        return

    print(f"📂 Loading selection results from {args.input}...")
    try:
        selection_result = SelectionResult.load_from_file(args.input)
    except Exception as e:
        print(f"❌ Error loading selection results: {e}")
        print("   Make sure the input file is a selection result JSON (from 'select' command)")
        return

    print(f"📰 Generating headlines for {len(selection_result.selected_papers)} papers...")
    print(f"   Model: {args.model or 'google/gemma-3-27b-it:free'}")

    try:
        # Initialize headline agent
        agent = HeadlineAgent(
            api_key=args.api_key,
            model=args.model
        )

        # Generate headlines
        result = agent.generate_headlines(selection_result)

        print(f"\n✅ Generated {len(result.headlines)} headlines\n")

        # Display results
        if not args.quiet:
            print("=" * 80)
            print("📰 HEADLINES AND STORIES")
            print("=" * 80)

            for i, headline in enumerate(result.headlines, 1):
                print(f"\n{i}. {headline.title}")
                print(f"   📰 Headline: {headline.headline}")
                print(f"   📖 Story: {headline.story[:300]}..." if len(headline.story) > 300 else f"   📖 Story: {headline.story}")
                print(f"   🔗 Link: {headline.paper_link}")
                print("-" * 80)

        # Save results
        if args.output:
            result.save_to_file(args.output)
            print(f"\n💾 Saved headline results to {args.output}")

        return result

    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        print("   Set OPENROUTER_API_KEY environment variable or use --api-key")
        return None
    except Exception as e:
        print(f"❌ Headline generation failed: {e}")
        import traceback
        traceback.print_exc()
        return None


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
    scrape_parser.add_argument('--fetch-abstracts', action='store_true', help='Fetch full abstracts for all papers')
    scrape_parser.add_argument('--max-abstracts', type=int, help='Max number of abstracts to fetch')
    scrape_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')
    
    # View command (NEW!)
    view_parser = subparsers.add_parser('view', help='View detailed paper information with abstract')
    view_parser.add_argument('--input', '-i', required=True, help='Input JSON file with papers')
    view_parser.add_argument('--id', help='ArXiv ID of paper to view')
    view_parser.add_argument('--index', type=int, help='Index of paper in list (0-based)')
    view_parser.add_argument('--citation', choices=['apa', 'mla', 'chicago'], help='Show citation in specified format')
    view_parser.add_argument('--no-cache', action='store_true', help='Disable caching')
    
    # Search command
    search_parser = subparsers.add_parser('search', help='Search papers')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--input', '-i', help='Input JSON file with papers')
    search_parser.add_argument('--author', action='store_true', help='Search by author')
    search_parser.add_argument('--subject', action='store_true', help='Search by subject')
    search_parser.add_argument('--ranked', action='store_true', help='Ranked search by relevance')
    search_parser.add_argument('--max-results', '-m', type=int, default=10, help='Max results to show')
    search_parser.add_argument('--show-abstracts', action='store_true', help='Show abstract previews in results')
    search_parser.add_argument('--fetch-abstracts', action='store_true', help='Fetch full abstracts for results')
    search_parser.add_argument('--max-abstracts', type=int, help='Max abstracts to fetch')
    search_parser.add_argument('--output', '-o', help='Output JSON file for results')
    search_parser.add_argument('--no-cache', action='store_true', help='Disable caching')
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

    # Select command (LLM-based paper selection)
    select_parser = subparsers.add_parser('select', help='Select top papers using LLM')
    select_parser.add_argument('--input', '-i', required=True, help='Input JSON file with papers')
    select_parser.add_argument('--output', '-o', help='Output JSON file for full selection results')
    select_parser.add_argument('--output-papers', help='Output JSON file for just the selected papers')
    select_parser.add_argument('--top-k', '-k', type=int, default=10, help='Number of papers to select (default: 10)')
    select_parser.add_argument('--api-key', help='OpenRouter API key (or set OPENROUTER_API_KEY env var)')
    select_parser.add_argument('--model', help='LLM model to use (default: liquid/lfm-2.5-1.2b-thinking:free)')
    select_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')

    # Headlines command (generate headlines and stories)
    headlines_parser = subparsers.add_parser('headlines', help='Generate headlines and stories for selected papers')
    headlines_parser.add_argument('--input', '-i', required=True, help='Input JSON file with selection results (from select command)')
    headlines_parser.add_argument('--output', '-o', help='Output JSON file for headline results')
    headlines_parser.add_argument('--api-key', help='OpenRouter API key (or set OPENROUTER_API_KEY env var)')
    headlines_parser.add_argument('--model', help='LLM model to use (default: google/gemma-3-27b-it:free)')
    headlines_parser.add_argument('--quiet', '-q', action='store_true', help='Suppress output')

    # Parse arguments
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Execute command
    try:
        if args.command == 'scrape':
            scrape_command(args)
        elif args.command == 'view':
            view_command(args)
        elif args.command == 'search':
            search_command(args)
        elif args.command == 'filter':
            filter_command(args)
        elif args.command == 'stats':
            stats_command(args)
        elif args.command == 'cache':
            cache_command(args)
        elif args.command == 'select':
            select_command(args)
        elif args.command == 'headlines':
            headlines_command(args)

    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()