from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import List, Optional
from pydantic import BaseModel
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

from src.scrapers.arxiv_scraper import ArxivScraper
from src.agents.search_agent import SearchAgent
from src.agents.selection_agent import SelectionAgent
from src.models.paper import Paper

app = FastAPI(title="arXiv Agent Scraper API", version="1.0.0")

scraper = ArxivScraper(use_cache=True, cache_ttl=3600)
papers_cache = []

class ScrapeRequest(BaseModel):
    categories: List[str] = ["cs.AI"]
    recent: bool = False

class SearchRequest(BaseModel):
    query: str
    search_type: str = "keyword"
    max_results: int = 10


class SelectRequest(BaseModel):
    top_k: int = 10
    max_papers: int = 50
    model: Optional[str] = None
    api_key: Optional[str] = None

@app.get("/")
def root():
    """Root endpoint returning API information"""
    return {"message": "arXiv Agent Scraper API", "version": "1.0.0"}

@app.post("/scrape")
def scrape_papers(request: ScrapeRequest):
    """
    Scrape papers from arXiv by categories.
    
    - **categories**: List of arXiv categories (e.g., ["cs.AI", "cs.LG", "cs.CV"])
    - **recent**: If true, scrape recent papers; otherwise scrape new papers (default: False)
    """
    global papers_cache
    try:
        all_papers = []
        for category in request.categories:
            if request.recent:
                papers = scraper.scrape_recent_papers(category)
            else:
                papers = scraper.scrape_new_papers(category)
            all_papers.extend(papers)
        
        papers_cache = all_papers
        return {"count": len(all_papers), "papers": [p.to_dict() for p in all_papers]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search")
def search_papers(request: SearchRequest):
    """
    Search scraped papers using various search types.
    
    - **query**: Search query string
    - **search_type**: Type of search (keyword, author, subject, ranked)
    - **max_results**: Maximum number of results to return
    """
    if not papers_cache:
        raise HTTPException(status_code=400, detail="No papers loaded. Run /scrape first")
    
    agent = SearchAgent(papers_cache)
    
    try:
        if request.search_type == "author":
            results = agent.search_by_author(request.query)
        elif request.search_type == "subject":
            results = agent.search_by_subject(request.query)
        elif request.search_type == "ranked":
            scored = agent.search_with_ranking(request.query, request.max_results)
            results = [p for p, _ in scored]
        else:
            results = agent.search_by_keyword(request.query)
        
        return {"count": len(results), "papers": [p.to_dict() for p in results[:request.max_results]]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stats")
def get_stats():
    """
    Get statistics about the currently loaded papers.
    
    Returns total papers, unique authors, subjects, keywords, and year range.
    """
    if not papers_cache:
        raise HTTPException(status_code=400, detail="No papers loaded")
    
    agent = SearchAgent(papers_cache)
    return agent.get_statistics()

@app.get("/papers")
def get_papers(limit: int = Query(10, ge=1, le=100)):
    """
    List currently loaded papers.

    - **limit**: Number of papers to return (1-100)
    """
    return {"count": len(papers_cache), "papers": [p.to_dict() for p in papers_cache[:limit]]}


@app.post("/select")
def select_papers(request: SelectRequest):
    """
    Select top papers using LLM-based analysis.

    Uses OpenRouter API to analyze papers and select the most impactful ones
    based on criteria: Novelty, Efficiency, Utility, and Tangibility.

    - **top_k**: Number of papers to select (default: 10)
    - **model**: LLM model to use (optional, uses default if not specified)
    - **api_key**: OpenRouter API key (optional, uses env var if not specified)

    Requires OPENROUTER_API_KEY environment variable or api_key in request.
    """
    if not papers_cache:
        raise HTTPException(status_code=400, detail="No papers loaded. Run /scrape first")

    try:
        agent = SelectionAgent(
            api_key=request.api_key,
            model=request.model,
            top_k=request.top_k,
            max_papers=request.max_papers
        )

        result = agent.select_papers(papers_cache)

        return {
            "count": len(result.selected_papers),
            "total_input_papers": result.total_input_papers,
            "model_used": result.model_used,
            "selection_criteria": result.selection_criteria,
            "selected_papers": [
                {
                    "rank": s.rank,
                    "headline": s.headline,
                    "justification": s.justification,
                    "criteria_met": s.criteria_met,
                    "paper": s.paper.to_dict()
                }
                for s in result.selected_papers
            ]
        }

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Configuration error: {str(e)}. Set OPENROUTER_API_KEY env var or pass api_key."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
