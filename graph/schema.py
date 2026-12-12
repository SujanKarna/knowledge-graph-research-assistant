
from graph.connection import get_driver, NEO4J_DATABASE


CONSTRAINTS = [
    """
    CREATE CONSTRAINT paper_openalex_id_unique IF NOT EXISTS
    FOR (p:Paper)
    REQUIRE p.openalex_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT author_openalex_id_unique IF NOT EXISTS
    FOR (a:Author)
    REQUIRE a.openalex_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT topic_openalex_id_unique IF NOT EXISTS
    FOR (t:Topic)
    REQUIRE t.openalex_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT research_label_name_unique IF NOT EXISTS
    FOR (r:ResearchLabel)
    REQUIRE r.name IS UNIQUE
    """
]


def create_constraints():
    """
    Create uniqueness constraints for knowledge graph entities.
    """

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:

        for query in CONSTRAINTS:
            session.run(query)

        print("All uniqueness constraints created successfully.")


def show_constraints():
    """
    Display all constraints currently defined in Neo4j.
    """

    driver = get_driver()

    with driver.session(database=NEO4J_DATABASE) as session:

        result = session.run("SHOW CONSTRAINTS")

        for record in result:
            print(
                f"Name: {record['name']}, "
                f"Type: {record['type']}, "
                f"Entity: {record['entityType']}, "
                f"Labels: {record['labelsOrTypes']}, "
                f"Properties: {record['properties']}"
            )


if __name__ == "__main__":
    try:
        create_constraints()
        print("\nCurrent Neo4j constraints:")
        show_constraints()

    finally:
        from graph.connection import close_driver
        close_driver()
