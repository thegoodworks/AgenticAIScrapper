from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import List, Optional
from pydantic import BaseModel
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.scrapers.arxiv_scraper import ArxivScraper
from src.agents.search_agent import SearchAgent
from src.models.paper import Paper

app = FastAPI(title="arXiv Agent Scraper API", version="1.0.0")

scraper = ArxivScraper(use_cache=True, cache_ttl=3600)
papers_cache = []

class ScrapeRequest(BaseModel):
    category: str = "cs.AI"
    max_papers: int = 100
    recent: bool = False

class SearchRequest(BaseModel):
    query: str
    search_type: str = "keyword"
    max_results: int = 10

@app.get("/")
def root():
    """Root endpoint returning API information"""
    return {"message": "arXiv Agent Scraper API", "version": "1.0.0"}

@app.post("/scrape")
def scrape_papers(request: ScrapeRequest):
    """
    Scrape papers from arXiv by category.
    
    - **category**: arXiv category (e.g., cs.AI, cs.LG, cs.CV)
    - **max_papers**: Maximum number of papers to scrape
    - **recent**: If true, scrape recent papers; otherwise scrape new papers
    """
    global papers_cache
    try:
        if request.recent:
            papers = scraper.scrape_recent_papers(request.category, request.max_papers)
        else:
            papers = scraper.scrape_new_papers(request.category)
        
        papers_cache = papers
        return {"count": len(papers), "papers": [p.to_dict() for p in papers]}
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
