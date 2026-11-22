
"""
Download open-access research papers from OpenAlex.

Features:
- Multiple search queries
- Publication year, language and OA filters
- Cursor-based pagination
- Automatic retries for temporary API failures
- Deduplication using OpenAlex Work IDs
- Query provenance tracking
- JSONL output and collection metadata

Run from the project root:
    python scripts/download_openalex.py
"""

import json
import logging
import os
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# --------------------------------------------------
# 1. Project paths and configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("OPENALEX_API_KEY")

if not API_KEY:
    raise ValueError(
        "OPENALEX_API_KEY not found. "
        "Check that your .env file exists in the project root."
    )

CONFIG_DIR = PROJECT_ROOT / "config"

with open(CONFIG_DIR / "search_config.json", "r", encoding="utf-8") as file:
    SEARCH_CONFIG = json.load(file)

with open(CONFIG_DIR / "paths.yaml", "r", encoding="utf-8") as file:
    PATH_CONFIG = yaml.safe_load(file)

RAW_DATA_PATH = PROJECT_ROOT / PATH_CONFIG["files"]["raw_papers"]
METADATA_PATH = PROJECT_ROOT / PATH_CONFIG["files"]["collection_metadata"]

RAW_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. Logging
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# 3. OpenAlex API configuration
# --------------------------------------------------

BASE_URL = "https://api.openalex.org/works"

SELECT_FIELDS = ",".join([
    "id",
    "doi",
    "title",
    "publication_year",
    "publication_date",
    "language",
    "type",
    "abstract_inverted_index",
    "authorships",
    "topics",
    "primary_location",
    "open_access",
    "referenced_works",
    "cited_by_count",
    "ids",
])


def create_session():
    """Create an HTTP session with automatic retry handling."""

    retry_strategy = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)

    session = requests.Session()
    session.mount("https://", adapter)

    return session


SESSION = create_session()


# --------------------------------------------------
# 4. Build OpenAlex filters
# --------------------------------------------------

def build_filters():
    """Build API filters from the search configuration."""

    year_from = SEARCH_CONFIG["publication_year"]["from"]
    year_to = SEARCH_CONFIG["publication_year"]["to"]

    filters = [
        f"publication_year:{year_from}-{year_to}"
    ]

    if SEARCH_CONFIG.get("open_access_only", False):
        filters.append("open_access.is_oa:true")

    language = SEARCH_CONFIG.get("language")

    if language:
        filters.append(f"language:{language}")

    return ",".join(filters)


# --------------------------------------------------
# 5. Search OpenAlex with cursor pagination
# --------------------------------------------------

def search_openalex(query):
    """
    Retrieve papers for one search query.

    The maximum number of records is controlled by
    max_results_per_query in search_config.json.
    """

    per_page = min(SEARCH_CONFIG.get("per_page", 100), 100)
    max_results = SEARCH_CONFIG.get("max_results_per_query", 100)

    if per_page < 1 or max_results < 1:
        raise ValueError("per_page and max_results_per_query must be positive.")

    filters = build_filters()

    cursor = "*"
    collected = []

    logger.info("Starting search: %s", query)

    while len(collected) < max_results:

        remaining = max_results - len(collected)
        page_size = min(per_page, remaining)

        params = {
            "api_key": API_KEY,
            "search": query,
            "filter": filters,
            "per-page": page_size,
            "cursor": cursor,
            "select": SELECT_FIELDS,
        }

        try:
            response = SESSION.get(
                BASE_URL,
                params=params,
                timeout=60,
            )

            response.raise_for_status()
            data = response.json()

        except requests.RequestException as error:
            logger.error(
                "Request failed for query '%s': %s",
                query,
                error,
            )
            break

        results = data.get("results", [])

        if not results:
            logger.info("No more results for query: %s", query)
            break

        collected.extend(results)

        logger.info(
            "Query '%s': retrieved %d/%d records",
            query,
            len(collected),
            max_results,
        )

        cursor = data.get("meta", {}).get("next_cursor")

        if not cursor:
            break

        # Small delay between requests.
        time.sleep(0.2)

    logger.info(
        "Finished query '%s': %d records",
        query,
        len(collected),
    )

    return collected


# --------------------------------------------------
# 6. Collect and deduplicate all search results
# --------------------------------------------------

def collect_papers():
    """Collect papers from all configured search queries."""

    queries = SEARCH_CONFIG["search_queries"]

    unique_papers = {}
    query_provenance = defaultdict(set)
    query_statistics = {}

    for query in queries:

        results = search_openalex(query)

        query_statistics[query] = {
            "records_retrieved": len(results)
        }

        for paper in results:

            paper_id = paper.get("id")

            if not paper_id:
                continue

            unique_papers[paper_id] = paper
            query_provenance[paper_id].add(query)

    # Add collection provenance without changing source fields.
    for paper_id, paper in unique_papers.items():
        paper["_collection"] = {
            "matched_queries": sorted(query_provenance[paper_id])
        }

    logger.info(
        "Total unique papers collected: %d",
        len(unique_papers),
    )

    return unique_papers, query_statistics


# --------------------------------------------------
# 7. Save raw papers as JSONL
# --------------------------------------------------

def save_papers(papers):
    """Save one JSON record per line."""

    with open(RAW_DATA_PATH, "w", encoding="utf-8") as file:

        for paper in papers.values():
            file.write(
                json.dumps(paper, ensure_ascii=False) + "\n"
            )

    logger.info("Saved papers to: %s", RAW_DATA_PATH)


# --------------------------------------------------
# 8. Save collection metadata
# --------------------------------------------------

def save_metadata(papers, query_statistics):
    """Save information about the data collection run."""

    metadata = {
        "project": "kg-agent",
        "source": "OpenAlex",
        "api_endpoint": BASE_URL,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "publication_year": SEARCH_CONFIG["publication_year"],
        "language": SEARCH_CONFIG.get("language"),
        "open_access_only": SEARCH_CONFIG.get("open_access_only"),
        "per_page": SEARCH_CONFIG.get("per_page"),
        "max_results_per_query": SEARCH_CONFIG.get(
            "max_results_per_query"
        ),
        "search_queries": SEARCH_CONFIG["search_queries"],
        "query_statistics": query_statistics,
        "unique_papers_collected": len(papers),
        "output_file": str(RAW_DATA_PATH.relative_to(PROJECT_ROOT)),
    }

    with open(METADATA_PATH, "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4, ensure_ascii=False)

    logger.info("Saved collection metadata to: %s", METADATA_PATH)


# --------------------------------------------------
# 9. Main execution
# --------------------------------------------------

def main():

    logger.info("Starting OpenAlex data collection")

    papers, query_statistics = collect_papers()

    if not papers:
        logger.warning("No papers were collected. No output files written.")
        return

    save_papers(papers)
    save_metadata(papers, query_statistics)

    logger.info("Data collection completed successfully.")
    logger.info("Unique papers: %d", len(papers))


if __name__ == "__main__":
    main()
