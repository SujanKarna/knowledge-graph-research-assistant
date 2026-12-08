
"""
Download research publications from OpenAlex.

Features:
- Multiple configurable search queries
- Publication year, language, and open-access filters
- Configurable OpenAlex work types
- Cursor-based pagination
- Automatic retries for temporary API failures
- Deduplication using OpenAlex Work IDs
- Query provenance tracking
- JSONL output and collection metadata
- Configuration validation
- Temporary output files to protect existing datasets

Run from the project root:

    python scripts/download_openalex.py
"""

import json
import logging
import os
import re
import time

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Bootstrap path: required to locate paths.yaml initially.
PATHS_CONFIG_FILE = PROJECT_ROOT / "config" / "paths.yaml"

if not PATHS_CONFIG_FILE.exists():
    raise FileNotFoundError(
        f"Paths configuration not found: {PATHS_CONFIG_FILE}"
    )

with open(PATHS_CONFIG_FILE, "r", encoding="utf-8") as file:
    PATH_CONFIG = yaml.safe_load(file) or {}

PROJECT_NAME = PATH_CONFIG.get("project", {}).get(
    "name", "kg-agent"
)

CONFIG_DIR = PROJECT_ROOT / PATH_CONFIG["paths"]["config"]

SEARCH_CONFIG_FILE = CONFIG_DIR / "search_config.json"

if not SEARCH_CONFIG_FILE.exists():
    raise FileNotFoundError(
        f"Search configuration not found: {SEARCH_CONFIG_FILE}"
    )

with open(SEARCH_CONFIG_FILE, "r", encoding="utf-8") as file:
    SEARCH_CONFIG = json.load(file)


def resolve_project_path(relative_path):
    """Resolve a configured path relative to the project root."""
    return PROJECT_ROOT / relative_path


# Output paths are read from paths.yaml.
RAW_DATA_PATH = resolve_project_path(
    PATH_CONFIG["files"]["raw_papers"]
)

METADATA_PATH = resolve_project_path(
    PATH_CONFIG["files"]["collection_metadata"]
)

RAW_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
METADATA_PATH.parent.mkdir(parents=True, exist_ok=True)


# ==================================================
# 2. ENVIRONMENT VARIABLES
# ==================================================

load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("OPENALEX_API_KEY")

if not API_KEY:
    raise ValueError(
        "OPENALEX_API_KEY not found. "
        "Check the .env file in the project root."
    )

# Optional contact email for API identification.
MAILTO = os.getenv("OPENALEX_MAILTO")


# ==================================================
# 3. LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


# ==================================================
# 4. OPENALEX API CONFIGURATION
# ==================================================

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
        status=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods={"GET"},
        respect_retry_after_header=True,
    )

    adapter = HTTPAdapter(
        max_retries=retry_strategy
    )

    session = requests.Session()

    session.mount("https://", adapter)

    return session


SESSION = create_session()


# ==================================================
# 5. CONFIGURATION VALIDATION
# ==================================================

def validate_config():
    """Validate search and path configurations."""

    # Validate search queries.
    queries = SEARCH_CONFIG.get("search_queries")

    if (
        not isinstance(queries, list)
        or not queries
        or not all(
            isinstance(query, str) and query.strip()
            for query in queries
        )
    ):
        raise ValueError(
            "search_queries must be a non-empty list of strings."
        )

    # Validate publication years.
    publication_year = SEARCH_CONFIG.get(
        "publication_year", {}
    )

    year_from = publication_year.get("from")
    year_to = publication_year.get("to")

    if (
        not isinstance(year_from, int)
        or isinstance(year_from, bool)
        or not isinstance(year_to, int)
        or isinstance(year_to, bool)
    ):
        raise ValueError(
            "Publication years must be integers."
        )

    if year_from < 1900 or year_from > year_to:
        raise ValueError(
            "Invalid publication year range."
        )

    # Validate pagination.
    per_page = SEARCH_CONFIG.get("per_page", 100)
    max_results = SEARCH_CONFIG.get(
        "max_results_per_query", 100
    )

    if (
        not isinstance(per_page, int)
        or isinstance(per_page, bool)
        or not 1 <= per_page <= 100
    ):
        raise ValueError(
            "per_page must be an integer between 1 and 100."
        )

    if (
        not isinstance(max_results, int)
        or isinstance(max_results, bool)
        or max_results < 1
    ):
        raise ValueError(
            "max_results_per_query must be a positive integer."
        )

    # Validate request delay.
    delay = SEARCH_CONFIG.get(
        "request_delay_seconds", 1.0
    )

    if (
        not isinstance(delay, (int, float))
        or isinstance(delay, bool)
        or delay < 0
    ):
        raise ValueError(
            "request_delay_seconds must be non-negative."
        )

    # Validate language.
    language = SEARCH_CONFIG.get("language")

    if language is not None:
        if not isinstance(language, str) or not language.strip():
            raise ValueError(
                "language must be a non-empty string or null."
            )

    # Validate open-access setting.
    if not isinstance(
        SEARCH_CONFIG.get("open_access_only", False), bool
    ):
        raise ValueError(
            "open_access_only must be true or false."
        )

    # Validate work types.
    work_types = SEARCH_CONFIG.get("work_types")

    if not isinstance(work_types, list) or not work_types:
        raise ValueError(
            "work_types must be a non-empty list."
        )

    for work_type in work_types:
        if (
            not isinstance(work_type, str)
            or not re.fullmatch(r"[a-z-]+", work_type)
        ):
            raise ValueError(
                f"Invalid OpenAlex work type: {work_type}"
            )

    if len(work_types) != len(set(work_types)):
        raise ValueError(
            "work_types contains duplicate values."
        )

    # Validate output paths.
    required_files = [
        "raw_papers",
        "collection_metadata",
    ]

    for key in required_files:
        if not PATH_CONFIG.get("files", {}).get(key):
            raise ValueError(
                f"Missing '{key}' in paths.yaml."
            )


# ==================================================
# 6. BUILD OPENALEX FILTERS
# ==================================================

def build_filters():
    """Build OpenAlex API filters from search_config.json."""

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

    work_types = SEARCH_CONFIG["work_types"]

    # OR between publication types.
    filters.append(
        f"type:{'|'.join(work_types)}"
    )

    return ",".join(filters)


# ==================================================
# 7. SEARCH OPENALEX WITH CURSOR PAGINATION
# ==================================================

def search_openalex(query):
    """
    Retrieve publications for one search query.

    Returns:
        tuple:
            list of retrieved publications
            query collection statistics
    """

    per_page = SEARCH_CONFIG.get("per_page", 100)
    max_results = SEARCH_CONFIG.get(
        "max_results_per_query", 100
    )

    request_delay = SEARCH_CONFIG.get(
        "request_delay_seconds", 1.0
    )

    filters = build_filters()

    cursor = "*"
    collected = []
    page_count = 0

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

        if MAILTO:
            params["mailto"] = MAILTO

        try:
            response = SESSION.get(
                BASE_URL,
                params=params,
                timeout=60,
            )

            response.raise_for_status()

            data = response.json()

        except (requests.RequestException, ValueError) as error:

            logger.exception(
                "OpenAlex request failed for query: %s",
                query,
            )

            raise RuntimeError(
                f"Collection failed for query: {query}"
            ) from error

        if not isinstance(data, dict):
            raise RuntimeError(
                f"Unexpected API response for query: {query}"
            )

        results = data.get("results", [])

        if not isinstance(results, list):
            raise RuntimeError(
                f"Invalid results returned for query: {query}"
            )

        if not results:
            logger.info(
                "No more results for query: %s",
                query,
            )
            break

        collected.extend(results)

        page_count += 1

        logger.info(
            "Query '%s': retrieved %d/%d records",
            query,
            len(collected),
            max_results,
        )

        cursor = data.get("meta", {}).get("next_cursor")

        if not cursor:
            break

        time.sleep(request_delay)

    statistics = {
        "records_retrieved": len(collected),
        "pages_retrieved": page_count,
    }

    logger.info(
        "Finished query '%s': %d records",
        query,
        len(collected),
    )

    return collected, statistics


# ==================================================
# 8. COLLECT AND DEDUPLICATE PUBLICATIONS
# ==================================================

def collect_papers():
    """Collect publications from all configured queries."""

    queries = SEARCH_CONFIG["search_queries"]

    unique_papers = {}
    query_provenance = defaultdict(set)
    query_statistics = {}

    for query in queries:

        results, statistics = search_openalex(query)

        query_statistics[query] = statistics

        for paper in results:

            paper_id = paper.get("id")

            if not paper_id:
                logger.warning(
                    "Skipping record without OpenAlex ID."
                )
                continue

            # Preserve the first retrieved version.
            unique_papers.setdefault(paper_id, paper)

            # Track every query that found this publication.
            query_provenance[paper_id].add(query)

    # Add provenance without changing original OpenAlex fields.
    for paper_id, paper in unique_papers.items():

        paper["_collection"] = {
            "matched_queries": sorted(
                query_provenance[paper_id]
            )
        }

    logger.info(
        "Total unique publications: %d",
        len(unique_papers),
    )

    return unique_papers, query_statistics


# ==================================================
# 9. PREPARE COLLECTION METADATA
# ==================================================

def build_metadata(papers, query_statistics):
    """Build metadata describing the collection."""

    type_distribution = defaultdict(int)

    for paper in papers.values():
        type_distribution[paper.get("type", "unknown")] += 1

    total_retrieved = sum(
        stats["records_retrieved"]
        for stats in query_statistics.values()
    )

    metadata = {
        "project": PROJECT_NAME,
        "source": "OpenAlex",
        "api_endpoint": BASE_URL,

        "collection_status": "completed",

        "retrieved_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "publication_year": SEARCH_CONFIG["publication_year"],

        "language": SEARCH_CONFIG.get("language"),

        "open_access_only": SEARCH_CONFIG.get(
            "open_access_only", False
        ),

        "work_types": SEARCH_CONFIG["work_types"],

        "per_page": SEARCH_CONFIG.get("per_page", 100),

        "max_results_per_query": SEARCH_CONFIG.get(
            "max_results_per_query", 100
        ),

        "request_delay_seconds": SEARCH_CONFIG.get(
            "request_delay_seconds", 1.0
        ),

        "search_queries": SEARCH_CONFIG["search_queries"],

        "query_statistics": query_statistics,

        "total_records_retrieved_before_deduplication": (
            total_retrieved
        ),

        "unique_papers_collected": len(papers),

        "duplicate_records_removed": (
            total_retrieved - len(papers)
        ),

        "publication_type_distribution": dict(
            type_distribution
        ),

        "output_file": str(
            RAW_DATA_PATH.relative_to(PROJECT_ROOT)
        ),
    }

    return metadata


# ==================================================
# 10. SAVE OUTPUT FILES SAFELY
# ==================================================

def save_outputs(papers, metadata):
    """
    Write both outputs to temporary files first.

    Existing files are replaced only after both temporary
    files have been written successfully.
    """

    raw_temp_path = RAW_DATA_PATH.with_name(
        RAW_DATA_PATH.name + ".tmp"
    )

    metadata_temp_path = METADATA_PATH.with_name(
        METADATA_PATH.name + ".tmp"
    )

    try:

        # Write raw JSONL.
        with open(
            raw_temp_path,
            "w",
            encoding="utf-8",
        ) as file:

            for paper in papers.values():

                file.write(
                    json.dumps(
                        paper,
                        ensure_ascii=False,
                    ) + "\n"
                )

        # Write collection metadata.
        with open(
            metadata_temp_path,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                metadata,
                file,
                indent=4,
                ensure_ascii=False,
            )

        # Replace existing outputs after successful writes.
        os.replace(raw_temp_path, RAW_DATA_PATH)

        os.replace(metadata_temp_path, METADATA_PATH)

    finally:

        if raw_temp_path.exists():
            raw_temp_path.unlink()

        if metadata_temp_path.exists():
            metadata_temp_path.unlink()

    logger.info("Saved raw papers: %s", RAW_DATA_PATH)

    logger.info(
        "Saved collection metadata: %s",
        METADATA_PATH,
    )


# ==================================================
# 11. MAIN EXECUTION
# ==================================================

def main():

    logger.info("Starting OpenAlex collection")
    logger.info("Project: %s", PROJECT_NAME)

    validate_config()

    logger.info(
        "Publication years: %s",
        SEARCH_CONFIG["publication_year"],
    )

    logger.info(
        "Publication types: %s",
        SEARCH_CONFIG["work_types"],
    )

    logger.info(
        "Number of search queries: %d",
        len(SEARCH_CONFIG["search_queries"]),
    )

    # Collect all queries.
    # Any failed query stops the collection.
    papers, query_statistics = collect_papers()

    if not papers:
        raise RuntimeError(
            "No publications were collected. "
            "Existing output files were preserved."
        )

    # Prepare metadata.
    metadata = build_metadata(
        papers,
        query_statistics,
    )

    # Save outputs.
    save_outputs(
        papers,
        metadata,
    )

    logger.info("----------------------------------------")
    logger.info("Collection completed successfully.")
    logger.info("Unique publications: %d", len(papers))
    logger.info("Publication types: %s", metadata[
        "publication_type_distribution"
    ])
    logger.info("Output: %s", RAW_DATA_PATH)
    logger.info("----------------------------------------")


if __name__ == "__main__":
    try:
        main()

    except Exception:
        logger.exception("OpenAlex collection failed.")
        raise
