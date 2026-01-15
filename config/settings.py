import os

ARXIV_API_URL = os.getenv("ARXIV_API_URL", "http://export.arxiv.org/api/query")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/app.db")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def get_config():
    return {
        "ARXIV_API_URL": ARXIV_API_URL,
        "DATABASE_URL": DATABASE_URL,
        "LOG_LEVEL": LOG_LEVEL,
    }
