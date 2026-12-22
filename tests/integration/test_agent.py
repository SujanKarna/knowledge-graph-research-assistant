
from agent.graph import research_agent


def test_research_agent():

    #question = "Find five research papers about GraphRAG."
    #question = "Retrieve the complete metadata for Retrieval-Augmented Generation with Graphs (GraphRAG). Include its authors, topics, labels, DOI and citation count."

    question = "Find five papers related to Retrieval-Augmented Generation with Graphs (GraphRAG). Explain how each is related, using shared authors, topics, or citation connections."

    print("\n" + "=" * 70)
    print("OPENALEX KNOWLEDGE GRAPH RESEARCH ASSISTANT")
    print("=" * 70)

    print(f"\nQuestion: {question}\n")

    result = research_agent.invoke({
        "messages": [
            {"role": "user", "content": question}
        ]
    })

    print("Answer:")
    print("-" * 70)

    final_message = result["messages"][-1]
    print(final_message.text)

    print("=" * 70)

    print("\nAGENT EXECUTION TRACE")
    print("=" * 70)

    for message in result["messages"]:

        print(f"\nMessage type: {message.type}")

        if message.type == "ai":
            print("AI content:", message.content)

            if message.tool_calls:
                print("Tool calls:")

                for tool_call in message.tool_calls:
                    print("Tool:", tool_call["name"])
                    print("Arguments:", tool_call["args"])

        elif message.type == "tool":
            print("Tool name:", message.name)
            print("Tool result:", message.content)

    print("=" * 70)


if __name__ == "__main__":
    test_research_agent()
