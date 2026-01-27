"""
Selection Agent
Uses LLM to select top papers based on editorial criteria
"""

import os
import json
import logging
import requests
import time
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

from .base_agent import BaseAgent
from ..models.paper import Paper
from ..scrapers.arxiv_scraper import ArxivScraper

logger = logging.getLogger(__name__)


@dataclass
class SelectedPaper:
    """Represents a paper selected by the agent with editorial context"""

    rank: int
    paper: Paper
    headline: str
    justification: str
    criteria_met: List[str] = field(default_factory=list)  # novelty, efficiency, utility, tangibility

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "rank": self.rank,
            "paper": self.paper.to_dict(),
            "headline": self.headline,
            "justification": self.justification,
            "criteria_met": self.criteria_met
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'SelectedPaper':
        """Create from dictionary"""
        paper_data = data.get("paper", {})
        return cls(
            rank=data.get("rank", 0),
            paper=Paper.from_dict(paper_data),
            headline=data.get("headline", ""),
            justification=data.get("justification", ""),
            criteria_met=data.get("criteria_met", [])
        )


@dataclass
class SelectionResult:
    """Result of paper selection process"""

    selected_papers: List[SelectedPaper]
    total_input_papers: int
    selection_criteria: Dict[str, str]
    model_used: str
    timestamp: datetime = field(default_factory=datetime.now)
    raw_response: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "selected_papers": [p.to_dict() for p in self.selected_papers],
            "total_input_papers": self.total_input_papers,
            "selection_criteria": self.selection_criteria,
            "model_used": self.model_used,
            "timestamp": self.timestamp.isoformat(),
            "raw_response": self.raw_response
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save_to_file(self, filepath: str):
        """Save selection result to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.to_json())

    @classmethod
    def load_from_file(cls, filepath: str) -> 'SelectionResult':
        """Load selection result from JSON file"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return cls(
            selected_papers=[SelectedPaper.from_dict(p) for p in data.get("selected_papers", [])],
            total_input_papers=data.get("total_input_papers", 0),
            selection_criteria=data.get("selection_criteria", {}),
            model_used=data.get("model_used", ""),
            timestamp=datetime.fromisoformat(data.get("timestamp", datetime.now().isoformat())),
            raw_response=data.get("raw_response")
        )


class SelectionAgent(BaseAgent):
    """
    Agent that uses LLM to select top papers based on editorial criteria.

    Selection Criteria:
    - Novelty: First-of-its-kind innovations
    - Efficiency: Speed/memory improvements
    - Utility: Integration with popular frameworks
    - Tangibility: Visible/audible results
    - Knowledge Contribution: Advances understanding in the field
    - AI Relevance: Directly relevant to AI, technology, and innovation
    """

    SELECTION_CRITERIA = {
        "novelty": "Does it introduce a 'first-of-its-kind' innovation?",
        "efficiency": "Does it offer massive gains in speed or memory?",
        "utility": "Is it integrated into popular open-source frameworks?",
        "tangibility": "Can the reader 'see' or 'hear' the result?",
        "knowledge_contribution": "Does it make significant contribution to knowledge in the field?",
        "ai_relevance": "Is it directly relevant to AI, technology, and innovation?"
    }

    DEFAULT_MODEL = "nvidia/nemotron-3-nano-30b-a3b:free"
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        site_url: Optional[str] = None,
        site_name: Optional[str] = None,
        top_k: int = 10,
        max_papers: int = 50
    ):
        """
        Initialize the selection agent.

        Args:
            api_key: OpenRouter API key (or set OPENROUTER_API_KEY env var)
            model: Model to use for selection
            site_url: Optional site URL for OpenRouter rankings
            site_name: Optional site name for OpenRouter rankings
            top_k: Number of papers to select (default 10)
            max_papers: Maximum papers to send to LLM (default 50, to fit context window)
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.model = model or os.getenv("OPENROUTER_MODEL", self.DEFAULT_MODEL)
        self.site_url = site_url or os.getenv("OPENROUTER_SITE_URL", "")
        self.site_name = site_name or os.getenv("OPENROUTER_SITE_NAME", "AgenticAIScrapper")
        self.top_k = top_k
        self.max_papers = max_papers

        # Initialize scraper for fetching missing abstracts
        self.scraper = ArxivScraper(use_cache=True)

        if not self.api_key:
            raise ValueError(
                "OpenRouter API key is required. "
                "Set OPENROUTER_API_KEY environment variable or pass api_key parameter."
            )

    def _fetch_abstracts(self, papers: List[Paper], max_fetch: int = None) -> List[Paper]:
        """
        Fetch abstracts for papers that don't have them.

        Args:
            papers: List of papers
            max_fetch: Maximum number of abstracts to fetch (None = all)

        Returns:
            Papers with abstracts populated
        """
        papers_needing_abstracts = [
            p for p in papers
            if not p.abstract or p.abstract.strip() == ""
        ]

        if not papers_needing_abstracts:
            return papers

        if max_fetch:
            papers_needing_abstracts = papers_needing_abstracts[:max_fetch]

        total = len(papers_needing_abstracts)
        logger.info(f"Fetching abstracts for {total} papers...")

        fetched_count = 0
        for i, paper in enumerate(papers_needing_abstracts, 1):
            try:
                logger.debug(f"[{i}/{total}] Fetching {paper.arxiv_id}")
                abstract = self.scraper.get_paper_abstract(paper.arxiv_id)
                if abstract:
                    paper.abstract = abstract
                    fetched_count += 1
                time.sleep(0.5)  # Rate limiting
            except Exception as e:
                logger.warning(f"Could not fetch abstract for {paper.arxiv_id}: {e}")
                continue

        logger.info(f"Fetched {fetched_count}/{total} abstracts")
        return papers

    def _build_prompt(self, papers: List[Paper]) -> str:
        """Build the selection prompt with paper list"""

        # Format papers as numbered list with title and abstract
        paper_list = []
        for i, paper in enumerate(papers, 1):
            abstract_preview = paper.abstract[:500] + "..." if len(paper.abstract) > 500 else paper.abstract
            paper_list.append(
                f"{i}. **{paper.title}** (arXiv:{paper.arxiv_id})\n"
                f"   Authors: {', '.join(paper.authors[:3])}"
                f"{' et al.' if len(paper.authors) > 3 else ''}\n"
                f"   Abstract: {abstract_preview}\n"
            )

        papers_text = "\n".join(paper_list)

        prompt = f"""Role: You are a Senior Editor for a top-tier AI news outlet, evaluating papers for their contribution to knowledge and relevance to technology, AI, and innovation.

Task: I will provide a list of paper titles and abstracts. Select the Top {self.top_k} papers that make the most significant contribution to knowledge and are most relevant to technology, AI, and innovation.

Selection Criteria (in order of importance):

1. Knowledge Contribution: Does it make a significant contribution to knowledge in the field? Does it advance our understanding or introduce new concepts?
2. AI Relevance: Is it directly relevant to AI, technology, and innovation? Will it impact the AI/tech industry?
3. Novelty: Does it introduce a "first-of-its-kind" innovation (e.g., first real-time speech-to-speech)?
4. Efficiency: Does it offer massive gains in speed or memory (e.g., 4x compression, minimal accuracy loss)?
5. Utility: Is it integrated into or applicable to popular open-source frameworks (e.g., KVpress, Qwen, Llama)?
6. Tangibility: Can the reader "see" or "hear" the result (e.g., voice cloning, demos)?

Input List:
{papers_text}

Output Format: Provide a ranked list of {self.top_k} papers. For each paper, provide EXACTLY this JSON format:

```json
[
  {{
    "rank": 1,
    "arxiv_id": "the arXiv ID",
    "title": "the paper title",
    "headline": "Your proposed captivating headline",
    "justification": "Why this paper is important - focus on its contribution to knowledge and relevance to AI/tech",
    "criteria_met": ["knowledge_contribution", "ai_relevance", "novelty", "efficiency", "utility", "tangibility"]
  }}
]
```

Only include criteria that actually apply in the criteria_met array.
Return ONLY the JSON array, no additional text."""

        return prompt

    def _call_llm(self, prompt: str) -> str:
        """Call OpenRouter API with the prompt"""

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        if self.site_url:
            headers["HTTP-Referer"] = self.site_url
        if self.site_name:
            headers["X-Title"] = self.site_name

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,  # Lower temperature for more consistent selections
        }

        response = requests.post(
            self.OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=120  # 2 minute timeout for longer responses
        )

        if not response.ok:
            error_detail = response.text
            logger.error(f"OpenRouter API error: {response.status_code} - {error_detail}")
            raise Exception(f"OpenRouter API error: {response.status_code} - {error_detail}")

        response.raise_for_status()

        result = response.json()
        return result["choices"][0]["message"]["content"]

    def _parse_response(
        self,
        response: str,
        papers: List[Paper]
    ) -> List[SelectedPaper]:
        """Parse LLM response and match with original papers"""

        # Create lookup by arXiv ID and title
        paper_lookup_id = {p.arxiv_id: p for p in papers}
        paper_lookup_title = {p.title.lower(): p for p in papers}

        selected = []

        # Try to extract JSON from response
        try:
            # Find JSON array in response
            json_start = response.find('[')
            json_end = response.rfind(']') + 1

            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                selections = json.loads(json_str)

                for item in selections:
                    arxiv_id = item.get("arxiv_id", "")
                    title = item.get("title", "")

                    # Find matching paper
                    paper = paper_lookup_id.get(arxiv_id)
                    if not paper:
                        paper = paper_lookup_title.get(title.lower())

                    if paper:
                        selected.append(SelectedPaper(
                            rank=item.get("rank", len(selected) + 1),
                            paper=paper,
                            headline=item.get("headline", ""),
                            justification=item.get("justification", ""),
                            criteria_met=item.get("criteria_met", [])
                        ))
        except json.JSONDecodeError:
            # If JSON parsing fails, try to extract info from text
            pass

        # Sort by rank
        selected.sort(key=lambda x: x.rank)

        return selected

    def run(
        self,
        papers: List[Paper],
        **kwargs
    ) -> SelectionResult:
        """
        Run the selection agent on a list of papers.

        Args:
            papers: List of Paper objects to select from

        Returns:
            SelectionResult with top selected papers
        """
        if not papers:
            return SelectionResult(
                selected_papers=[],
                total_input_papers=0,
                selection_criteria=self.SELECTION_CRITERIA,
                model_used=self.model
            )

        total_input = len(papers)

        # Limit papers to max_papers to fit context window
        if len(papers) > self.max_papers:
            logger.info(f"Limiting input from {len(papers)} to {self.max_papers} papers")
            papers = papers[:self.max_papers]

        # Fetch any missing abstracts (fallback if scrape --fetch-abstracts wasn't used)
        papers = self._fetch_abstracts(papers)

        # Build prompt and call LLM
        prompt = self._build_prompt(papers)
        raw_response = self._call_llm(prompt)

        # Parse response
        selected_papers = self._parse_response(raw_response, papers)

        return SelectionResult(
            selected_papers=selected_papers,
            total_input_papers=total_input,
            selection_criteria=self.SELECTION_CRITERIA,
            model_used=self.model,
            raw_response=raw_response
        )

    def select_papers(
        self,
        papers: List[Paper]
    ) -> SelectionResult:
        """
        Alias for run() with clearer naming.

        Args:
            papers: List of Paper objects to select from

        Returns:
            SelectionResult with top selected papers
        """
        return self.run(papers)


# Example usage
if __name__ == "__main__":
    # This requires OPENROUTER_API_KEY to be set
    from ..models.paper import Paper

    # Sample papers for testing
    test_papers = [
        Paper(
            arxiv_id="2512.09931",
            title="Real-Time Speech-to-Speech Translation",
            authors=["John Doe", "Jane Smith"],
            abstract="We present the first real-time speech-to-speech translation system...",
            subjects=["cs.AI", "cs.CL"]
        ),
        Paper(
            arxiv_id="2512.09932",
            title="4x KV Cache Compression with Minimal Loss",
            authors=["Alice Johnson"],
            abstract="We introduce a novel compression technique for KV caches...",
            subjects=["cs.LG"]
        ),
    ]

    try:
        agent = SelectionAgent()
        result = agent.select_papers(test_papers)
        print(result.to_json())
    except ValueError as e:
        print(f"Error: {e}")
