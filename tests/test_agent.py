
from agent.graph import research_agent


def test_research_agent():

    question = "Find five research papers about GraphRAG."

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


if __name__ == "__main__":
    test_research_agent()
