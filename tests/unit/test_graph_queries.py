
from graph.queries import (
    search_papers,
    get_paper_details,
    find_related_papers
)


def main():

    # Test 1: Search papers
    print("\n" + "=" * 60)
    print("TEST 1: Search for GraphRAG papers")
    print("=" * 60)

    papers = search_papers(
        search_text="GraphRAG",
        limit=5
    )

    for paper in papers:
        print(
            f"{paper['publication_year']} | "
            f"{paper['title']}"
        )

    # Test 2: Get paper details
    print("\n" + "=" * 60)
    print("TEST 2: Retrieve paper details")
    print("=" * 60)

    paper_id = "https://openalex.org/W4406031095"

    details = get_paper_details(paper_id)

    if details:
        paper = details["paper"]

        print(f"\nTitle: {paper.get('title')}")
        print(f"Year: {paper.get('publication_year')}")
        print(f"DOI: {paper.get('doi')}")

        print("\nAuthors:")
        for author in details["authors"]:
            print(
                f"- {author['name']} "
                f"(position: {author['author_position']})"
            )

        print("\nTopics:")
        for topic in details["topics"]:
            print(
                f"- {topic['name']} "
                f"(score: {topic['score']})"
            )

        print("\nResearch labels:")
        for label in details["labels"]:
            print(f"- {label}")

        print("\nCited papers:")
        for cited in details["cited_papers"]:
            print(
                f"- {cited['publication_year']} | "
                f"{cited['title']}"
            )
    else:
        print("Paper not found.")

    # Test 3: Find related papers
    print("\n" + "=" * 60)
    print("TEST 3: Find related papers")
    print("=" * 60)

    related = find_related_papers(
        openalex_id=paper_id,
        limit=5
    )

    print(f"\nRelated papers found: {len(related)}")

    for index, paper in enumerate(related, start=1):
        print(f"\nRelated paper {index}")
        print(f"Title: {paper['title']}")
        print(f"Year: {paper['publication_year']}")
        print(f"Citations: {paper['cited_by_count']}")
        print(
            f"Relationships: {paper['relationship_types']}"
        )
        print(f"Shared authors: {paper['shared_authors']}")
        print(f"Shared topics: {paper['shared_topics']}")


if __name__ == "__main__":
    main()
