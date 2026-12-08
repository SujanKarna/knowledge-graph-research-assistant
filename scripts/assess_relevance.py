
import json
import logging
import os
import re
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import yaml


# --------------------------------------------------
# 1. Load central path configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PATH_CONFIG_FILE = PROJECT_ROOT / "config" / "paths.yaml"

with PATH_CONFIG_FILE.open("r", encoding="utf-8") as file:
    PATH_CONFIG = yaml.safe_load(file)

PROJECT_FILES = PATH_CONFIG["files"]


def resolve_path(key):
    """Resolve a configured project file path."""
    return PROJECT_ROOT / PROJECT_FILES[key]


RAW_FILE = resolve_path("raw_papers")
CONFIG_FILE = resolve_path("relevance_config")
OUTPUT_FILE = resolve_path("assessed_papers")
REPORT_FILE = resolve_path("relevance_report")


# --------------------------------------------------
# 2. Logging
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# 3. Load relevance configuration
# --------------------------------------------------

def load_config():
    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# 4. Reconstruct OpenAlex abstract
# --------------------------------------------------

def reconstruct_abstract(inverted_index):
    """
    Convert OpenAlex abstract inverted index into text.

    Example:
    {
        "Knowledge": [0],
        "graphs": [1],
        "are": [2],
        "useful": [3]
    }
    """

    if not isinstance(inverted_index, dict):
        return ""

    words = []

    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue

        for position in positions:
            if isinstance(position, int) and position >= 0:
                words.append((position, word))

    words.sort(key=lambda item: item[0])

    return " ".join(word for _, word in words)


# --------------------------------------------------
# 5. Keyword matching
# --------------------------------------------------

def contains_keyword(text, keyword):
    """
    Match a complete word or phrase, ignoring case.
    Multiple spaces in a keyword are treated flexibly.
    """

    if not text or not keyword:
        return False

    escaped = re.escape(keyword.strip())
    escaped = re.sub(r"\\\s+", r"\\s+", escaped)

    pattern = rf"(?<!\w){escaped}(?!\w)"

    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def calculate_keyword_score(text, keywords, weight):
    """
    Score each configured keyword at most once per text.
    """

    matched = []

    for keyword in keywords:
        if contains_keyword(text, keyword):
            matched.append(keyword)

    return len(matched) * weight, matched


# --------------------------------------------------
# 6. Assess one paper
# --------------------------------------------------

def assess_paper(paper, config):

    scoring = config["scoring"]
    categories = config["categories"]
    gate_config = config["relevance_gate"]

    title = paper.get("title") or ""

    abstract = reconstruct_abstract(
        paper.get("abstract_inverted_index")
    )

    title_weight = scoring["title_weight"]
    abstract_weight = scoring["abstract_weight"]

    # Combine title and abstract for the relevance gate.
    gate_title_score, gate_title_matches = calculate_keyword_score(
        title,
        gate_config["terms"],
        title_weight
    )

    gate_abstract_score, gate_abstract_matches = calculate_keyword_score(
        abstract,
        gate_config["terms"],
        abstract_weight
    )

    gate_score = gate_title_score + gate_abstract_score

    # Calculate individual research category scores.
    category_results = {}
    candidate_labels = []
    assigned_labels = []

    total_score = 0

    if gate_score >= gate_config["minimum_score"]:

        for category, keywords in categories.items():

            title_score, title_matches = calculate_keyword_score(
                title,
                keywords,
                title_weight
            )

            abstract_score, abstract_matches = calculate_keyword_score(
                abstract,
                keywords,
                abstract_weight
            )

            category_score = title_score + abstract_score
            total_score += category_score

            if category_score > 0:
                candidate_labels.append(category)

            if category_score >= scoring["minimum_label_score"]:
                assigned_labels.append(category)

            category_results[category] = {
                "score": category_score,
                "title_matches": title_matches,
                "abstract_matches": abstract_matches
            }

    # Make the preliminary curation decision.
    if (
        gate_score >= gate_config["minimum_score"]
        and total_score >= scoring["relevant_min_score"]
    ):
        decision = "relevant"

    elif (
        gate_score >= gate_config["minimum_score"]
        and total_score >= scoring["review_min_score"]
    ):
        decision = "needs_review"

    else:
        decision = "not_relevant"

    return {
        "core_relevance_score": gate_score,
        "core_relevance_matches": {
            "title": gate_title_matches,
            "abstract": gate_abstract_matches
        },
        "total_relevance_score": total_score,
        "candidate_labels": candidate_labels,
        "labels": assigned_labels,
        "category_scores": category_results,
        "decision": decision,
        "abstract_available": bool(abstract),
        "abstract_word_count": len(abstract.split())
    }


# --------------------------------------------------
# 7. Process the complete dataset
# --------------------------------------------------

def assess_dataset(config):

    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Raw dataset not found: {RAW_FILE}"
        )

    records = []
    malformed_records = 0

    logger.info("Loading raw OpenAlex dataset")

    with RAW_FILE.open("r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                paper = json.loads(line)

                if not isinstance(paper, dict):
                    raise ValueError("Record is not a JSON object")

                records.append(paper)

            except (json.JSONDecodeError, ValueError) as error:
                malformed_records += 1
                logger.warning(
                    "Skipping malformed record at line %s: %s",
                    line_number,
                    error
                )

    logger.info("Records loaded: %s", len(records))
    logger.info("Malformed records: %s", malformed_records)

    assessed_records = []

    for index, paper in enumerate(records, start=1):

        assessment = assess_paper(paper, config)

        # Preserve original OpenAlex metadata.
        # Add our classification as a separate field.
        assessed_paper = dict(paper)
        assessed_paper["classification"] = assessment

        assessed_records.append(assessed_paper)

        if index % 100 == 0:
            logger.info(
                "Assessed %s / %s papers",
                index,
                len(records)
            )

    return assessed_records, malformed_records


# --------------------------------------------------
# 8. Generate classification report
# --------------------------------------------------

def generate_report(assessed_records, malformed_records, config):

    decision_counts = Counter()
    label_counts = Counter()
    year_counts = Counter()
    type_counts = Counter()

    abstract_available = 0
    abstract_word_counts = []

    examples = {
        "relevant": [],
        "needs_review": [],
        "not_relevant": []
    }

    max_examples = config["scoring"]["max_examples_per_decision"]

    for paper in assessed_records:

        classification = paper["classification"]

        decision = classification["decision"]
        decision_counts[decision] += 1

        for label in classification["labels"]:
            label_counts[label] += 1

        year = paper.get("publication_year")
        if year is not None:
            year_counts[str(year)] += 1

        work_type = paper.get("type") or "unknown"
        type_counts[work_type] += 1

        if classification["abstract_available"]:
            abstract_available += 1
            abstract_word_counts.append(
                classification["abstract_word_count"]
            )

        if len(examples[decision]) < max_examples:
            examples[decision].append({
                "id": paper.get("id"),
                "title": paper.get("title"),
                "year": year,
                "labels": classification["labels"],
                "score": classification["total_relevance_score"]
            })

    total = len(assessed_records)

    average_abstract_words = (
        round(
            sum(abstract_word_counts) / len(abstract_word_counts),
            2
        )
        if abstract_word_counts else 0
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "Configurable keyword-based classification",
        "total_records": total,
        "malformed_records": malformed_records,
        "decision_counts": dict(decision_counts),
        "label_counts": dict(label_counts),
        "abstract_statistics": {
            "available": abstract_available,
            "missing": total - abstract_available,
            "availability_percentage": round(
                abstract_available / total * 100, 2
            ) if total else 0,
            "average_word_count": average_abstract_words
        },
        "publication_year_distribution": dict(
            sorted(year_counts.items())
        ),
        "publication_type_distribution": dict(type_counts),
        "examples": examples
    }


# --------------------------------------------------
# 9. Save files safely
# --------------------------------------------------

def save_jsonl(records, output_path):

    output_path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_path.parent,
            delete=False
        ) as temp_file:

            temp_path = Path(temp_file.name)

            for record in records:
                temp_file.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

        os.replace(temp_path, output_path)

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def save_json(data, output_path):

    output_path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_path.parent,
            delete=False
        ) as temp_file:

            temp_path = Path(temp_file.name)

            json.dump(
                data,
                temp_file,
                indent=4,
                ensure_ascii=False
            )

        os.replace(temp_path, output_path)

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


# --------------------------------------------------
# 10. Main execution
# --------------------------------------------------

def main():

    logger.info("Starting paper relevance assessment")

    config = load_config()

    assessed_records, malformed_records = assess_dataset(config)

    report = generate_report(
        assessed_records,
        malformed_records,
        config
    )

    save_jsonl(assessed_records, OUTPUT_FILE)
    save_json(report, REPORT_FILE)

    logger.info("----------------------------------------")
    logger.info("RELEVANCE ASSESSMENT COMPLETED")
    logger.info("----------------------------------------")

    logger.info("Total papers: %s", report["total_records"])
    logger.info("Decision counts: %s", report["decision_counts"])
    logger.info("Label counts: %s", report["label_counts"])

    logger.info("Assessed papers saved: %s", OUTPUT_FILE)
    logger.info("Relevance report saved: %s", REPORT_FILE)


if __name__ == "__main__":
    main()
