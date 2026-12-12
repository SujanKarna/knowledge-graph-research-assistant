
import json
import logging
from pathlib import Path

import pandas as pd

from config.paths import resolve_path, resolve_directory


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def reconstruct_abstract(inverted_index):
    """Reconstruct an abstract from OpenAlex's inverted index."""

    if not inverted_index:
        return None

    positions = {}

    for word, indexes in inverted_index.items():
        for index in indexes:
            positions[index] = word

    if not positions:
        return None

    return " ".join(
        positions[index]
        for index in sorted(positions)
    )


def load_relevant_papers():
    """Load only papers classified as relevant."""

    file_path = resolve_path("assessed_papers")

    if not file_path.exists():
        raise FileNotFoundError(
            f"Assessed papers file not found: {file_path}"
        )

    papers = []

    with file_path.open("r", encoding="utf-8") as file:

        for line in file:

            if not line.strip():
                continue

            paper = json.loads(line)

            classification = paper.get("classification", {})

            if classification.get("decision") == "relevant":
                papers.append(paper)

    logger.info("Relevant papers loaded: %d", len(papers))

    return papers


def process_papers(papers):
    """Extract normalized paper records."""

    records = []

    for paper in papers:

        records.append({
            "openalex_id": paper.get("id"),
            "title": paper.get("title"),
            "doi": paper.get("doi"),
            "publication_year": paper.get("publication_year"),
            "publication_date": paper.get("publication_date"),
            "language": paper.get("language"),
            "type": paper.get("type"),
            "abstract": reconstruct_abstract(
                paper.get("abstract_inverted_index")
            ),
            "cited_by_count": paper.get("cited_by_count"),
            "is_oa": (
                paper.get("open_access", {}).get("is_oa")
            ),
            "oa_status": (
                paper.get("open_access", {}).get("oa_status")
            ),
            "oa_url": (
                paper.get("open_access", {}).get("oa_url")
            ),
            "landing_page_url": (
                paper.get("primary_location", {}).get(
                    "landing_page_url"
                )
            ),
            "pdf_url": (
                paper.get("primary_location", {}).get("pdf_url")
            ),
            "classification_decision": (
                paper.get("classification", {}).get("decision")
            ),
            "relevance_score": (
                paper.get("classification", {}).get(
                    "total_relevance_score"
                )
            ),
            "labels": json.dumps(
                paper.get("classification", {}).get("labels", []),
                ensure_ascii=False
            ),
            "classification_details": json.dumps(
                paper.get("classification", {}),
                ensure_ascii=False
            ),
            "collection_metadata": json.dumps(
                paper.get("_collection", {}),
                ensure_ascii=False
            )
        })

    return pd.DataFrame(records)


def process_authors(papers):
    """Extract unique authors and paper-author relationships."""

    authors = {}
    authorships = []

    for paper in papers:

        paper_id = paper.get("id")

        for authorship in paper.get("authorships", []):

            author = authorship.get("author") or {}
            author_id = author.get("id")

            if not author_id:
                continue

            authors[author_id] = {
                "openalex_id": author_id,
                "name": author.get("display_name"),
                "orcid": author.get("orcid")
            }

            institutions = authorship.get("institutions", [])

            authorships.append({
                "paper_openalex_id": paper_id,
                "author_openalex_id": author_id,
                "author_position": authorship.get("author_position"),
                "is_corresponding": authorship.get(
                    "is_corresponding"
                ),
                "institution_ids": json.dumps([
                    item.get("id")
                    for item in institutions
                    if item.get("id")
                ]),
                "institution_names": json.dumps([
                    item.get("display_name")
                    for item in institutions
                    if item.get("display_name")
                ]),
                "countries": json.dumps(
                    authorship.get("countries", [])
                ),
                "raw_affiliation_strings": json.dumps(
                    authorship.get("raw_affiliation_strings", []),
                    ensure_ascii=False
                )
            })

    return (
        pd.DataFrame(authors.values()),
        pd.DataFrame(authorships)
    )


def process_topics(papers):
    """Extract unique topics and paper-topic relationships."""

    topics = {}
    paper_topics = []

    for paper in papers:

        paper_id = paper.get("id")

        for topic in paper.get("topics", []):

            topic_id = topic.get("id")

            if not topic_id:
                continue

            subfield = topic.get("subfield") or {}
            field = topic.get("field") or {}
            domain = topic.get("domain") or {}

            topics[topic_id] = {
                "openalex_id": topic_id,
                "name": topic.get("display_name"),
                "subfield_id": subfield.get("id"),
                "subfield_name": subfield.get("display_name"),
                "field_id": field.get("id"),
                "field_name": field.get("display_name"),
                "domain_id": domain.get("id"),
                "domain_name": domain.get("display_name")
            }

            paper_topics.append({
                "paper_openalex_id": paper_id,
                "topic_openalex_id": topic_id,
                "score": topic.get("score")
            })

    return (
        pd.DataFrame(topics.values()),
        pd.DataFrame(paper_topics)
    )


def process_citations(papers):
    """Create citations only between selected relevant papers."""

    selected_ids = {
        paper.get("id")
        for paper in papers
        if paper.get("id")
    }

    citations = set()

    for paper in papers:

        source_id = paper.get("id")

        for target_id in paper.get("referenced_works", []):

            if target_id in selected_ids:
                citations.add((source_id, target_id))

    return pd.DataFrame(
        [
            {
                "source_paper_id": source,
                "target_paper_id": target
            }
            for source, target in sorted(citations)
        ]
    )


def save_parquet(dataframe, path_key):
    """Save a DataFrame using a configured output path."""

    output_path = resolve_path(path_key)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    dataframe.to_parquet(
        output_path,
        index=False,
        engine="pyarrow"
    )

    logger.info(
        "Saved %s records to %s",
        len(dataframe),
        output_path
    )


def run_preprocessing():

    logger.info("Starting OpenAlex preprocessing")

    papers = load_relevant_papers()

    if not papers:
        raise ValueError("No relevant papers found.")

    paper_df = process_papers(papers)

    author_df, authorship_df = process_authors(papers)

    topic_df, paper_topic_df = process_topics(papers)

    citation_df = process_citations(papers)

    # Save all processed datasets.
    save_parquet(paper_df, "processed_papers")
    save_parquet(author_df, "processed_authors")
    save_parquet(topic_df, "processed_topics")
    save_parquet(authorship_df, "processed_authorships")
    save_parquet(paper_topic_df, "processed_paper_topics")
    save_parquet(citation_df, "processed_citations")

    logger.info("=" * 50)
    logger.info("PREPROCESSING SUMMARY")
    logger.info("Papers: %d", len(paper_df))
    logger.info("Authors: %d", len(author_df))
    logger.info("Authorships: %d", len(authorship_df))
    logger.info("Topics: %d", len(topic_df))
    logger.info("Paper-topic relationships: %d", len(paper_topic_df))
    logger.info("Citations: %d", len(citation_df))
    logger.info("=" * 50)


if __name__ == "__main__":
    run_preprocessing()
