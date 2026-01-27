"""
Headline Agent
Uses LLM to generate punchy headlines and technical stories for selected papers
"""

import os
import json
import logging
import requests
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime

from .base_agent import BaseAgent
from .selection_agent import SelectedPaper, SelectionResult

logger = logging.getLogger(__name__)


@dataclass
class HeadlineStory:
    """Represents a generated headline and story for a paper"""

    arxiv_id: str
    title: str
    headline: str
    story: str
    paper_link: str

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "arxiv_id": self.arxiv_id,
            "title": self.title,
            "headline": self.headline,
            "story": self.story,
            "paper_link": self.paper_link
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'HeadlineStory':
        """Create from dictionary"""
        return cls(
            arxiv_id=data.get("arxiv_id", ""),
            title=data.get("title", ""),
            headline=data.get("headline", ""),
            story=data.get("story", ""),
            paper_link=data.get("paper_link", "")
        )


@dataclass
class HeadlineResult:
    """Result of headline generation process"""

    headlines: List[HeadlineStory]
    total_papers: int
    model_used: str
    timestamp: datetime = field(default_factory=datetime.now)
    raw_response: Optional[str] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "headlines": [h.to_dict() for h in self.headlines],
            "total_papers": self.total_papers,
            "model_used": self.model_used,
            "timestamp": self.timestamp.isoformat(),
            "raw_response": self.raw_response
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save_to_file(self, filepath: str):
        """Save headline result to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.to_json())

    @classmethod
    def load_from_file(cls, filepath: str) -> 'HeadlineResult':
        """Load headline result from JSON file"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return cls(
            headlines=[HeadlineStory.from_dict(h) for h in data.get("headlines", [])],
            total_papers=data.get("total_papers", 0),
            model_used=data.get("model_used", ""),
            timestamp=datetime.fromisoformat(data.get("timestamp", datetime.now().isoformat())),
            raw_response=data.get("raw_response")
        )


class HeadlineAgent(BaseAgent):
    """
    Agent that generates punchy headlines and technical stories for selected papers.

    Style Guidelines:
    - Headline: Punchy, news-oriented. Highlight model name and primary breakthrough.
    - Story: Single dense paragraph bridging academic jargon and technical news.
             Include specific metrics and mention open-source availability.
    """

    DEFAULT_MODEL = "google/gemma-3-27b-it:free"
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

    # Reference examples from the dataset
    EXAMPLES = [
        {
            "title": "FlashLabs Chroma 1.0: A Real-Time End-to-End Spoken Dialogue Model with Personalized Voice Cloning",
            "headline": "FlashLabs Researchers Release Chroma 1.0: A 4B Real Time Speech Dialogue Model With Personalized Voice Cloning",
            "story": "FlashLabs releases Chroma 1.0, a 4B parameter real time speech to speech dialogue model that takes audio as input and outputs audio while preserving speaker identity over multi turn conversations. The model supports personalized voice cloning and enables natural spoken dialogue interactions."
        },
        {
            "title": "KVzap: Fast, Adaptive, and Faithful KV Cache Pruning",
            "headline": "NVIDIA AI Open-Sourced KVzap: A SOTA KV Cache Pruning Method that Delivers near-Lossless 2x-4x Compression",
            "story": "KVzap is a learned KV cache pruning module designed for long context LLMs that operate at sequence lengths in the 100k token range. KVzap trains small surrogate models on hidden states to approximate attention patterns for efficient cache management."
        },
        {
            "title": "TranslateGemma Technical Report",
            "headline": "Google AI Releases TranslateGemma: A New Family of Open Translation Models Built on Gemma 3 with Support for 55 Languages",
            "story": "TranslateGemma is Google AI's new family of open translation models built on Gemma 3, released in 4B, 12B and 27B sizes and covering 55 languages. The models specialize Gemma 3 for translation using supervised fine-tuning techniques."
        }
    ]

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        site_url: Optional[str] = None,
        site_name: Optional[str] = None
    ):
        """
        Initialize the headline agent.

        Args:
            api_key: OpenRouter API key (or set OPENROUTER_API_KEY env var)
            model: Model to use for generation
            site_url: Optional site URL for OpenRouter rankings
            site_name: Optional site name for OpenRouter rankings
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.model = model or os.getenv("OPENROUTER_MODEL", self.DEFAULT_MODEL)
        self.site_url = site_url or os.getenv("OPENROUTER_SITE_URL", "")
        self.site_name = site_name or os.getenv("OPENROUTER_SITE_NAME", "AgenticAIScrapper")

        if not self.api_key:
            raise ValueError(
                "OpenRouter API key is required. "
                "Set OPENROUTER_API_KEY environment variable or pass api_key parameter."
            )

    def _build_prompt(self, papers: List[SelectedPaper]) -> str:
        """Build the headline generation prompt"""

        # Format examples
        examples_text = "\n\n".join([
            f"Example {i+1}:\n"
            f"Paper Title: {ex['title']}\n"
            f"Headline: {ex['headline']}\n"
            f"Story: {ex['story']}"
            for i, ex in enumerate(self.EXAMPLES)
        ])

        # Format papers to process
        papers_text = "\n\n".join([
            f"Paper {i+1}:\n"
            f"Title: {p.paper.title}\n"
            f"Abstract: {p.paper.abstract}\n"
            f"Paper Link: https://arxiv.org/abs/{p.paper.arxiv_id}"
            for i, p in enumerate(papers)
        ])

        prompt = f"""Role: You are an AI Science Journalist specializing in deep learning and LLM optimization.

Task: Given the "Paper Title", "Abstract", and "Paper Link", generate a "Headline" and a "Story" for each paper.

Style Guidelines:

Headline: Must be punchy and news-oriented. Highlight the specific model name, the organization/lab if mentioned, and the primary breakthrough (e.g., "Real-Time", "2-4x Compression", "State-of-the-Art").

Story: Write a single, dense paragraph (3-5 sentences). It must bridge the gap between academic jargon and technical news. Always include:
- Specific performance metrics when available (e.g., RTF, FLOPs, % accuracy loss, speedup)
- The key technical innovation or method
- Mention if code/models are open-sourced
- Practical implications or applications

Reference Examples:

{examples_text}

Papers to Process:

{papers_text}

Output Format: Return a JSON array with an object for each paper:

```json
[
  {{
    "arxiv_id": "the arXiv ID from the paper link",
    "title": "the original paper title",
    "headline": "your generated headline",
    "story": "your generated story paragraph",
    "paper_link": "the arxiv link"
  }}
]
```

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
            "temperature": 0.7,  # Slightly higher for creative writing
        }

        response = requests.post(
            self.OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=180  # 3 minute timeout for longer responses
        )

        if not response.ok:
            error_detail = response.text
            logger.error(f"OpenRouter API error: {response.status_code} - {error_detail}")
            raise Exception(f"OpenRouter API error: {response.status_code} - {error_detail}")

        response.raise_for_status()

        result = response.json()
        return result["choices"][0]["message"]["content"]

    def _parse_response(self, response: str, papers: List[SelectedPaper]) -> List[HeadlineStory]:
        """Parse LLM response into HeadlineStory objects"""

        headlines = []

        # Create lookup for fallback
        paper_lookup = {p.paper.arxiv_id: p for p in papers}

        try:
            # Find JSON array in response
            json_start = response.find('[')
            json_end = response.rfind(']') + 1

            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                items = json.loads(json_str)

                for item in items:
                    arxiv_id = item.get("arxiv_id", "")
                    # Extract arxiv_id from link if not provided directly
                    if not arxiv_id and item.get("paper_link"):
                        link = item.get("paper_link", "")
                        if "arxiv.org" in link:
                            arxiv_id = link.split("/")[-1].replace(".pdf", "")

                    headlines.append(HeadlineStory(
                        arxiv_id=arxiv_id,
                        title=item.get("title", ""),
                        headline=item.get("headline", ""),
                        story=item.get("story", ""),
                        paper_link=item.get("paper_link", f"https://arxiv.org/abs/{arxiv_id}")
                    ))
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            # Fallback: return empty headlines for each paper
            for p in papers:
                headlines.append(HeadlineStory(
                    arxiv_id=p.paper.arxiv_id,
                    title=p.paper.title,
                    headline="",
                    story="",
                    paper_link=f"https://arxiv.org/abs/{p.paper.arxiv_id}"
                ))

        return headlines

    def run(
        self,
        papers: List[SelectedPaper],
        **kwargs
    ) -> HeadlineResult:
        """
        Run the headline agent on selected papers.

        Args:
            papers: List of SelectedPaper objects from SelectionAgent

        Returns:
            HeadlineResult with generated headlines and stories
        """
        if not papers:
            return HeadlineResult(
                headlines=[],
                total_papers=0,
                model_used=self.model
            )

        total_papers = len(papers)
        logger.info(f"Generating headlines for {total_papers} papers...")

        # Build prompt and call LLM
        prompt = self._build_prompt(papers)
        raw_response = self._call_llm(prompt)

        # Parse response
        headlines = self._parse_response(raw_response, papers)

        logger.info(f"Generated {len(headlines)} headlines")

        return HeadlineResult(
            headlines=headlines,
            total_papers=total_papers,
            model_used=self.model,
            raw_response=raw_response
        )

    def generate_headlines(
        self,
        selection_result: SelectionResult
    ) -> HeadlineResult:
        """
        Generate headlines from a SelectionResult.

        Args:
            selection_result: Result from SelectionAgent

        Returns:
            HeadlineResult with generated headlines and stories
        """
        return self.run(selection_result.selected_papers)


# Example usage
if __name__ == "__main__":
    from .selection_agent import SelectedPaper, SelectionResult
    from ..models.paper import Paper

    # Sample selected paper for testing
    test_paper = Paper(
        arxiv_id="2512.09931",
        title="Real-Time Speech-to-Speech Translation",
        authors=["John Doe", "Jane Smith"],
        abstract="We present the first real-time speech-to-speech translation system that achieves 0.3 RTF on consumer hardware with only 2% accuracy loss compared to offline systems.",
        subjects=["cs.AI", "cs.CL"]
    )

    test_selected = SelectedPaper(
        rank=1,
        paper=test_paper,
        headline="",
        justification="First real-time system",
        criteria_met=["novelty", "efficiency"]
    )

    try:
        agent = HeadlineAgent()
        result = agent.run([test_selected])
        print(result.to_json())
    except ValueError as e:
        print(f"Error: {e}")
