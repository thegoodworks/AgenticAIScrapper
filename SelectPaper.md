# Paper Selection Agent

The Selection Agent uses LLM to intelligently select the top papers from scraped arXiv papers based on editorial criteria.

## Setup

### Environment Variables

Set the OpenRouter API key:

```bash
export OPENROUTER_API_KEY="your-api-key-here"
```

Optional configuration:
```bash
export OPENROUTER_MODEL="liquid/lfm-2.5-1.2b-thinking:free"  # Default model
export OPENROUTER_SITE_URL="https://your-site.com"           # For OpenRouter rankings
export OPENROUTER_SITE_NAME="YourAppName"                    # For OpenRouter rankings
```

## Usage

### CLI Usage

```bash
# Basic selection - select top 10 papers from scraped results
python main.py select --input papers.json --output selection.json

# Select top 5 papers with custom model
python main.py select --input papers.json --top-k 5 --model "openai/gpt-4o-mini"

# Full workflow: scrape, then select
python main.py scrape --category cs.AI --fetch-abstracts --output papers.json
python main.py select --input papers.json --output selection.json --output-papers top10.json
```

### API Usage

```bash
# First, scrape papers
curl -X POST http://localhost:8000/scrape \
  -H "Content-Type: application/json" \
  -d '{"categories": ["cs.AI"], "recent": false}'

# Then select top papers
curl -X POST http://localhost:8000/select \
  -H "Content-Type: application/json" \
  -d '{"top_k": 10}'
```

### Python Usage

```python
from src.agents.selection_agent import SelectionAgent
from src.models.paper import Paper
import json

# Load papers
with open("papers.json", "r") as f:
    papers = [Paper.from_dict(p) for p in json.load(f)]

# Initialize agent
agent = SelectionAgent(top_k=10)

# Run selection
result = agent.select_papers(papers)

# Access results
for selected in result.selected_papers:
    print(f"#{selected.rank}: {selected.paper.title}")
    print(f"  Headline: {selected.headline}")
    print(f"  Justification: {selected.justification}")
    print(f"  Criteria: {', '.join(selected.criteria_met)}")
```

## Selection Criteria

The agent evaluates papers based on (in order of importance):

| Priority | Criteria | Description |
|----------|----------|-------------|
| 1 | **Knowledge Contribution** | Significant contribution to knowledge in the field, advances understanding |
| 2 | **AI Relevance** | Directly relevant to AI, technology, and innovation; industry impact |
| 3 | **Novelty** | First-of-its-kind innovations (e.g., first real-time speech-to-speech) |
| 4 | **Efficiency** | Massive gains in speed or memory (e.g., 4x compression with minimal loss) |
| 5 | **Utility** | Integration with popular frameworks (e.g., KVpress, Qwen, Llama) |
| 6 | **Tangibility** | Visible/audible results (e.g., voice cloning, image generation) |

## Output Format

### Selection Result JSON

```json
{
  "selected_papers": [
    {
      "rank": 1,
      "paper": { ... paper data ... },
      "headline": "First Real-Time Speech Translation Breaks Language Barriers",
      "justification": "This paper advances our understanding of multilingual AI systems and introduces the first real-time speech-to-speech translation...",
      "criteria_met": ["knowledge_contribution", "ai_relevance", "novelty", "tangibility"]
    }
  ],
  "total_input_papers": 50,
  "selection_criteria": {
    "knowledge_contribution": "Does it make significant contribution to knowledge in the field?",
    "ai_relevance": "Is it directly relevant to AI, technology, and innovation?",
    "novelty": "Does it introduce a 'first-of-its-kind' innovation?",
    "efficiency": "Does it offer massive gains in speed or memory?",
    "utility": "Is it integrated into popular open-source frameworks?",
    "tangibility": "Can the reader 'see' or 'hear' the result?"
  },
  "model_used": "liquid/lfm-2.5-1.2b-thinking:free",
  "timestamp": "2025-01-25T10:30:00"
}
```

## Models

The default model is `liquid/lfm-2.5-1.2b-thinking:free` via OpenRouter. You can use any model available on OpenRouter:

- `openai/gpt-4o-mini` - Fast and cost-effective
- `anthropic/claude-3-haiku` - Good balance of speed and quality
- `meta-llama/llama-3-8b-instruct` - Open source option

## Notes

- Use `scrape --fetch-abstracts` to pre-fetch abstracts during scraping for best performance
- If abstracts are missing, the selection agent will automatically fetch them as a fallback
- Abstracts are cached, so subsequent runs will be faster
- The agent respects rate limits and has a 2-minute timeout for LLM calls
