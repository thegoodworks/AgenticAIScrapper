"""
Paper Model
Data structure for representing academic papers
"""

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict
from datetime import datetime
import json


@dataclass
class Paper:
    """Data class representing an academic paper from arXiv"""
    
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    subjects: List[str]
    
    # Optional fields
    comments: Optional[str] = None
    pdf_url: Optional[str] = None
    abs_url: Optional[str] = None
    html_url: Optional[str] = None
    category: str = ""
    published_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None
    
    # Metadata
    doi: Optional[str] = None
    journal_ref: Optional[str] = None
    
    # Additional computed fields
    _keywords: List[str] = field(default_factory=list, repr=False)
    _sentiment: Optional[float] = field(default=None, repr=False)
    
    def __post_init__(self):
        """Validate and process data after initialization"""
        # Ensure lists are not None
        if self.authors is None:
            self.authors = []
        if self.subjects is None:
            self.subjects = []
        
        # Clean title
        self.title = self.title.strip()
        
        # Clean abstract
        self.abstract = self.abstract.strip()
        
        # Generate URLs if not provided
        if not self.pdf_url and self.arxiv_id:
            self.pdf_url = f"https://arxiv.org/pdf/{self.arxiv_id}"
        if not self.abs_url and self.arxiv_id:
            self.abs_url = f"https://arxiv.org/abs/{self.arxiv_id}"
        if not self.html_url and self.arxiv_id:
            self.html_url = f"https://arxiv.org/html/{self.arxiv_id}"
    
    @property
    def author_count(self) -> int:
        """Get number of authors"""
        return len(self.authors)
    
    @property
    def primary_author(self) -> Optional[str]:
        """Get first author"""
        return self.authors[0] if self.authors else None
    
    @property
    def year(self) -> Optional[int]:
        """Extract year from arXiv ID or published date"""
        if self.published_date:
            return self.published_date.year
        
        # Parse from arXiv ID (format: YYMM.NNNNN)
        if self.arxiv_id and len(self.arxiv_id) >= 4:
            year_str = self.arxiv_id[:2]
            try:
                year = int(year_str)
                # Convert YY to YYYY (assumes 20YY)
                return 2000 + year if year < 50 else 1900 + year
            except ValueError:
                pass
        
        return None
    
    @property
    def short_id(self) -> str:
        """Get shortened arXiv ID for display"""
        if '.' in self.arxiv_id:
            return self.arxiv_id.split('.')[-1]
        return self.arxiv_id
    
    @property
    def primary_subject(self) -> Optional[str]:
        """Get primary subject category"""
        return self.subjects[0] if self.subjects else None
    
    def has_keyword(self, keyword: str) -> bool:
        """
        Check if paper contains keyword in title or abstract
        
        Args:
            keyword: Keyword to search for (case-insensitive)
            
        Returns:
            True if keyword found
        """
        keyword_lower = keyword.lower()
        return (
            keyword_lower in self.title.lower() or
            keyword_lower in self.abstract.lower()
        )
    
    def has_author(self, author_name: str) -> bool:
        """
        Check if paper has specific author
        
        Args:
            author_name: Author name to search for (case-insensitive)
            
        Returns:
            True if author found
        """
        author_lower = author_name.lower()
        return any(author_lower in author.lower() for author in self.authors)
    
    def to_dict(self) -> Dict:
        """
        Convert paper to dictionary
        
        Returns:
            Dictionary representation
        """
        data = asdict(self)
        
        # Convert datetime objects to ISO format strings
        if self.published_date:
            data['published_date'] = self.published_date.isoformat()
        if self.updated_date:
            data['updated_date'] = self.updated_date.isoformat()
        
        # Remove private fields
        data = {k: v for k, v in data.items() if not k.startswith('_')}
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'Paper':
        """
        Create Paper from dictionary
        
        Args:
            data: Dictionary with paper data
            
        Returns:
            Paper object
        """
        # Convert ISO format strings back to datetime
        if 'published_date' in data and isinstance(data['published_date'], str):
            data['published_date'] = datetime.fromisoformat(data['published_date'])
        if 'updated_date' in data and isinstance(data['updated_date'], str):
            data['updated_date'] = datetime.fromisoformat(data['updated_date'])
        
        return cls(**data)
    
    def to_json(self, indent: int = 2) -> str:
        """
        Convert paper to JSON string
        
        Args:
            indent: JSON indentation level
            
        Returns:
            JSON string
        """
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'Paper':
        """
        Create Paper from JSON string
        
        Args:
            json_str: JSON string
            
        Returns:
            Paper object
        """
        data = json.loads(json_str)
        return cls.from_dict(data)
    
    def get_citation(self, style: str = "apa") -> str:
        """
        Generate citation string
        
        Args:
            style: Citation style ('apa', 'mla', 'chicago')
            
        Returns:
            Formatted citation
        """
        if style == "apa":
            return self._get_apa_citation()
        elif style == "mla":
            return self._get_mla_citation()
        elif style == "chicago":
            return self._get_chicago_citation()
        else:
            return self._get_apa_citation()
    
    def _get_apa_citation(self) -> str:
        """Generate APA style citation"""
        authors_str = ", ".join(self.authors[:3])
        if len(self.authors) > 3:
            authors_str += ", et al."
        
        year = self.year or "n.d."
        
        return f"{authors_str} ({year}). {self.title}. arXiv preprint arXiv:{self.arxiv_id}."
    
    def _get_mla_citation(self) -> str:
        """Generate MLA style citation"""
        if self.authors:
            first_author = self.authors[0]
            # Split name and reverse (assuming "First Last" format)
            parts = first_author.split()
            if len(parts) >= 2:
                authors_str = f"{parts[-1]}, {' '.join(parts[:-1])}"
            else:
                authors_str = first_author
            
            if len(self.authors) > 1:
                authors_str += ", et al."
        else:
            authors_str = "Anonymous"
        
        year = self.year or "n.d."
        
        return f'{authors_str} "{self.title}." arXiv preprint arXiv:{self.arxiv_id} ({year}).'
    
    def _get_chicago_citation(self) -> str:
        """Generate Chicago style citation"""
        authors_str = ", ".join(self.authors[:3])
        if len(self.authors) > 3:
            authors_str += ", et al."
        
        year = self.year or "n.d."
        
        return f'{authors_str}. "{self.title}." arXiv preprint arXiv:{self.arxiv_id} ({year}).'
    
    def get_summary(self, max_length: int = 200) -> str:
        """
        Get short summary of paper
        
        Args:
            max_length: Maximum length of abstract excerpt
            
        Returns:
            Summary string
        """
        summary = f"**{self.title}**\n"
        summary += f"Authors: {', '.join(self.authors[:3])}"
        if len(self.authors) > 3:
            summary += f" +{len(self.authors) - 3} more"
        summary += f"\nCategory: {self.primary_subject or 'Unknown'}\n"
        
        # Add truncated abstract
        if self.abstract:
            abstract_preview = self.abstract[:max_length]
            if len(self.abstract) > max_length:
                abstract_preview += "..."
            summary += f"Abstract: {abstract_preview}\n"
        
        summary += f"arXiv: {self.arxiv_id}"
        
        return summary
    
    def __str__(self) -> str:
        """String representation"""
        return f"Paper(id={self.arxiv_id}, title='{self.title[:50]}...', authors={len(self.authors)})"
    
    def __repr__(self) -> str:
        """Developer-friendly representation"""
        return (
            f"Paper(arxiv_id='{self.arxiv_id}', "
            f"title='{self.title[:30]}...', "
            f"authors={len(self.authors)}, "
            f"subjects={len(self.subjects)})"
        )
    
    def __eq__(self, other) -> bool:
        """Check equality based on arXiv ID"""
        if not isinstance(other, Paper):
            return False
        return self.arxiv_id == other.arxiv_id
    
    def __hash__(self) -> int:
        """Hash based on arXiv ID"""
        return hash(self.arxiv_id)
    
    def __lt__(self, other) -> bool:
        """Compare papers by arXiv ID"""
        if not isinstance(other, Paper):
            return NotImplemented
        return self.arxiv_id < other.arxiv_id


# Example usage and testing
if __name__ == "__main__":
    # Create a sample paper
    paper = Paper(
        arxiv_id="2512.09931",
        title="ExaCraft: Dynamic Learning Context Adaptation for Personalized Educational Examples",
        authors=["Akaash Chatterjee", "Suman Kundu"],
        abstract="Learning is most effective when it's connected to relevant examples...",
        subjects=["Artificial Intelligence (cs.AI)", "Human-Computer Interaction (cs.HC)"],
        comments="5 pages, 1 Figure",
        category="cs.AI"
    )
    
    # Test methods
    print(paper.get_summary())
    print(f"\nCitation (APA): {paper.get_citation('apa')}")
    print(f"\nHas keyword 'learning': {paper.has_keyword('learning')}")
    print(f"Primary author: {paper.primary_author}")
    print(f"Year: {paper.year}")
    
    # Test serialization
    json_str = paper.to_json()
    print(f"\nJSON: {json_str[:100]}...")
    
    # Test deserialization
    paper_copy = Paper.from_json(json_str)
    print(f"\nDeserialized: {paper_copy}")