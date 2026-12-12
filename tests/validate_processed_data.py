
import logging
import json

import pandas as pd

from config.paths import resolve_path


# ==================================================
# 1. CONFIGURATION
# ==================================================

FILES = {
    "papers": "processed_papers",
    "authors": "processed_authors",
    "topics": "processed_topics",
    "authorships": "processed_authorships",
    "paper_topics": "processed_paper_topics",
    "citations": "processed_citations",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ==================================================
# 2. LOAD PROCESSED DATA
# ==================================================

def load_processed_data():

    datasets = {}

    for name, path_key in FILES.items():

        file_path = resolve_path(path_key)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Missing processed file: {file_path}"
            )

        datasets[name] = pd.read_parquet(file_path)

        logger.info(
            "%s loaded: %s records",
            name,
            len(datasets[name])
        )

    return datasets


# ==================================================
# 3. CHECK UNIQUE IDENTIFIERS
# ==================================================

def check_unique_ids(datasets):

    checks = []

    for dataset_name, column in [
        ("papers", "openalex_id"),
        ("authors", "openalex_id"),
        ("topics", "openalex_id"),
    ]:

        df = datasets[dataset_name]

        passed = (
            column in df.columns
            and df[column].notna().all()
            and not df[column].duplicated().any()
        )

        checks.append(passed)

        logger.info(
            "%s unique IDs: %s",
            dataset_name,
            "PASS" if passed else "FAIL"
        )

    return checks


# ==================================================
# 4. CHECK RELATIONSHIP REFERENCES
# ==================================================
def check_relationship_references(datasets):

    papers = set(datasets["papers"]["openalex_id"])
    authors = set(datasets["authors"]["openalex_id"])
    topics = set(datasets["topics"]["openalex_id"])

    authorships = datasets["authorships"]
    paper_topics = datasets["paper_topics"]
    citations = datasets["citations"]

    checks = []

    # Authorship references
    authorship_valid = (
        authorships["paper_openalex_id"].isin(papers).all()
        and authorships["author_openalex_id"].isin(authors).all()
    )

    checks.append(authorship_valid)

    logger.info(
        "Authorship references: %s",
        "PASS" if authorship_valid else "FAIL"
    )

    # Paper-topic references
    topic_valid = (
        paper_topics["paper_openalex_id"].isin(papers).all()
        and paper_topics["topic_openalex_id"].isin(topics).all()
    )

    checks.append(topic_valid)

    logger.info(
        "Paper-topic references: %s",
        "PASS" if topic_valid else "FAIL"
    )

    # Citation references
    citation_valid = (
        citations["source_paper_id"].isin(papers).all()
        and citations["target_paper_id"].isin(papers).all()
    )

    checks.append(citation_valid)

    logger.info(
        "Citation references: %s",
        "PASS" if citation_valid else "FAIL"
    )

    return checks


# ==================================================
# 5. CHECK DUPLICATE RELATIONSHIPS
# ==================================================

def check_duplicate_relationships(datasets):

    relationship_columns = {
        "authorships": [
            "paper_openalex_id",
            "author_openalex_id"
        ],
        "paper_topics": [
            "paper_openalex_id",
            "topic_openalex_id"
        ],
        "citations": [
            "source_paper_id",
            "target_paper_id"
        ]
    }

    checks = []

    for name, columns in relationship_columns.items():

        df = datasets[name]

        duplicates = df.duplicated(
            subset=columns
        ).sum()

        passed = duplicates == 0
        checks.append(passed)

        logger.info(
            "%s duplicate relationships: %s (%s)",
            name,
            duplicates,
            "PASS" if passed else "FAIL"
        )

    return checks


# ==================================================
# 6. CHECK CLASSIFICATION
# ==================================================

def check_classification(datasets):

    papers = datasets["papers"]

    if "classification_decision" not in papers.columns:
        logger.error("Missing classification_decision column")
        return False

    passed = (
        papers["classification_decision"] == "relevant"
    ).all()

    logger.info(
        "All papers classified as relevant: %s",
        "PASS" if passed else "FAIL"
    )

    return passed


# ==================================================
# 7. INFORMATIONAL SUMMARY
# ==================================================

def print_summary(datasets):

    logger.info("=" * 50)
    logger.info("PROCESSED DATA SUMMARY")
    logger.info("=" * 50)

    for name, df in datasets.items():

        logger.info(
            "%s: %s records",
            name,
            len(df)
        )

    missing_abstracts = (
        datasets["papers"]["abstract"].isna().sum()
    )

    logger.info(
        "Papers without abstracts: %s",
        missing_abstracts
    )

    logger.info("=" * 50)




def inspect_citation_columns(datasets):

    citations = datasets["citations"]

    logger.info("Citation dataset columns: %s", list(citations.columns))

    logger.info("First citation records:\n%s", citations.head(5).to_string(index=False))



# ==================================================
# 8. MAIN
# ==================================================

def main():

    logger.info("Starting processed-data integrity validation")

    datasets = load_processed_data()
    inspect_citation_columns(datasets)
    checks = []

    checks.extend(check_unique_ids(datasets))
    checks.extend(check_relationship_references(datasets))
    checks.extend(check_duplicate_relationships(datasets))
    checks.append(check_classification(datasets))

    print_summary(datasets)

    logger.info("=" * 50)

    if all(checks):

        logger.info("ALL INTEGRITY CHECKS PASSED")

    else:

        raise ValueError(
            "Processed-data integrity validation failed. "
            "Review the errors above."
        )


if __name__ == "__main__":
    main()
