# 🤖 Agentic AI arXiv Scraper

An intelligent web scraping and search system for arXiv papers with AI-powered agents, caching, and advanced filtering capabilities.

## ✨ Features

- 🔍 **Intelligent Scraping**: Automatically scrape new and recent papers from arXiv
- 🧠 **AI-Powered Search**: Advanced search with keyword ranking and semantic understanding
- 💾 **Smart Caching**: File-based caching with TTL and size management
- 🎯 **Advanced Filtering**: Filter by authors, year, keywords, subjects, and more
- 📊 **Statistical Analysis**: Get insights about paper collections
- 🚀 **Fast Performance**: Indexed search for instant results
- 🎨 **Clean CLI**: Beautiful command-line interface

## 📦 Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/arxiv-agent-scraper.git
cd arxiv-agent-scraper

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## 🚀 Quick Start

### Web API (NEW)

```bash
# Start the API server
uvicorn api:app --reload

# Or with custom host/port
uvicorn api:app --host 0.0.0.0 --port 8000
```

API Endpoints:
- `POST /scrape` - Scrape papers from arXiv
- `POST /search` - Search papers
- `GET /stats` - Get statistics
- `GET /papers` - List papers
- `GET /docs` - Interactive API documentation

### 1. Scrape Papers

```bash
# Scrape new AI papers
python main.py scrape --category cs.AI --output papers.json

# Scrape recent ML papers
python main.py scrape --category cs.LG --recent --max-papers 50 --output ml_papers.json

# Force refresh cache
python main.py scrape --category cs.AI --force-refresh
```

### 2. Search Papers

```bash
# Keyword search
python main.py search "machine learning" --input papers.json

# Search by author
python main.py search "Geoffrey Hinton" --author --input papers.json

# Ranked search (by relevance)
python main.py search "transformer neural networks" --ranked --max-results 5 --input papers.json

# Save search results
python main.py search "reinforcement learning" --input papers.json --output rl_papers.json
```

### 3. Filter Papers

```bash
# Filter by author count
python main.py filter --input papers.json --min-authors 5

# Filter by year
python main.py filter --input papers.json --year 2024

# Filter by keywords (all must match)
python main.py filter --input papers.json --keywords "deep,learning,vision"

# Combine filters
python main.py filter --input papers.json --min-authors 3 --year 2024 --has-comments --output filtered.json
```

### 4. View Statistics

```bash
# Show statistics about your paper collection
python main.py stats --input papers.json
```

### 5. Manage Cache

```bash
# View cache statistics
python main.py cache

# Clear all cache
python main.py cache --clear

# Clear only expired cache
python main.py cache --clear-expired
```

## 🔥 API Examples

### Using the Web API

```bash
# Start the server
uvicorn api:app --reload

# Scrape papers
curl -X POST "http://localhost:8000/scrape" \
  -H "Content-Type: application/json" \
  -d '{"category": "cs.AI", "max_papers": 50}'

# Search papers
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "transformer", "search_type": "keyword", "max_results": 5}'

# Get statistics
curl "http://localhost:8000/stats"

# List papers
curl "http://localhost:8000/papers?limit=10"
```

Visit `http://localhost:8000/docs` for interactive API documentation.

## 📚 Python API Usage

You can also use the library programmatically:

```python
from src.scrapers.arxiv_scraper import ArxivScraper
from src.agents.search_agent import SearchAgent

# Initialize scraper
scraper = ArxivScraper(use_cache=True, cache_ttl=3600)

# Scrape papers
papers = scraper.scrape_new_papers("cs.AI")
print(f"Scraped {len(papers)} papers")

# Initialize search agent
agent = SearchAgent(papers)

# Search by keyword
results = agent.search_by_keyword("neural networks")
print(f"Found {len(results)} papers")

# Search by author
author_papers = agent.search_by_author("Yann LeCun")

# Advanced filtering
filtered = agent.filter_papers(
    min_authors=3,
    year=2024,
    keywords_all=["transformer", "attention"]
)

# Get statistics
stats = agent.get_statistics()
print(f"Total authors: {stats['unique_authors']}")

# Find similar papers
similar = agent.find_similar_papers(papers[0], top_k=5)
```

## 🎯 Advanced Examples

### Scrape Multiple Categories

```python
categories = ["cs.AI", "cs.LG", "cs.CV", "cs.CL"]
all_papers = []

for category in categories:
    papers = scraper.scrape_new_papers(category)
    all_papers.extend(papers)
    
print(f"Total papers: {len(all_papers)}")
```

### Search with Boolean Logic

```python
# AND search (all keywords must match)
results = agent.advanced_search("machine learning vision", boolean="AND")

# OR search (any keyword matches)
results = agent.advanced_search("transformer BERT GPT", boolean="OR")
```

### Find Papers by Author Network

```python
# Find all papers by an author
author_papers = agent.search_by_author("Yoshua Bengio")

# Find co-authors
co_authors = set()
for paper in author_papers:
    co_authors.update(paper.authors)

# Find papers by co-authors
network_papers = []
for co_author in co_authors:
    network_papers.extend(agent.search_by_author(co_author))
```

### Custom Caching Strategy

```python
# Different TTL for different types
scraper = ArxivScraper(cache_ttl=86400)  # 24 hours

# Disable cache for specific request
papers = scraper.scrape_new_papers("cs.AI", force_refresh=True)

# Warm up cache
categories = ["cs.AI", "cs.LG"]
for cat in categories:
    scraper.scrape_new_papers(cat)
```

## 📊 Use Cases

### 1. Research Literature Review

```bash
# Find all transformer papers from 2024
python main.py scrape --category cs.CL --output papers.json
python main.py search "transformer" --ranked --input papers.json --output transformers.json
python main.py filter --input transformers.json --year 2024 --output review.json
```

### 2. Author Publication Tracking

```bash
# Track specific author's work
python main.py search "Andrew Ng" --author --input papers.json
```

### 3. Topic Analysis

```bash
# Get statistics on papers in a domain
python main.py scrape --category cs.AI --output ai_papers.json
python main.py stats --input ai_papers.json
```

## 🛠️ Configuration

Create a `.env` file for configuration:

```env
# Cache settings
CACHE_DIR=data/cache
CACHE_TTL=3600
MAX_CACHE_SIZE_MB=500

# Scraping settings
RATE_LIMIT=1.0
MAX_RETRIES=3

# Optional: AI features (if using)
OPENAI_API_KEY=your_key_here
```

## 📁 Project Structure

```
arxiv-agent-scraper/
├── src/
│   ├── scrapers/        # Web scraping modules
│   ├── agents/          # AI agent modules
│   ├── models/          # Data models
│   ├── storage/         # Caching and storage
│   └── utils/           # Utility functions
├── data/                # Data directory
│   ├── cache/          # Cached responses
│   └── processed/      # Processed data
├── tests/              # Unit tests
├── api.py              # FastAPI application
├── main.py             # CLI application
├── requirements.txt    # Dependencies
└── README.md          # This file
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_scraper.py
```

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## ⚠️ Disclaimer

This tool is for educational and research purposes. Please:
- Respect arXiv's terms of service
- Use rate limiting (default: 1 second between requests)
- Don't overload arXiv servers
- Cache responses to minimize requests

## 🙏 Acknowledgments

- [arXiv](https://arxiv.org/) for providing free access to scientific papers
- BeautifulSoup for HTML parsing
- The Python community for amazing tools

## 📧 Contact

- **Author**: Olamide Shogbamu
- **Email**: shogbamuolamide@gmail.com
- **GitHub**: [@OlamideShogbamu](https://github.com/OlamideShogbamu)

## 🗺️ Roadmap

- [x] Web API with FastAPI and uvicorn
- [ ] Add semantic search using embeddings
- [ ] Support for more paper sources (bioRxiv, etc.)
- [ ] Web interface (Flask/FastAPI)
- [ ] Citation graph analysis
- [ ] PDF download and text extraction
- [ ] Integration with reference managers
- [ ] Real-time notifications for new papers
- [ ] Multi-language support

---

Made for access to knowledge and information by the thegoodworks