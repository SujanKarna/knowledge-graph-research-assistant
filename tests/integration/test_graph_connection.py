from graph.connection import verify_connection, close_driver

def test_graph_connection():

    try:
        result = verify_connection()

        print("\nNeo4j connection successful!")
        print(f"Message: {result['message']}")
        print(f"Timestamp: {result['timestamp']}")

    finally:
        close_driver()


if __name__ == "__main__":
    test_graph_connection()
