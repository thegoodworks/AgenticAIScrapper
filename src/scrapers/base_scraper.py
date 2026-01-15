from abc import ABC, abstractmethod
from typing import List

class BaseScraper(ABC):
    """Base interface for scrapers."""

    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> List[dict]:
        """Search for papers and return a list of dict results."""
        raise NotImplementedError
