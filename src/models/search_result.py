from dataclasses import dataclass
from typing import List
from .paper import Paper

@dataclass
class SearchResult:
    query: str
    total_results: int
    papers: List[Paper]
