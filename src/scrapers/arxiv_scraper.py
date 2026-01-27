"""
ArXiv Scraper Module
Handles web scraping of arXiv papers with caching support
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Optional, Dict
import time
from datetime import datetime
import logging

from ..models.paper import Paper
from ..storage.cache import Cache
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ArxivScraper:
    """Web scraper for arXiv papers with intelligent caching"""
    
    def __init__(
        self, 
        base_url: str = "https://arxiv.org",
        use_cache: bool = True,
        cache_ttl: int = 3600,
        rate_limit: float = 1.0
    ):
        """
        Initialize ArXiv scraper
        
        Args:
            base_url: Base URL for arXiv
            use_cache: Whether to use caching
            cache_ttl: Cache time-to-live in seconds
            rate_limit: Minimum seconds between requests
        """
        self.base_url = base_url
        self.rate_limit = rate_limit
        self.last_request_time = 0
        
        # Setup session with headers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                         '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive',
        })
        
        # Initialize cache
        self.use_cache = use_cache
        if use_cache:
            self.cache = Cache(cache_dir="data/cache", ttl=cache_ttl)
            logger.info(f"Cache enabled with TTL of {cache_ttl}s")
        else:
            self.cache = None
            logger.info("Cache disabled")
    
    def _rate_limit_wait(self):
        """Ensure rate limiting between requests"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit:
            wait_time = self.rate_limit - elapsed
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            time.sleep(wait_time)
        self.last_request_time = time.time()
    
    def _make_request(self, url: str) -> Optional[requests.Response]:
        """Make HTTP request with error handling and rate limiting"""
        self._rate_limit_wait()
        
        try:
            logger.info(f"Fetching URL: {url}")
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return response
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error {e.response.status_code}: {url}")
            return None
        except requests.exceptions.Timeout:
            logger.error(f"Timeout error: {url}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            return None
    
    def scrape_new_papers(
        self, 
        category: str = "cs.AI", 
        force_refresh: bool = False
    ) -> List[Paper]:
        """
        Scrape new papers from arXiv for a given category
        
        Args:
            category: arXiv category (e.g., 'cs.AI', 'cs.LG')
            force_refresh: Bypass cache and fetch fresh data
            
        Returns:
            List of Paper objects
        """
        # Generate cache key
        date_str = datetime.now().strftime('%Y-%m-%d')
        cache_key = f"papers_{category}_new_{date_str}"
        
        # Try cache first (unless force refresh)
        if self.cache and not force_refresh:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Loaded {len(cached_data)} papers from cache")
                return cached_data
        
        # Fetch from web
        url = f"{self.base_url}/list/{category}/new"
        response = self._make_request(url)
        
        if not response:
            logger.error("Failed to fetch papers")
            return []
        
        # Parse papers
        papers = self._parse_paper_list(response.text, category)
        logger.info(f"Scraped {len(papers)} papers from {category}")
        
        # Cache the results
        if self.cache:
            self.cache.set(cache_key, papers)
            logger.debug(f"Cached papers with key: {cache_key}")
        
        return papers
    
    def scrape_recent_papers(
        self,
        category: str = "cs.AI",
        max_papers: int = 100
    ) -> List[Paper]:
        """
        Scrape recent papers from arXiv
        
        Args:
            category: arXiv category
            max_papers: Maximum number of papers to fetch
            
        Returns:
            List of Paper objects
        """
        cache_key = f"papers_{category}_recent_{max_papers}"
        
        if self.cache:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Loaded {len(cached_data)} recent papers from cache")
                return cached_data
        
        url = f"{self.base_url}/list/{category}/recent"
        response = self._make_request(url)
        
        if not response:
            return []
        
        papers = self._parse_paper_list(response.text, category)
        papers = papers[:max_papers]  # Limit results
        
        if self.cache:
            self.cache.set(cache_key, papers)
        
        return papers
    
    def get_paper_details(
        self, 
        arxiv_id: str,
        fetch_abstract: bool = True
    ) -> Optional[Paper]:
        """
        Get detailed information for a specific paper
        
        Args:
            arxiv_id: arXiv paper ID (e.g., '2512.09931')
            fetch_abstract: Whether to fetch full abstract
            
        Returns:
            Paper object with full details or None
        """
        cache_key = f"paper_details_{arxiv_id}"
        
        if self.cache:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Loaded paper {arxiv_id} from cache")
                return cached_data
        
        url = f"{self.base_url}/abs/{arxiv_id}"
        response = self._make_request(url)
        
        if not response:
            return None
        
        paper = self._parse_paper_details(response.text)
        
        if self.cache and paper:
            self.cache.set(cache_key, paper)
        
        return paper
    
    def get_paper_abstract(self, arxiv_id: str) -> Optional[str]:
        """
        Get just the abstract for a paper
        
        Args:
            arxiv_id: arXiv paper ID
            
        Returns:
            Abstract text or None
        """
        cache_key = f"abstract_{arxiv_id}"
        
        if self.cache:
            cached_abstract = self.cache.get(cache_key)
            if cached_abstract:
                return cached_abstract
        
        url = f"{self.base_url}/abs/{arxiv_id}"
        response = self._make_request(url)
        
        if not response:
            return None
        
        soup = BeautifulSoup(response.content, 'html.parser')
        abstract_block = soup.find('blockquote', class_='abstract')
        
        if abstract_block:
            abstract = abstract_block.text.replace('Abstract:', '').strip()
            if self.cache:
                self.cache.set(cache_key, abstract)
            return abstract
        
        return None
    
    def _parse_paper_list(self, html: str, category: str) -> List[Paper]:
        """Parse paper list HTML and extract paper information"""
        soup = BeautifulSoup(html, 'html.parser')
        papers = []
        
        # Find all paper entries (dd elements)
        paper_items = soup.find_all('dd')
        
        for item in paper_items:
            try:
                paper = self._parse_single_paper(item, category)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning(f"Error parsing paper: {e}")
                continue
        
        return papers
    
    def _parse_single_paper(self, item, category: str) -> Optional[Paper]:
        """Parse a single paper entry from the list"""
        # Get the corresponding dt element for links
        dt_element = item.find_previous_sibling('dt')
        if not dt_element:
            return None
        
        # Extract arXiv ID
        arxiv_link = dt_element.find('a', title='Abstract')
        if not arxiv_link:
            return None
        arxiv_id = arxiv_link['href'].replace('/abs/', '')
        
        # Extract title
        title_div = item.find('div', class_='list-title')
        title = title_div.text.replace('Title:', '').strip() if title_div else "Unknown"
        
        # Extract authors
        authors_div = item.find('div', class_='list-authors')
        authors = []
        if authors_div:
            author_links = authors_div.find_all('a')
            authors = [a.text.strip() for a in author_links]
        
        # Extract subjects
        subjects_div = item.find('div', class_='list-subjects')
        subjects = []
        if subjects_div:
            subjects_text = subjects_div.text.replace('Subjects:', '').strip()
            subjects = [s.strip() for s in subjects_text.split(';')]
        
        # Extract comments
        comments_div = item.find('div', class_='list-comments')
        comments = comments_div.text.replace('Comments:', '').strip() if comments_div else None
        
        # Construct URLs
        pdf_url = f"{self.base_url}/pdf/{arxiv_id}"
        abs_url = f"{self.base_url}/abs/{arxiv_id}"
        html_url = f"https://arxiv.org/html/{arxiv_id}"
        
        return Paper(
            arxiv_id=arxiv_id,
            title=title,
            authors=authors,
            abstract="",  # Not available in list view
            subjects=subjects,
            comments=comments,
            pdf_url=pdf_url,
            abs_url=abs_url,
            html_url=html_url,
            category=category,
            published_date=datetime.now(),  # Approximate
            updated_date=datetime.now()
        )
    
    def _parse_paper_details(self, html: str) -> Optional[Paper]:
        """Parse detailed paper page"""
        soup = BeautifulSoup(html, 'html.parser')
        
        try:
            # Extract arXiv ID
            arxiv_id_elem = soup.find('a', href=lambda x: x and '/abs/' in x)
            arxiv_id = arxiv_id_elem['href'].replace('/abs/', '') if arxiv_id_elem else None
            
            # Extract title
            title_elem = soup.find('h1', class_='title')
            title = title_elem.text.replace('Title:', '').strip() if title_elem else "Unknown"
            
            # Extract authors
            authors_elem = soup.find('div', class_='authors')
            authors = []
            if authors_elem:
                author_links = authors_elem.find_all('a')
                authors = [a.text.strip() for a in author_links]
            
            # Extract abstract
            abstract_elem = soup.find('blockquote', class_='abstract')
            abstract = abstract_elem.text.replace('Abstract:', '').strip() if abstract_elem else ""
            
            # Extract subjects
            subjects_elem = soup.find('span', class_='primary-subject')
            subjects = [subjects_elem.text.strip()] if subjects_elem else []
            
            # Extract comments
            comments_elem = soup.find('td', class_='tablecell comments')
            comments = comments_elem.text.strip() if comments_elem else None
            
            # Construct URLs
            pdf_url = f"{self.base_url}/pdf/{arxiv_id}"
            abs_url = f"{self.base_url}/abs/{arxiv_id}"
            html_url = f"https://arxiv.org/html/{arxiv_id}"
            
            return Paper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                subjects=subjects,
                comments=comments,
                pdf_url=pdf_url,
                abs_url=abs_url,
                html_url=html_url,
                category="",
                published_date=datetime.now(),
                updated_date=datetime.now()
            )
        except Exception as e:
            logger.error(f"Error parsing paper details: {e}")
            return None
    
    def search_papers(
        self,
        query: str,
        max_results: int = 50,
        sort_by: str = "relevance"
    ) -> List[Paper]:
        """
        Search arXiv papers
        
        Args:
            query: Search query
            max_results: Maximum results to return
            sort_by: Sort order ('relevance', 'lastUpdatedDate', 'submittedDate')
            
        Returns:
            List of matching papers
        """
        cache_key = f"search_{query}_{max_results}_{sort_by}"
        
        if self.cache:
            cached_data = self.cache.get(cache_key)
            if cached_data:
                logger.info(f"Loaded search results from cache")
                return cached_data
        
        # Use arXiv API for search
        api_url = "http://export.arxiv.org/api/query"
        params = {
            'search_query': f'all:{query}',
            'start': 0,
            'max_results': max_results,
            'sortBy': sort_by,
            'sortOrder': 'descending'
        }
        
        response = self._make_request(api_url + '?' + '&'.join(f"{k}={v}" for k, v in params.items()))
        
        if not response:
            return []
        
        # Parse API response (XML format)
        papers = self._parse_api_response(response.text)
        
        if self.cache:
            self.cache.set(cache_key, papers)
        
        return papers
    
    def _parse_api_response(self, xml: str) -> List[Paper]:
        """Parse arXiv API XML response"""
        soup = BeautifulSoup(xml, 'xml')
        papers = []
        
        for entry in soup.find_all('entry'):
            try:
                arxiv_id = entry.id.text.split('/abs/')[-1]
                title = entry.title.text.strip()
                abstract = entry.summary.text.strip()
                
                authors = [author.find('name').text for author in entry.find_all('author')]
                
                # Extract categories
                subjects = [cat.get('term') for cat in entry.find_all('category')]
                
                published = entry.published.text
                updated = entry.updated.text
                
                paper = Paper(
                    arxiv_id=arxiv_id,
                    title=title,
                    authors=authors,
                    abstract=abstract,
                    subjects=subjects,
                    comments=None,
                    pdf_url=f"{self.base_url}/pdf/{arxiv_id}",
                    abs_url=f"{self.base_url}/abs/{arxiv_id}",
                    html_url=f"https://arxiv.org/html/{arxiv_id}",
                    category=subjects[0] if subjects else "",
                    published_date=datetime.fromisoformat(published.replace('Z', '+00:00')),
                    updated_date=datetime.fromisoformat(updated.replace('Z', '+00:00'))
                )
                papers.append(paper)
            except Exception as e:
                logger.warning(f"Error parsing API entry: {e}")
                continue
        
        return papers
    
    def get_cache_stats(self) -> Dict:
        """Get cache statistics"""
        if not self.cache:
            return {'cache_enabled': False}
        
        stats = self.cache.get_stats()
        stats['cache_enabled'] = True
        return stats
    
    def clear_cache(self):
        """Clear all cached data"""
        if self.cache:
            self.cache.clear()
            logger.info("Cache cleared")
        else:
            logger.warning("Cache not enabled")