"""
Search Agent Module
Intelligent search and filtering agent for papers
"""

from typing import List, Dict, Optional, Callable, Set
from collections import defaultdict
import re
from datetime import datetime

from ..models.paper import Paper
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SearchAgent:
    """
    AI Agent for intelligent paper search and filtering
    
    Features:
    - Multi-field search (title, abstract, authors)
    - Boolean operators (AND, OR, NOT)
    - Fuzzy matching
    - Advanced filtering
    - Relevance ranking
    """
    
    def __init__(self, papers: List[Paper]):
        """
        Initialize search agent
        
        Args:
            papers: List of papers to search through
        """
        self.papers = papers
        self.index = self._build_index()
        logger.info(f"SearchAgent initialized with {len(papers)} papers")
    
    def _build_index(self) -> Dict:
        """
        Build searchable indices for fast lookup
        
        Returns:
            Dictionary of indices
        """
        index = {
            'by_author': defaultdict(list),
            'by_keyword': defaultdict(list),
            'by_subject': defaultdict(list),
            'by_year': defaultdict(list),
            'by_id': {}
        }
        
        for paper in self.papers:
            # Index by arXiv ID
            index['by_id'][paper.arxiv_id] = paper
            
            # Index by authors
            for author in paper.authors:
                author_normalized = author.lower().strip()
                index['by_author'][author_normalized].append(paper)
            
            # Index by keywords in title and abstract
            text = f"{paper.title} {paper.abstract}".lower()
            keywords = self._extract_keywords(text)
            for keyword in keywords:
                if len(keyword) > 3:  # Skip very short words
                    index['by_keyword'][keyword].append(paper)
            
            # Index by subjects
            for subject in paper.subjects:
                subject_normalized = subject.lower().strip()
                index['by_subject'][subject_normalized].append(paper)
            
            # Index by year
            if paper.year:
                index['by_year'][paper.year].append(paper)
        
        logger.debug(f"Built index with {len(index['by_keyword'])} keywords")
        return index
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords from text"""
        # Simple word tokenization
        words = re.findall(r'\b\w+\b', text.lower())
        
        # Remove common stopwords
        stopwords = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
            'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
            'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that',
            'these', 'those', 'we', 'our', 'they', 'their'
        }
        
        return [w for w in words if w not in stopwords]
    
    def search_by_keyword(
        self,
        keyword: str,
        fields: List[str] = ['title', 'abstract']
    ) -> List[Paper]:
        """
        Search papers by keyword
        
        Args:
            keyword: Search keyword
            fields: Fields to search in
            
        Returns:
            List of matching papers
        """
        keyword_lower = keyword.lower()
        results = []
        
        for paper in self.papers:
            match = False
            
            if 'title' in fields and keyword_lower in paper.title.lower():
                match = True
            if 'abstract' in fields and keyword_lower in paper.abstract.lower():
                match = True
            if 'authors' in fields:
                if any(keyword_lower in author.lower() for author in paper.authors):
                    match = True
            
            if match:
                results.append(paper)
        
        logger.info(f"Keyword search '{keyword}' found {len(results)} papers")
        return results
    
    def search_by_author(self, author_name: str, exact: bool = False) -> List[Paper]:
        """
        Search papers by author name
        
        Args:
            author_name: Author name to search for
            exact: Whether to require exact match
            
        Returns:
            List of papers by author
        """
        author_lower = author_name.lower().strip()
        results = []
        
        if exact:
            # Exact match
            results = self.index['by_author'].get(author_lower, [])
        else:
            # Partial match
            for indexed_author, papers in self.index['by_author'].items():
                if author_lower in indexed_author or indexed_author in author_lower:
                    results.extend(papers)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_results = []
        for paper in results:
            if paper.arxiv_id not in seen:
                seen.add(paper.arxiv_id)
                unique_results.append(paper)
        
        logger.info(f"Author search '{author_name}' found {len(unique_results)} papers")
        return unique_results
    
    def search_by_subject(self, subject: str) -> List[Paper]:
        """
        Search papers by subject category
        
        Args:
            subject: Subject to search for (e.g., 'cs.AI')
            
        Returns:
            List of papers in subject
        """
        subject_lower = subject.lower()
        results = []
        
        for subj_key, papers in self.index['by_subject'].items():
            if subject_lower in subj_key:
                results.extend(papers)
        
        # Remove duplicates
        results = list(set(results))
        
        logger.info(f"Subject search '{subject}' found {len(results)} papers")
        return results
    
    def advanced_search(
        self,
        query: str,
        boolean: str = "AND"
    ) -> List[Paper]:
        """
        Advanced search with multiple keywords and boolean logic
        
        Args:
            query: Search query (e.g., "machine learning")
            boolean: Boolean operator ('AND' or 'OR')
            
        Returns:
            List of matching papers
        """
        keywords = query.lower().split()
        
        if boolean.upper() == "AND":
            # All keywords must match
            results = self.papers
            for keyword in keywords:
                results = [p for p in results if p.has_keyword(keyword)]
        else:  # OR
            # Any keyword matches
            results_set = set()
            for keyword in keywords:
                results_set.update(self.search_by_keyword(keyword))
            results = list(results_set)
        
        logger.info(f"Advanced search '{query}' ({boolean}) found {len(results)} papers")
        return results
    
    def filter_papers(
        self,
        min_authors: Optional[int] = None,
        max_authors: Optional[int] = None,
        year: Optional[int] = None,
        year_range: Optional[tuple] = None,
        has_comments: Optional[bool] = None,
        subjects: Optional[List[str]] = None,
        keywords_any: Optional[List[str]] = None,
        keywords_all: Optional[List[str]] = None,
        author_filter: Optional[str] = None
    ) -> List[Paper]:
        """
        Filter papers based on multiple criteria
        
        Args:
            min_authors: Minimum number of authors
            max_authors: Maximum number of authors
            year: Specific year
            year_range: Tuple of (min_year, max_year)
            has_comments: Whether paper has comments
            subjects: List of subjects to include
            keywords_any: Papers must have at least one of these keywords
            keywords_all: Papers must have all of these keywords
            author_filter: Filter by author name
            
        Returns:
            Filtered list of papers
        """
        filtered = self.papers.copy()
        
        # Filter by author count
        if min_authors is not None:
            filtered = [p for p in filtered if len(p.authors) >= min_authors]
        
        if max_authors is not None:
            filtered = [p for p in filtered if len(p.authors) <= max_authors]
        
        # Filter by year
        if year is not None:
            filtered = [p for p in filtered if p.year == year]
        
        if year_range is not None:
            min_year, max_year = year_range
            filtered = [p for p in filtered if p.year and min_year <= p.year <= max_year]
        
        # Filter by comments
        if has_comments is not None:
            if has_comments:
                filtered = [p for p in filtered if p.comments is not None]
            else:
                filtered = [p for p in filtered if p.comments is None]
        
        # Filter by subjects
        if subjects:
            subjects_lower = [s.lower() for s in subjects]
            filtered = [
                p for p in filtered
                if any(s.lower() in subj.lower() for s in subjects_lower for subj in p.subjects)
            ]
        
        # Filter by keywords (any)
        if keywords_any:
            filtered = [
                p for p in filtered
                if any(p.has_keyword(kw) for kw in keywords_any)
            ]
        
        # Filter by keywords (all)
        if keywords_all:
            filtered = [
                p for p in filtered
                if all(p.has_keyword(kw) for kw in keywords_all)
            ]
        
        # Filter by author
        if author_filter:
            filtered = [p for p in filtered if p.has_author(author_filter)]
        
        logger.info(f"Filtered {len(self.papers)} papers down to {len(filtered)}")
        return filtered
    
    def search_with_ranking(
        self,
        query: str,
        top_k: int = 10
    ) -> List[tuple]:
        """
        Search with relevance ranking
        
        Args:
            query: Search query
            top_k: Number of top results to return
            
        Returns:
            List of (paper, score) tuples
        """
        keywords = query.lower().split()
        scored_papers = []
        
        for paper in self.papers:
            score = 0
            text = f"{paper.title} {paper.abstract}".lower()
            
            # Score based on keyword frequency
            for keyword in keywords:
                # Title matches worth more
                title_matches = paper.title.lower().count(keyword)
                score += title_matches * 3
                
                # Abstract matches
                abstract_matches = paper.abstract.lower().count(keyword)
                score += abstract_matches
            
            # Boost score if keyword in subjects
            for subject in paper.subjects:
                for keyword in keywords:
                    if keyword in subject.lower():
                        score += 2
            
            if score > 0:
                scored_papers.append((paper, score))
        
        # Sort by score descending
        scored_papers.sort(key=lambda x: x[1], reverse=True)
        
        # Return top-k
        results = scored_papers[:top_k]
        
        logger.info(f"Ranked search '{query}' returned {len(results)} papers")
        return results
    
    def find_similar_papers(
        self,
        paper: Paper,
        top_k: int = 5,
        method: str = 'keyword'
    ) -> List[Paper]:
        """
        Find papers similar to a given paper
        
        Args:
            paper: Reference paper
            top_k: Number of similar papers to return
            method: Similarity method ('keyword', 'author', 'subject')
            
        Returns:
            List of similar papers
        """
        if method == 'keyword':
            # Find papers with similar keywords
            paper_keywords = set(self._extract_keywords(
                f"{paper.title} {paper.abstract}"
            ))
            
            scored = []
            for other_paper in self.papers:
                if other_paper.arxiv_id == paper.arxiv_id:
                    continue
                
                other_keywords = set(self._extract_keywords(
                    f"{other_paper.title} {other_paper.abstract}"
                ))
                
                # Jaccard similarity
                intersection = len(paper_keywords & other_keywords)
                union = len(paper_keywords | other_keywords)
                
                if union > 0:
                    similarity = intersection / union
                    scored.append((other_paper, similarity))
            
            scored.sort(key=lambda x: x[1], reverse=True)
            return [p for p, _ in scored[:top_k]]
        
        elif method == 'author':
            # Find papers by same authors
            paper_authors = set(a.lower() for a in paper.authors)
            results = []
            
            for other_paper in self.papers:
                if other_paper.arxiv_id == paper.arxiv_id:
                    continue
                
                other_authors = set(a.lower() for a in other_paper.authors)
                if paper_authors & other_authors:  # Common authors
                    results.append(other_paper)
                
                if len(results) >= top_k:
                    break
            
            return results
        
        elif method == 'subject':
            # Find papers in same subjects
            results = []
            for subject in paper.subjects:
                subject_papers = self.search_by_subject(subject)
                results.extend(subject_papers)
            
            # Remove original paper and duplicates
            results = [p for p in results if p.arxiv_id != paper.arxiv_id]
            results = list(dict.fromkeys(results))  # Remove duplicates preserving order
            
            return results[:top_k]
        
        return []
    
    def get_by_id(self, arxiv_id: str) -> Optional[Paper]:
        """
        Get paper by arXiv ID
        
        Args:
            arxiv_id: arXiv paper ID
            
        Returns:
            Paper object or None
        """
        return self.index['by_id'].get(arxiv_id)
    
    def get_statistics(self) -> Dict:
        """
        Get search statistics
        
        Returns:
            Dictionary with statistics
        """
        return {
            'total_papers': len(self.papers),
            'unique_authors': len(self.index['by_author']),
            'unique_subjects': len(self.index['by_subject']),
            'unique_keywords': len(self.index['by_keyword']),
            'year_range': self._get_year_range(),
            'avg_authors_per_paper': sum(len(p.authors) for p in self.papers) / len(self.papers) if self.papers else 0
        }
    
    def _get_year_range(self) -> tuple:
        """Get range of years in paper collection"""
        years = [p.year for p in self.papers if p.year]
        if years:
            return (min(years), max(years))
        return (None, None)
    
    def __repr__(self) -> str:
        """String representation"""
        return f"SearchAgent(papers={len(self.papers)}, indexed_keywords={len(self.index['by_keyword'])})"


# Example usage
if __name__ == "__main__":
    from ..models.paper import Paper
    
    # Create sample papers
    papers = [
        Paper(
            arxiv_id="2512.09931",
            title="Machine Learning for Natural Language Processing",
            authors=["John Doe", "Jane Smith"],
            abstract="This paper explores machine learning techniques for NLP tasks...",
            subjects=["cs.AI", "cs.CL"],
            category="cs.AI"
        ),
        Paper(
            arxiv_id="2512.09932",
            title="Deep Learning in Computer Vision",
            authors=["Jane Smith", "Bob Johnson"],
            abstract="We present novel deep learning approaches for vision tasks...",
            subjects=["cs.CV", "cs.AI"],
            category="cs.CV"
        )
    ]
    
    # Initialize agent
    agent = SearchAgent(papers)
    
    # Test searches
    print("Search by keyword 'learning':")
    results = agent.search_by_keyword("learning")
    print(f"Found {len(results)} papers\n")
    
    print("Search by author 'Jane Smith':")
    results = agent.search_by_author("Jane Smith")
    print(f"Found {len(results)} papers\n")
    
    print("Statistics:")
    print(agent.get_statistics())