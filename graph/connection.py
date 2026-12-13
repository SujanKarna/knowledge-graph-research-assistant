
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase  # pyright: ignore[reportMissingImports]

load_dotenv(override=True)

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

_driver = None


def get_driver():
    """
    Return a reusable Neo4j driver instance.
    """

    global _driver

    if _driver is None:

        if not all([NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD]):
            raise ValueError(
                "Neo4j configuration is missing from .env"
            )

        _driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
        )

    return _driver


def verify_connection():
    """
    Verify connectivity and confirm the selected database is accessible.
    """

    driver = get_driver()

    driver.verify_connectivity()

    with driver.session(database=NEO4J_DATABASE) as session:
        result = session.run("""
            RETURN
                'Connected successfully' AS message,
                datetime() AS timestamp
        """)

        return result.single()


def close_driver():
    """
    Close the reusable driver when the application shuts down.
    """

    global _driver

    if _driver is not None:
        _driver.close()
        _driver = None
