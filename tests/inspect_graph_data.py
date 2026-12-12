
import json
from collections import Counter

from config.paths import resolve_path


def reconstruct_abstract(inverted_index):
    """Reconstruct an abstract from the OpenAlex inverted index."""

    if not inverted_index:
        return None

    positions = {}

    for word, indexes in inverted_index.items():
        for index in indexes:
            positions[index] = word

    return " ".join(
        positions[index]
        for index in sorted(positions)
    )


def inspect_graph_data():

    file_path = resolve_path("assessed_papers")

    decisions = Counter()
    label_counts = Counter()
    author_count = 0
    topic_count = 0
    reference_count = 0

    first_paper = None

    with file_path.open("r", encoding="utf-8") as file:

        for line in file:

            paper = json.loads(line)

            if first_paper is None:
                first_paper = paper

            classification = paper.get("classification", {})

            decisions[classification.get("decision")] += 1

            for label in classification.get("labels", []):
                label_counts[label] += 1

            author_count += len(paper.get("authorships", []))
            topic_count += len(paper.get("topics", []))
            reference_count += len(paper.get("referenced_works", []))

    print("\n========== DATASET SUMMARY ==========")
    print("Decision counts:", dict(decisions))
    print("Classification labels:", dict(label_counts))
    print("Total authorship entries:", author_count)
    print("Total topic entries:", topic_count)
    print("Total reference entries:", reference_count)

    print("\n========== CLASSIFICATION ==========")
    print(json.dumps(
        first_paper.get("classification", {}),
        indent=2,
        ensure_ascii=False
    ))

    print("\n========== ABSTRACT ==========")

    abstract = reconstruct_abstract(
        first_paper.get("abstract_inverted_index")
    )

    print(abstract[:1000] if abstract else "No abstract available")

    print("\n========== AUTHORS ==========")

    for authorship in first_paper.get("authorships", [])[:3]:

        author = authorship.get("author", {})

        print({
            "id": author.get("id"),
            "name": author.get("display_name"),
            "position": authorship.get("author_position"),
            "institutions": [
                institution.get("display_name")
                for institution in authorship.get("institutions", [])
            ]
        })

    print("\n========== TOPICS ==========")

    for topic in first_paper.get("topics", []):

        print({
            "id": topic.get("id"),
            "name": topic.get("display_name"),
            "score": topic.get("score")
        })

    print("\n========== CITATIONS ==========")

    print(
        "First five referenced works:",
        first_paper.get("referenced_works", [])[:5]
    )


if __name__ == "__main__":
    inspect_graph_data()
