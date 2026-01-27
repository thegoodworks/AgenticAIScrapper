import os

ARXIV_API_URL = os.getenv("ARXIV_API_URL", "http://export.arxiv.org/api/query")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/app.db")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# OpenRouter API configuration for paper selection
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-nano-30b-a3b:free")
OPENROUTER_SITE_URL = os.getenv("OPENROUTER_SITE_URL", "")
OPENROUTER_SITE_NAME = os.getenv("OPENROUTER_SITE_NAME", "AgenticAIScrapper")


def get_config():
    return {
        "ARXIV_API_URL": ARXIV_API_URL,
        "DATABASE_URL": DATABASE_URL,
        "LOG_LEVEL": LOG_LEVEL,
        "OPENROUTER_API_KEY": OPENROUTER_API_KEY,
        "OPENROUTER_MODEL": OPENROUTER_MODEL,
        "OPENROUTER_SITE_URL": OPENROUTER_SITE_URL,
        "OPENROUTER_SITE_NAME": OPENROUTER_SITE_NAME,
    }
