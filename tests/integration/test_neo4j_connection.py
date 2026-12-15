
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv(override=True)


NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")


def test_neo4j_connection():

    if not all([NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD]):
        raise ValueError("Neo4j configuration is missing from .env")

    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
    )

    try:
        driver.verify_connectivity()

        with driver.session(database=NEO4J_DATABASE) as session:
            result = session.run("""
                RETURN
                    'Neo4j connection successful!' AS message,
                    datetime() AS timestamp
            """)

            record = result.single()

            print("\n" + "=" * 50)
            print(record["message"])
            print(f"Timestamp: {record['timestamp']}")
            print("=" * 50)

    finally:
        driver.close()


if __name__ == "__main__":
    test_neo4j_connection()
