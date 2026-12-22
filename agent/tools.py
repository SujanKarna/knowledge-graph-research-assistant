import json
from langchain.tools import tool

from graph.queries import (
    search_papers,
    get_paper_details,
    find_related_papers
)


@tool
def search_research_papers(
    search_text: str = None,
    year_from: int = None,
    year_to: int = None,
    research_label: str = None,
    topic: str = None,
    limit: int = 10
) -> list:
    """
    Search the research knowledge graph for academic papers.

    Use this tool to find papers by title or abstract text,
    publication year, research label, or research topic.

    Examples:
    - Find papers about GraphRAG.
    - Find papers published between 2020 and 2025.
    - Find papers with the KG Reasoning label.
    """

    return search_papers(
        search_text=search_text,
        year_from=year_from,
        year_to=year_to,
        research_label=research_label,
        topic=topic,
        limit=limit
    )


@tool
def retrieve_paper_details(openalex_id: str) -> str:
    """
    Retrieve detailed information about a specific research paper.

    Use the paper's OpenAlex ID to retrieve its metadata,
    authors, research topics, labels, and cited papers.
    """

    result = get_paper_details(openalex_id)

    if result is None:
        return json.dumps({
            "error": "Paper not found in the knowledge graph."
        })

    return json.dumps(result, indent=2, ensure_ascii=False, default=str)

@tool
def explore_related_papers(
    openalex_id: str,
    limit: int = 10
) -> list:
    """
    Find papers related to a given publication.

    Relationships include shared authors, shared research topics,
    and citation connections.

    Use this tool to explore connections between publications.
    """

    return find_related_papers(
        openalex_id=openalex_id,
        limit=limit
    )


# Tools available to the research assistant
research_tools = [
    search_research_papers,
    retrieve_paper_details,
    explore_related_papers
]
