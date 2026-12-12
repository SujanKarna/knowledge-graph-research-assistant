
import json
import logging
import math

import pandas as pd

from config.paths import resolve_path
from graph.connection import get_driver, NEO4J_DATABASE


# ==================================================
# 1. CONFIGURATION
# ==================================================

BATCH_SIZE = 500

DATASET_FILES = {
    "papers": "processed_papers",
    "authors": "processed_authors",
    "topics": "processed_topics",
    "authorships": "processed_authorships",
    "paper_topics": "processed_paper_topics",
    "citations": "processed_citations",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger(__name__)


# ==================================================
# 2. LOAD PROCESSED DATA
# ==================================================

def load_datasets():

    datasets = {}

    for name, path_key in DATASET_FILES.items():

        file_path = resolve_path(path_key)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Processed dataset not found: {file_path}"
            )

        datasets[name] = pd.read_parquet(file_path)

        logger.info(
            "Loaded %s: %s records",
            name,
            len(datasets[name])
        )

    return datasets


# ==================================================
# 3. DATA NORMALIZATION
# ==================================================

def normalize_value(value):
    """
    Convert pandas/numpy values into Neo4j-compatible
    Python values.
    """

    if value is None:
        return None

    # Convert NumPy scalar values to Python values.
    if hasattr(value, "item"):
        value = value.item()

    # Convert NaN to None.
    if isinstance(value, float) and math.isnan(value):
        return None

    return value


def parse_json_list(value):
    """
    Decode JSON strings representing lists.

    Neo4j supports lists of primitive values as
    properties, but not nested dictionaries/lists.
    """

    if value is None:
        return []

    if isinstance(value, float) and math.isnan(value):
        return []

    if isinstance(value, str):

        if not value.strip():
            return []

        value = json.loads(value)

    if not isinstance(value, list):
        raise ValueError(
            f"Expected a JSON list, got {type(value).__name__}"
        )

    return [
        normalize_value(item)
        for item in value
        if item is not None
    ]


def dataframe_to_records(df):

    records = df.to_dict(orient="records")

    return [
        {
            key: normalize_value(value)
            for key, value in record.items()
        }
        for record in records
    ]


def prepare_papers(df):

    records = dataframe_to_records(df)

    for paper in records:

        paper["labels"] = parse_json_list(
            paper.get("labels")
        )

    return records


def prepare_authorships(df):

    records = dataframe_to_records(df)

    list_fields = [
        "institution_ids",
        "institution_names",
        "countries",
        "raw_affiliation_strings",
    ]

    for record in records:

        for field in list_fields:

            record[field] = parse_json_list(
                record.get(field)
            )

    return records


def prepare_simple_records(df):

    return dataframe_to_records(df)


# ==================================================
# 4. BATCH PROCESSING
# ==================================================

def batches(records, batch_size=BATCH_SIZE):

    for start in range(0, len(records), batch_size):

        yield records[start:start + batch_size]


def execute_batched(session, query, records):

    total_processed = 0

    for batch in batches(records):

        if not batch:
            continue

        def transaction(tx, rows):

            result = tx.run(
                query,
                rows=rows
            )

            summary = result.consume()

            return summary.counters

        counters = session.execute_write(
            transaction,
            batch
        )

        total_processed += len(batch)

    return total_processed


# ==================================================
# 5. IMPORT NODES
# ==================================================

def import_papers(session, papers):

    query = """
    UNWIND $rows AS row

    MERGE (p:Paper {
        openalex_id: row.openalex_id
    })

    SET p += row
    """

    return execute_batched(
        session,
        query,
        papers
    )


def import_authors(session, authors):

    query = """
    UNWIND $rows AS row

    MERGE (a:Author {
        openalex_id: row.openalex_id
    })

    SET a += row
    """

    return execute_batched(
        session,
        query,
        authors
    )


def import_topics(session, topics):

    query = """
    UNWIND $rows AS row

    MERGE (t:Topic {
        openalex_id: row.openalex_id
    })

    SET t += row
    """

    return execute_batched(
        session,
        query,
        topics
    )


def import_research_labels(session, papers):

    unique_labels = sorted({
        label
        for paper in papers
        for label in paper["labels"]
        if isinstance(label, str) and label.strip()
    })

    records = [
        {"name": label}
        for label in unique_labels
    ]

    query = """
    UNWIND $rows AS row

    MERGE (r:ResearchLabel {
        name: row.name
    })
    """

    imported = execute_batched(
        session,
        query,
        records
    )

    return imported, records


# ==================================================
# 6. IMPORT RELATIONSHIPS
# ==================================================

def import_authorships(session, authorships):

    query = """
    UNWIND $rows AS row

    MATCH (p:Paper {
        openalex_id: row.paper_openalex_id
    })

    MATCH (a:Author {
        openalex_id: row.author_openalex_id
    })

    MERGE (p)-[r:WRITTEN_BY]->(a)

    SET r.author_position = row.author_position,
        r.is_corresponding = row.is_corresponding,
        r.institution_ids = row.institution_ids,
        r.institution_names = row.institution_names,
        r.countries = row.countries,
        r.raw_affiliation_strings = row.raw_affiliation_strings
    """

    return execute_batched(
        session,
        query,
        authorships
    )


def import_paper_topics(session, paper_topics):

    query = """
    UNWIND $rows AS row

    MATCH (p:Paper {
        openalex_id: row.paper_openalex_id
    })

    MATCH (t:Topic {
        openalex_id: row.topic_openalex_id
    })

    MERGE (p)-[r:HAS_TOPIC]->(t)

    SET r.score = row.score
    """

    return execute_batched(
        session,
        query,
        paper_topics
    )


def import_paper_labels(session, papers):

    relationships = []

    for paper in papers:

        for label in paper["labels"]:

            if isinstance(label, str) and label.strip():

                relationships.append({
                    "paper_openalex_id": paper["openalex_id"],
                    "label_name": label
                })

    query = """
    UNWIND $rows AS row

    MATCH (p:Paper {
        openalex_id: row.paper_openalex_id
    })

    MATCH (r:ResearchLabel {
        name: row.label_name
    })

    MERGE (p)-[:HAS_LABEL]->(r)
    """

    return execute_batched(
        session,
        query,
        relationships
    )


def import_citations(session, citations):

    query = """
    UNWIND $rows AS row

    MATCH (source:Paper {
        openalex_id: row.source_paper_id
    })

    MATCH (target:Paper {
        openalex_id: row.target_paper_id
    })

    MERGE (source)-[:CITES]->(target)
    """

    return execute_batched(
        session,
        query,
        citations
    )


# ==================================================
# 7. MAIN IMPORT PIPELINE
# ==================================================

def main():

    logger.info("=" * 60)
    logger.info("OPENALEX KNOWLEDGE GRAPH IMPORT")
    logger.info("=" * 60)

    # Load datasets
    datasets = load_datasets()

    # Prepare records
    logger.info("Preparing records for Neo4j")

    papers = prepare_papers(
        datasets["papers"]
    )

    authors = prepare_simple_records(
        datasets["authors"]
    )

    topics = prepare_simple_records(
        datasets["topics"]
    )

    authorships = prepare_authorships(
        datasets["authorships"]
    )

    paper_topics = prepare_simple_records(
        datasets["paper_topics"]
    )

    citations = prepare_simple_records(
        datasets["citations"]
    )

    logger.info("Record preparation completed")

    # Connect to Neo4j
    driver = get_driver()

    try:

        driver.verify_connectivity()

        with driver.session(
            database=NEO4J_DATABASE
        ) as session:

            # Import nodes first
            logger.info("Importing Paper nodes")

            paper_count = import_papers(
                session,
                papers
            )

            logger.info("Importing Author nodes")

            author_count = import_authors(
                session,
                authors
            )

            logger.info("Importing Topic nodes")

            topic_count = import_topics(
                session,
                topics
            )

            logger.info("Importing ResearchLabel nodes")

            label_count, label_records = (
                import_research_labels(
                    session,
                    papers
                )
            )

            # Import relationships
            logger.info("Importing WRITTEN_BY relationships")

            authorship_count = import_authorships(
                session,
                authorships
            )

            logger.info("Importing HAS_TOPIC relationships")

            paper_topic_count = import_paper_topics(
                session,
                paper_topics
            )

            logger.info("Importing HAS_LABEL relationships")

            label_relationship_count = import_paper_labels(
                session,
                papers
            )

            logger.info("Importing CITES relationships")

            citation_count = import_citations(
                session,
                citations
            )

        # Summary
        logger.info("=" * 60)
        logger.info("GRAPH IMPORT COMPLETED")
        logger.info("=" * 60)

        logger.info("Paper nodes: %s", paper_count)
        logger.info("Author nodes: %s", author_count)
        logger.info("Topic nodes: %s", topic_count)
        logger.info("ResearchLabel nodes: %s", label_count)

        logger.info("WRITTEN_BY: %s", authorship_count)
        logger.info("HAS_TOPIC: %s", paper_topic_count)
        logger.info("HAS_LABEL: %s", label_relationship_count)
        logger.info("CITES: %s", citation_count)

        logger.info("=" * 60)

    finally:

        # Close only after the entire import is finished.
        from graph.connection import close_driver

        close_driver()


if __name__ == "__main__":
    main()
