
from graph.connection import get_driver, NEO4J_DATABASE


def search_papers(
    search_text=None,
    year_from=None,
    year_to=None,
    research_label=None,
    topic=None,
    limit=10
):
    """
    Search research papers in the Neo4j knowledge graph.

    Parameters:
        search_text: Text to search in paper titles and abstracts.
        year_from: Minimum publication year.
        year_to: Maximum publication year.
        research_label: Research category, e.g. GraphRAG.
        topic: Research topic name.
        limit: Maximum number of results.

    Returns:
        A list of matching paper records.
    """

    # Validate inputs
    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("limit must be an integer")

    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    if year_from is not None and not isinstance(year_from, int):
        raise ValueError("year_from must be an integer")

    if year_to is not None and not isinstance(year_to, int):
        raise ValueError("year_to must be an integer")

    if year_from is not None and year_to is not None:
        if year_from > year_to:
            raise ValueError("year_from cannot be greater than year_to")

    query = """
    MATCH (p:Paper)

    WHERE
        (
            $search_text IS NULL
            OR toLower(p.title) CONTAINS toLower($search_text)
            OR toLower(coalesce(p.abstract, ''))
                CONTAINS toLower($search_text)
        )

        AND (
            $year_from IS NULL
            OR p.publication_year >= $year_from
        )

        AND (
            $year_to IS NULL
            OR p.publication_year <= $year_to
        )

        AND (
            $research_label IS NULL
            OR EXISTS {
                MATCH (p)-[:HAS_LABEL]->(l:ResearchLabel)
                WHERE toLower(l.name) = toLower($research_label)
            }
        )

        AND (
            $topic IS NULL
            OR EXISTS {
                MATCH (p)-[:HAS_TOPIC]->(t:Topic)
                WHERE toLower(t.name) CONTAINS toLower($topic)
            }
        )

    RETURN
        p.openalex_id AS openalex_id,
        p.title AS title,
        p.publication_year AS publication_year,
        p.doi AS doi,
        p.type AS type,
        p.cited_by_count AS cited_by_count,
        p.labels AS labels

    ORDER BY p.cited_by_count DESC

    LIMIT $limit
    """

    parameters = {
        "search_text": search_text,
        "year_from": year_from,
        "year_to": year_to,
        "research_label": research_label,
        "topic": topic,
        "limit": limit
    }

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:
        result = session.run(query, parameters)
        return [record.data() for record in result]



def get_paper_details(openalex_id):
    """
    Retrieve detailed information about one paper.

    Parameters:
        openalex_id: Unique OpenAlex identifier of the paper.

    Returns:
        A dictionary containing paper metadata, authors, topics,
        research labels, and cited papers.
        Returns None if the paper does not exist.
    """

    if not isinstance(openalex_id, str) or not openalex_id.strip():
        raise ValueError("A valid OpenAlex ID is required")

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:

        # 1. Retrieve the paper's properties
        result = session.run(
            """
            MATCH (p:Paper {openalex_id: $openalex_id})
            RETURN properties(p) AS paper
            """,
            {"openalex_id": openalex_id}
        )

        record = result.single()

        if record is None:
            return None

        paper = record["paper"]

        # 2. Retrieve authors
        result = session.run(
            """
            MATCH (p:Paper {openalex_id: $openalex_id})
                  -[r:WRITTEN_BY]->(a:Author)
            RETURN
                a.openalex_id AS openalex_id,
                a.name AS name,
                a.orcid AS orcid,
                r.author_position AS author_position,
                r.is_corresponding AS is_corresponding
            ORDER BY CASE r.author_position
                WHEN 'first' THEN 1
                WHEN 'middle' THEN 2
                WHEN 'last' THEN 3
                ELSE 4
            END
            """,
            {"openalex_id": openalex_id}
        )

        authors = [record.data() for record in result]

        # 3. Retrieve research topics
        result = session.run(
            """
            MATCH (p:Paper {openalex_id: $openalex_id})
                  -[r:HAS_TOPIC]->(t:Topic)
            RETURN
                t.openalex_id AS openalex_id,
                t.name AS name,
                t.subfield_name AS subfield,
                t.field_name AS field,
                t.domain_name AS domain,
                r.score AS score
            ORDER BY r.score DESC
            """,
            {"openalex_id": openalex_id}
        )

        topics = [record.data() for record in result]

        # 4. Retrieve research labels
        result = session.run(
            """
            MATCH (p:Paper {openalex_id: $openalex_id})
                  -[:HAS_LABEL]->(l:ResearchLabel)
            RETURN l.name AS name
            ORDER BY name
            """,
            {"openalex_id": openalex_id}
        )

        labels = [record["name"] for record in result]

        # 5. Retrieve papers cited by this paper
        result = session.run(
            """
            MATCH (p:Paper {openalex_id: $openalex_id})
                  -[:CITES]->(cited:Paper)
            RETURN
                cited.openalex_id AS openalex_id,
                cited.title AS title,
                cited.publication_year AS publication_year
            ORDER BY cited.publication_year DESC
            LIMIT 10
            """,
            {"openalex_id": openalex_id}
        )

        cited_papers = [record.data() for record in result]

    return {
        "paper": paper,
        "authors": authors,
        "topics": topics,
        "labels": labels,
        "cited_papers": cited_papers
    }



def find_related_papers(openalex_id, limit=10):
    """
    Find papers connected to a given paper through:
    - Shared authors
    - Shared research topics
    - Citation relationships

    Parameters:
        openalex_id: OpenAlex ID of the source paper.
        limit: Maximum number of unique related papers returned.

    Returns:
        A list of related papers with their connection evidence.
    """

    if not isinstance(openalex_id, str) or not openalex_id.strip():
        raise ValueError("A valid OpenAlex ID is required")

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("limit must be an integer")

    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    queries = {
        "shared_authors": """
            MATCH (source:Paper {openalex_id: $openalex_id})
                  -[:WRITTEN_BY]->(a:Author)
                  <-[:WRITTEN_BY]-(related:Paper)
            WHERE related <> source

            RETURN
                related.openalex_id AS openalex_id,
                related.title AS title,
                related.publication_year AS publication_year,
                related.cited_by_count AS cited_by_count,
                collect(DISTINCT a.name) AS evidence

            ORDER BY cited_by_count DESC
            LIMIT $limit
        """,

        "shared_topics": """
            MATCH (source:Paper {openalex_id: $openalex_id})
                  -[:HAS_TOPIC]->(t:Topic)
                  <-[:HAS_TOPIC]-(related:Paper)
            WHERE related <> source

            RETURN
                related.openalex_id AS openalex_id,
                related.title AS title,
                related.publication_year AS publication_year,
                related.cited_by_count AS cited_by_count,
                collect(DISTINCT t.name) AS evidence

            ORDER BY cited_by_count DESC
            LIMIT $limit
        """,

        "citations": """
            MATCH (source:Paper {openalex_id: $openalex_id})
                  -[:CITES]-(related:Paper)
            WHERE related <> source

            RETURN
                related.openalex_id AS openalex_id,
                related.title AS title,
                related.publication_year AS publication_year,
                related.cited_by_count AS cited_by_count,
                [] AS evidence

            ORDER BY cited_by_count DESC
            LIMIT $limit
        """
    }

    related_papers = {}

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:

        for relationship_type, query in queries.items():

            result = session.run(
                query,
                {
                    "openalex_id": openalex_id,
                    "limit": limit
                }
            )

            for record in result:

                paper_id = record["openalex_id"]

                if paper_id not in related_papers:
                    related_papers[paper_id] = {
                        "openalex_id": paper_id,
                        "title": record["title"],
                        "publication_year": record["publication_year"],
                        "cited_by_count": record["cited_by_count"],
                        "relationship_types": [],
                        "shared_authors": [],
                        "shared_topics": []
                    }

                paper = related_papers[paper_id]

                if relationship_type not in paper["relationship_types"]:
                    paper["relationship_types"].append(
                        relationship_type
                    )

                if relationship_type == "shared_authors":
                    paper["shared_authors"] = record["evidence"]

                elif relationship_type == "shared_topics":
                    paper["shared_topics"] = record["evidence"]

    return sorted(
        related_papers.values(),
        key=lambda paper: (
            len(paper["relationship_types"]),
            len(paper["shared_authors"]),
            "citations" in paper["relationship_types"],
            len(paper["shared_topics"]),
            paper["cited_by_count"] or 0
        ),
        reverse=True
    )[:limit]



def get_dataset_statistics():
    """
    Retrieve dataset statistics from the Neo4j knowledge graph.
    """

    query = """
    CALL (){
        MATCH (p:Paper)
        RETURN
            count(p) AS paper_count,
            min(p.publication_year) AS first_year,
            max(p.publication_year) AS last_year
    }

    CALL (){
        MATCH (a:Author)
        RETURN count(a) AS author_count
    }

    CALL (){
        MATCH (t:Topic)
        RETURN count(t) AS topic_count
    }

    RETURN
        paper_count,
        first_year,
        last_year,
        author_count,
        topic_count
    """

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:

        result = session.run(query).single()

        if result is None:
            return {
                "paper_count": 0,
                "first_year": None,
                "last_year": None,
                "author_count": 0,
                "topic_count": 0,
            }

        return dict(result)
