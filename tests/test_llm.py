
from agent.model import llm


def test_llm_connection():

    response = llm.invoke(
        "Briefly introduce yourself and explain what you can "
        "help with in academic research."
    )

    print("\n" + "=" * 60)
    print("GEMINI LLM TEST")
    print("=" * 60)
    print(response.content)
    print("=" * 60)


if __name__ == "__main__":
    test_llm_connection()
