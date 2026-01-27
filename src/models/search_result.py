"""
Search Result Model
Wraps Paper objects with search metadata and relevance information
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
import json

from .paper import Paper


@dataclass
class MatchHighlight:
    """Represents a text match highlight"""
    field: str  # 'title', 'abstract', 'authors'
    text: str  # The matched text snippet
    start: int  # Start position of match
    end: int    # End position of match
    keyword: str  # The keyword that matched
    
    def to_dict(self) -> Dict:
        return {
            'field': self.field,
            'text': self.text,
            'start': self.start,
            'end': self.end,
            'keyword': self.keyword
        }


@dataclass
class SearchResult:
    """
    Wraps a Paper with search-specific metadata
    
    This is useful for:
    - Displaying search results with relevance scores
    - Highlighting matched text
    - Tracking search history
    - Building recommendation systems
    """
    
    paper: Paper
    score: float
    rank: int
    
    # Search context
    query: str = ""
    search_date: datetime = field(default_factory=datetime.now)
    
    # Match details
    highlights: List[MatchHighlight] = field(default_factory=list)
    matched_fields: List[str] = field(default_factory=list)
    
    # Additional scoring breakdown
    title_score: float = 0.0
    abstract_score: float = 0.0
    author_score: float = 0.0
    subject_score: float = 0.0
    
    # Metadata
    search_method: str = "keyword"  # 'keyword', 'semantic', 'author', 'subject'
    
    def __post_init__(self):
        """Validate after initialization"""
        if self.score < 0:
            self.score = 0.0
        if self.rank < 0:
            self.rank = 0
    
    @property
    def relevance_percentage(self) -> float:
        """Get score as percentage (0-100)"""
        # Normalize score to 0-100 range
        # Assuming max score is around 50 for typical searches
        max_expected_score = 50
        return min(100, (self.score / max_expected_score) * 100)
    
    @property
    def match_count(self) -> int:
        """Total number of matches"""
        return len(self.highlights)
    
    @property
    def unique_matched_keywords(self) -> List[str]:
        """Get unique keywords that matched"""
        return list(set(h.keyword for h in self.highlights))
    
    def get_snippet(self, field: str = 'abstract', max_length: int = 200) -> str:
        """
        Get a snippet of text with match context
        
        Args:
            field: Field to get snippet from
            max_length: Maximum length of snippet
            
        Returns:
            Text snippet with ... for truncation
        """
        if field == 'title':
            text = self.paper.title
        elif field == 'abstract':
            text = self.paper.abstract
        else:
            return ""
        
        # If we have highlights for this field, use them
        field_highlights = [h for h in self.highlights if h.field == field]
        
        if field_highlights:
            # Get text around first highlight
            highlight = field_highlights[0]
            start = max(0, highlight.start - 50)
            end = min(len(text), highlight.end + 150)
            
            snippet = text[start:end]
            
            if start > 0:
                snippet = "..." + snippet
            if end < len(text):
                snippet = snippet + "..."
            
            return snippet
        else:
            # No highlights, just return beginning
            snippet = text[:max_length]
            if len(text) > max_length:
                snippet += "..."
            return snippet
    
    def add_highlight(
        self,
        field: str,
        keyword: str,
        position: int,
        context_length: int = 50
    ):
        """
        Add a match highlight
        
        Args:
            field: Field where match was found
            keyword: The matched keyword
            position: Position in text where match starts
            context_length: Length of context to include
        """
        if field == 'title':
            text = self.paper.title
        elif field == 'abstract':
            text = self.paper.abstract
        else:
            return
        
        start = max(0, position - context_length)
        end = min(len(text), position + len(keyword) + context_length)
        
        highlight = MatchHighlight(
            field=field,
            text=text[start:end],
            start=position,
            end=position + len(keyword),
            keyword=keyword
        )
        
        self.highlights.append(highlight)
        
        if field not in self.matched_fields:
            self.matched_fields.append(field)
    
    def get_formatted_result(self, include_abstract: bool = True) -> str:
        """
        Get formatted string representation for display
        
        Args:
            include_abstract: Whether to include abstract snippet
            
        Returns:
            Formatted result string
        """
        output = []
        
        # Rank and score
        output.append(f"#{self.rank} [Score: {self.score:.2f} / {self.relevance_percentage:.1f}%]")
        
        # Title
        output.append(f"📄 {self.paper.title}")
        
        # Authors
        authors_str = ', '.join(self.paper.authors[:3])
        if len(self.paper.authors) > 3:
            authors_str += f" +{len(self.paper.authors) - 3} more"
        output.append(f"👥 {authors_str}")
        
        # Match info
        if self.matched_fields:
            output.append(f"✓ Matches in: {', '.join(self.matched_fields)}")
        
        # Highlights
        if self.highlights:
            unique_keywords = self.unique_matched_keywords
            output.append(f"🔑 Keywords: {', '.join(unique_keywords)}")
        
        # Abstract snippet
        if include_abstract and self.paper.abstract:
            snippet = self.get_snippet('abstract', max_length=200)
            output.append(f"📝 {snippet}")
        
        # Links
        output.append(f"🔗 {self.paper.abs_url}")
        
        return '\n   '.join(output)
    
    def to_dict(self) -> Dict:
        """
        Convert to dictionary
        
        Returns:
            Dictionary representation
        """
        return {
            'paper': self.paper.to_dict(),
            'score': self.score,
            'rank': self.rank,
            'query': self.query,
            'search_date': self.search_date.isoformat(),
            'highlights': [h.to_dict() for h in self.highlights],
            'matched_fields': self.matched_fields,
            'title_score': self.title_score,
            'abstract_score': self.abstract_score,
            'author_score': self.author_score,
            'subject_score': self.subject_score,
            'search_method': self.search_method,
            'relevance_percentage': self.relevance_percentage
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'SearchResult':
        """
        Create SearchResult from dictionary
        
        Args:
            data: Dictionary with search result data
            
        Returns:
            SearchResult object
        """
        # Convert paper
        paper_data = data.get('paper', {})
        paper = Paper.from_dict(paper_data)
        
        # Convert search date
        search_date = datetime.now()
        if 'search_date' in data:
            try:
                search_date = datetime.fromisoformat(data['search_date'])
            except:
                pass
        
        # Convert highlights
        highlights = []
        for h_data in data.get('highlights', []):
            highlight = MatchHighlight(
                field=h_data['field'],
                text=h_data['text'],
                start=h_data['start'],
                end=h_data['end'],
                keyword=h_data['keyword']
            )
            highlights.append(highlight)
        
        return cls(
            paper=paper,
            score=data.get('score', 0.0),
            rank=data.get('rank', 0),
            query=data.get('query', ''),
            search_date=search_date,
            highlights=highlights,
            matched_fields=data.get('matched_fields', []),
            title_score=data.get('title_score', 0.0),
            abstract_score=data.get('abstract_score', 0.0),
            author_score=data.get('author_score', 0.0),
            subject_score=data.get('subject_score', 0.0),
            search_method=data.get('search_method', 'keyword')
        )
    
    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'SearchResult':
        """Create from JSON string"""
        data = json.loads(json_str)
        return cls.from_dict(data)
    
    def __str__(self) -> str:
        """String representation"""
        return f"SearchResult(rank={self.rank}, score={self.score:.2f}, paper='{self.paper.title[:50]}...')"
    
    def __repr__(self) -> str:
        """Developer-friendly representation"""
        return f"SearchResult(rank={self.rank}, score={self.score}, arxiv_id='{self.paper.arxiv_id}')"


@dataclass
class SearchResultSet:
    """
    Collection of search results with aggregated metadata
    
    Useful for:
    - Tracking multiple searches
    - Comparing different search methods
    - Building search history
    """
    
    results: List[SearchResult]
    query: str
    total_results: int
    search_date: datetime = field(default_factory=datetime.now)
    search_method: str = "keyword"
    execution_time_ms: float = 0.0
    
    # Filters applied
    filters: Dict = field(default_factory=dict)
    
    def __post_init__(self):
        """Sort results by rank"""
        self.results.sort(key=lambda r: r.rank)
    
    @property
    def result_count(self) -> int:
        """Number of results returned"""
        return len(self.results)
    
    @property
    def average_score(self) -> float:
        """Average relevance score"""
        if not self.results:
            return 0.0
        return sum(r.score for r in self.results) / len(self.results)
    
    @property
    def top_result(self) -> Optional[SearchResult]:
        """Get highest ranked result"""
        return self.results[0] if self.results else None
    
    def get_top_k(self, k: int) -> List[SearchResult]:
        """Get top K results"""
        return self.results[:k]
    
    def filter_by_score(self, min_score: float) -> 'SearchResultSet':
        """Filter results by minimum score"""
        filtered = [r for r in self.results if r.score >= min_score]
        
        # Re-rank filtered results
        for i, result in enumerate(filtered, 1):
            result.rank = i
        
        return SearchResultSet(
            results=filtered,
            query=self.query,
            total_results=len(filtered),
            search_date=self.search_date,
            search_method=self.search_method,
            execution_time_ms=self.execution_time_ms,
            filters={**self.filters, 'min_score': min_score}
        )
    
    def get_summary(self) -> str:
        """Get summary of search results"""
        summary = []
        summary.append(f"Query: '{self.query}'")
        summary.append(f"Results: {self.result_count} of {self.total_results}")
        summary.append(f"Method: {self.search_method}")
        summary.append(f"Average score: {self.average_score:.2f}")
        
        if self.execution_time_ms > 0:
            summary.append(f"Execution time: {self.execution_time_ms:.2f}ms")
        
        if self.filters:
            summary.append(f"Filters: {self.filters}")
        
        return '\n'.join(summary)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'results': [r.to_dict() for r in self.results],
            'query': self.query,
            'total_results': self.total_results,
            'search_date': self.search_date.isoformat(),
            'search_method': self.search_method,
            'execution_time_ms': self.execution_time_ms,
            'filters': self.filters,
            'result_count': self.result_count,
            'average_score': self.average_score
        }
    
    def save_to_file(self, filepath: str):
        """Save results to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> 'SearchResultSet':
        """Load results from JSON file"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        results = [SearchResult.from_dict(r) for r in data['results']]
        search_date = datetime.fromisoformat(data['search_date'])
        
        return cls(
            results=results,
            query=data['query'],
            total_results=data['total_results'],
            search_date=search_date,
            search_method=data['search_method'],
            execution_time_ms=data.get('execution_time_ms', 0.0),
            filters=data.get('filters', {})
        )


# Example usage
if __name__ == "__main__":
    from .paper import Paper
    
    # Create a sample paper
    paper = Paper(
        arxiv_id="2512.09931",
        title="Machine Learning for Natural Language Processing",
        authors=["John Doe", "Jane Smith"],
        abstract="This paper explores machine learning techniques for NLP tasks including sentiment analysis and text generation...",
        subjects=["cs.AI", "cs.CL"],
        category="cs.AI"
    )
    
    # Create a search result
    result = SearchResult(
        paper=paper,
        score=15.5,
        rank=1,
        query="machine learning NLP"
    )
    
    # Add highlights
    result.add_highlight('title', 'machine learning', 0)
    result.add_highlight('abstract', 'machine learning', 16)
    
    # Display
    print(result.get_formatted_result())
    print("\n" + "="*80 + "\n")
    
    # Create result set
    result_set = SearchResultSet(
        results=[result],
        query="machine learning NLP",
        total_results=1,
        search_method="keyword",
        execution_time_ms=45.3
    )
    
    print(result_set.get_summary())
    
    # Save to file
    result_set.save_to_file('test_results.json')
    print("\nSaved to test_results.json")