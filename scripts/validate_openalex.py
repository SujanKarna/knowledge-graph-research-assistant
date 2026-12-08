
import json
import logging
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import yaml


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PATH_CONFIG_FILE = PROJECT_ROOT / "config" / "paths.yaml"

with PATH_CONFIG_FILE.open("r", encoding="utf-8") as file:
    PATH_CONFIG = yaml.safe_load(file)

PROJECT_PATHS = PATH_CONFIG["paths"]
PROJECT_FILES = PATH_CONFIG["files"]


def resolve_path(path_key):
    """Resolve a file path from paths.yaml."""
    return PROJECT_ROOT / PROJECT_FILES[path_key]


RAW_FILE = resolve_path("raw_papers")
VALIDATION_CONFIG_FILE = resolve_path("validation_config")
REPORT_FILE = resolve_path("validation_report")
INVALID_FILE = resolve_path("invalid_papers")


# ==================================================
# 2. LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger(__name__)


# ==================================================
# 3. LOAD VALIDATION CONFIGURATION
# ==================================================

def load_validation_config():

    if not VALIDATION_CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"Validation configuration not found: "
            f"{VALIDATION_CONFIG_FILE}"
        )

    with VALIDATION_CONFIG_FILE.open(
        "r", encoding="utf-8"
    ) as file:
        config = json.load(file)

    if "validation" not in config:
        raise ValueError(
            "Missing 'validation' section in validation_config.json"
        )

    validation = config["validation"]

    required_keys = [
        "publication_year",
        "allowed_types",
        "required_fields",
        "max_examples"
    ]

    for key in required_keys:
        if key not in validation:
            raise ValueError(
                f"Missing validation configuration: {key}"
            )

    year_range = validation["publication_year"]

    if (
        not isinstance(year_range.get("from"), int)
        or not isinstance(year_range.get("to"), int)
        or year_range["from"] > year_range["to"]
    ):
        raise ValueError("Invalid publication year range")

    if not validation["allowed_types"]:
        raise ValueError("allowed_types cannot be empty")

    if not isinstance(validation["max_examples"], int):
        raise ValueError("max_examples must be an integer")

    if validation["max_examples"] < 0:
        raise ValueError("max_examples cannot be negative")

    return validation


# ==================================================
# 4. ABSTRACT RECONSTRUCTION
# ==================================================

def reconstruct_abstract(inverted_index):
    """
    Reconstruct readable abstract text from the
    OpenAlex abstract_inverted_index.
    """

    if not isinstance(inverted_index, dict):
        return None

    positions = {}

    for word, indexes in inverted_index.items():

        if not isinstance(word, str):
            continue

        if not isinstance(indexes, list):
            continue

        for index in indexes:

            if (
                isinstance(index, int)
                and not isinstance(index, bool)
                and index >= 0
            ):
                positions[index] = word

    if not positions:
        return None

    return " ".join(
        positions[index]
        for index in sorted(positions)
    )


# ==================================================
# 5. VALIDATE INDIVIDUAL PAPER
# ==================================================

def validate_paper(paper, config):

    errors = []
    warnings = []
    info = []

    # Required fields
    for field in config["required_fields"]:

        value = paper.get(field)

        if value is None or value == "":
            errors.append(f"Missing required field: {field}")

    # OpenAlex ID
    paper_id = paper.get("id")

    if paper_id is not None:

        if not isinstance(paper_id, str) or not re.fullmatch(
            r"https://openalex\.org/W\d+",
            paper_id
        ):
            errors.append("Invalid OpenAlex ID format")

    # Title
    title = paper.get("title")

    if title is not None:

        if not isinstance(title, str) or not title.strip():
            errors.append("Invalid or empty title")

    # Publication year
    year = paper.get("publication_year")

    if year is not None:

        year_range = config["publication_year"]

        if (
            not isinstance(year, int)
            or isinstance(year, bool)
            or not year_range["from"] <= year <= year_range["to"]
        ):
            errors.append(
                f"Publication year outside allowed range: {year}"
            )

    # Publication type
    publication_type = paper.get("type")

    if publication_type is not None:

        if publication_type not in config["allowed_types"]:
            errors.append(
                f"Unsupported publication type: {publication_type}"
            )

    # Abstract
    if config.get("check_abstract", True):

        abstract = reconstruct_abstract(
            paper.get("abstract_inverted_index")
        )

        if not abstract:
            warnings.append("Missing or unusable abstract")

        elif len(abstract.split()) < 20:
            warnings.append(
                "Abstract contains fewer than 20 words"
            )

    # Authorships
    if config.get("check_authorships", True):

        authorships = paper.get("authorships")

        if not isinstance(authorships, list) or not authorships:
            warnings.append("Missing authorship information")

    # Topics
    if config.get("check_topics", True):

        topics = paper.get("topics")

        if not isinstance(topics, list) or not topics:
            warnings.append("Missing topic information")

    # Language
    if config.get("check_language", True):

        language = paper.get("language")
        expected = config.get("expected_language", "en")

        if not language:
            warnings.append("Missing language information")

        elif language != expected:
            errors.append(
                f"Unexpected language: {language}"
            )

    # Open Access
    if config.get("check_open_access", True):

        open_access = paper.get("open_access")

        if not isinstance(open_access, dict):
            warnings.append("Missing Open Access information")

        elif config.get("require_open_access", False):

            if open_access.get("is_oa") is not True:
                errors.append("Publication is not Open Access")

    # DOI
    if not paper.get("doi"):
        info.append("Missing DOI")

    return {
        "errors": errors,
        "warnings": warnings,
        "info": info
    }


# ==================================================
# 6. LOAD RAW DATA
# ==================================================

def load_papers():

    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Raw OpenAlex file not found: {RAW_FILE}"
        )

    papers = []
    malformed_records = []

    with RAW_FILE.open("r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                paper = json.loads(line)

                if not isinstance(paper, dict):
                    raise ValueError(
                        "JSON record is not an object"
                    )

                papers.append(paper)

            except (json.JSONDecodeError, ValueError) as error:

                malformed_records.append({
                    "line_number": line_number,
                    "error": str(error),
                    "raw_line": line.rstrip("\n")
                })

    return papers, malformed_records


# ==================================================
# 7. VALIDATE COMPLETE DATASET
# ==================================================

def validate_dataset(papers, malformed_records, config):

    seen_ids = set()

    valid_papers = []
    invalid_papers = []
    duplicate_papers = []

    error_counter = Counter()
    warning_counter = Counter()

    type_counter = Counter()
    year_counter = Counter()
    language_counter = Counter()

    missing_field_counter = Counter()

    abstract_available = 0
    abstract_missing = 0
    abstract_word_counts = []

    authors_available = 0
    authors_missing = 0

    topics_available = 0
    topics_missing = 0

    doi_available = 0
    doi_missing = 0

    open_access_available = 0
    open_access_missing = 0

    # Process every record
    for paper in papers:

        paper_id = paper.get("id")

        # Duplicate detection
        if paper_id and paper_id in seen_ids:

            duplicate_papers.append(paper)
            continue

        if paper_id:
            seen_ids.add(paper_id)

        result = validate_paper(paper, config)

        # Count errors and warnings
        for error in result["errors"]:
            error_counter[error] += 1

        for warning in result["warnings"]:
            warning_counter[warning] += 1

        # Required fields
        for field in config["required_fields"]:

            value = paper.get(field)

            if value is None or value == "":
                missing_field_counter[field] += 1

        # Publication types
        publication_type = paper.get("type")

        if publication_type:
            type_counter[publication_type] += 1

        # Publication years
        year = paper.get("publication_year")

        if isinstance(year, int) and not isinstance(year, bool):
            year_counter[year] += 1

        # Language
        language = paper.get("language")

        if language:
            language_counter[language] += 1

        # Abstract availability and word counts
        abstract = reconstruct_abstract(
            paper.get("abstract_inverted_index")
        )

        if abstract:

            abstract_available += 1

            abstract_word_counts.append(
                len(abstract.split())
            )

        else:
            abstract_missing += 1

        # Author availability
        authorships = paper.get("authorships")

        if isinstance(authorships, list) and authorships:
            authors_available += 1
        else:
            authors_missing += 1

        # Topic availability
        topics = paper.get("topics")

        if isinstance(topics, list) and topics:
            topics_available += 1
        else:
            topics_missing += 1

        # DOI availability
        if paper.get("doi"):
            doi_available += 1
        else:
            doi_missing += 1

        # Open Access metadata availability
        open_access = paper.get("open_access")

        if isinstance(open_access, dict):
            open_access_available += 1
        else:
            open_access_missing += 1

        # Classify record
        if result["errors"]:

            invalid_papers.append({
                **paper,
                "_validation": result
            })

        else:
            valid_papers.append(paper)

    return {
        "valid_papers": valid_papers,
        "invalid_papers": invalid_papers,
        "duplicate_papers": duplicate_papers,

        "error_counter": error_counter,
        "warning_counter": warning_counter,
        "missing_field_counter": missing_field_counter,

        "type_counter": type_counter,
        "year_counter": year_counter,
        "language_counter": language_counter,

        "abstract_available": abstract_available,
        "abstract_missing": abstract_missing,
        "abstract_word_counts": abstract_word_counts,

        "authors_available": authors_available,
        "authors_missing": authors_missing,

        "topics_available": topics_available,
        "topics_missing": topics_missing,

        "doi_available": doi_available,
        "doi_missing": doi_missing,

        "open_access_available": open_access_available,
        "open_access_missing": open_access_missing
    }


# ==================================================
# 8. GENERATE VALIDATION REPORT
# ==================================================

def generate_report(
    original_count,
    malformed_records,
    results,
    config
):

    valid_count = len(results["valid_papers"])
    invalid_count = len(results["invalid_papers"])
    duplicate_count = len(results["duplicate_papers"])

    unique_count = original_count - duplicate_count

    def percentage(count, total):

        if total == 0:
            return 0.0

        return round(count / total * 100, 2)

    word_counts = results["abstract_word_counts"]

    average_words = (
        round(sum(word_counts) / len(word_counts), 2)
        if word_counts else 0
    )

    minimum_words = min(word_counts) if word_counts else 0
    maximum_words = max(word_counts) if word_counts else 0

    report = {

        "project": PATH_CONFIG["project"]["name"],

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_file": str(RAW_FILE),

        # Dataset summary
        "summary": {

            "total_records_read": original_count,

            "malformed_json_records": len(malformed_records),

            "duplicate_records": duplicate_count,

            "unique_records": unique_count,

            "valid_records": valid_count,

            "invalid_records": invalid_count,

            "valid_percentage": percentage(
                valid_count, unique_count
            ),

            "invalid_percentage": percentage(
                invalid_count, unique_count
            )
        },

        # Publication types
        "publication_types": dict(
            results["type_counter"].most_common()
        ),

        # Publication years
        "publication_years": dict(
            sorted(results["year_counter"].items())
        ),

        # Languages
        "languages": dict(
            results["language_counter"].most_common()
        ),

        # Missing required fields
        "missing_required_fields": dict(
            results["missing_field_counter"].most_common()
        ),

        # Abstract quality
        "abstract_quality": {

            "available": results["abstract_available"],

            "missing_or_unusable": results["abstract_missing"],

            "availability_percentage": percentage(
                results["abstract_available"], unique_count
            ),

            "word_count": {

                "average": average_words,

                "minimum": minimum_words,

                "maximum": maximum_words
            }
        },

        # Metadata availability
        "metadata_availability": {

            "records_with_authors": results["authors_available"],

            "records_without_authors": results["authors_missing"],

            "authors_percentage": percentage(
                results["authors_available"], unique_count
            ),

            "records_with_topics": results["topics_available"],

            "records_without_topics": results["topics_missing"],

            "topics_percentage": percentage(
                results["topics_available"], unique_count
            ),

            "records_with_doi": results["doi_available"],

            "records_without_doi": results["doi_missing"],

            "doi_percentage": percentage(
                results["doi_available"], unique_count
            ),

            "records_with_open_access_metadata":
                results["open_access_available"],

            "records_without_open_access_metadata":
                results["open_access_missing"],

            "open_access_metadata_percentage": percentage(
                results["open_access_available"], unique_count
            )
        },

        # Validation errors
        "validation_errors": dict(
            results["error_counter"].most_common()
        ),

        # Validation warnings
        "validation_warnings": dict(
            results["warning_counter"].most_common()
        ),

        # Examples of malformed records
        "malformed_records": malformed_records[
            :config["max_examples"]
        ],

        # Examples of invalid records
        "invalid_record_examples": [

            {
                "id": paper.get("id"),

                "title": paper.get("title"),

                "errors": paper["_validation"]["errors"]
            }

            for paper in results["invalid_papers"][
                :config["max_examples"]
            ]
        ]
    }

    return report


# ==================================================
# 9. SAVE OUTPUTS
# ==================================================

def save_json_atomic(path, data):

    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    with temporary_path.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False
        )

    temporary_path.replace(path)


def save_jsonl_atomic(path, records):

    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    with temporary_path.open(
        "w", encoding="utf-8"
    ) as file:

        for record in records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                ) + "\n"
            )

    temporary_path.replace(path)


# ==================================================
# 10. MAIN
# ==================================================

def main():

    logger.info("Starting OpenAlex dataset validation")

    # Load configuration
    config = load_validation_config()

    # Load raw data
    logger.info("Loading raw OpenAlex records")

    papers, malformed_records = load_papers()

    logger.info("Records loaded: %s", len(papers))

    logger.info(
        "Malformed JSON records: %s",
        len(malformed_records)
    )

    # Validate
    logger.info("Validating publication metadata")

    results = validate_dataset(
        papers,
        malformed_records,
        config
    )

    # Generate report
    report = generate_report(
        len(papers),
        malformed_records,
        results,
        config
    )

    # Save outputs
    save_json_atomic(REPORT_FILE, report)

    save_jsonl_atomic(
        INVALID_FILE,
        results["invalid_papers"]
    )

    # Console summary
    summary = report["summary"]
    metadata = report["metadata_availability"]
    abstract = report["abstract_quality"]

    logger.info("----------------------------------------")
    logger.info("VALIDATION COMPLETED")
    logger.info("----------------------------------------")

    logger.info(
        "Total records: %s",
        summary["total_records_read"]
    )

    logger.info(
        "Unique records: %s",
        summary["unique_records"]
    )

    logger.info(
        "Duplicates: %s",
        summary["duplicate_records"]
    )

    logger.info(
        "Valid records: %s",
        summary["valid_records"]
    )

    logger.info(
        "Invalid records: %s",
        summary["invalid_records"]
    )

    logger.info(
        "Malformed JSON: %s",
        summary["malformed_json_records"]
    )

    logger.info(
        "Abstract availability: %s%%",
        abstract["availability_percentage"]
    )

    logger.info(
        "Average abstract words: %s",
        abstract["word_count"]["average"]
    )

    logger.info(
        "Author availability: %s%%",
        metadata["authors_percentage"]
    )

    logger.info(
        "Topic availability: %s%%",
        metadata["topics_percentage"]
    )

    logger.info(
        "DOI availability: %s%%",
        metadata["doi_percentage"]
    )

    logger.info("----------------------------------------")

    logger.info("Report saved: %s", REPORT_FILE)

    logger.info("Invalid records saved: %s", INVALID_FILE)

    logger.info("----------------------------------------")


if __name__ == "__main__":
    main()
