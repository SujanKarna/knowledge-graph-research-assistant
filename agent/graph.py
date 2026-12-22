
from langchain.messages import SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from agent.state import AgentState
from agent.model import llm_with_tools
from agent.tools import research_tools


SYSTEM_PROMPT = """
You are an academic research assistant powered by an
OpenAlex research knowledge graph.

Your job is to help users explore academic research.

You have access to three tools:

1. search_research_papers:
   Search papers by title, abstract, year, topic, or research label.

2. retrieve_paper_details:
   Retrieve metadata, authors, topics, labels, and citations
   for a specific paper.

3. explore_related_papers:
   Find papers connected through shared authors, topics,
   and citation relationships.

Instructions:

- Use the available tools whenever a question requires
  information from the research knowledge graph.
- Never invent papers, authors, citations, or publication details.
- Base factual answers about the indexed research collection
  on retrieved tool results.
- If the graph does not contain the requested information,
  clearly explain this limitation.
- Present paper titles, publication years, and available
  identifiers when relevant.
- Keep answers clear, structured, and academically useful.
- Only describe paper contributions when supported by
  retrieved metadata or abstracts.
- Never invent or modify OpenAlex IDs, DOIs, citation
  counts, publication years, or paper titles.
- Clearly distinguish retrieved metadata from your own
  interpretation.
"""


def call_model(state: AgentState):
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"]
    ]

    response = llm_with_tools.invoke(messages)

    return {"messages": [response]}


# Create the workflow.
workflow = StateGraph(AgentState)

workflow.add_node("agent", call_model)
workflow.add_node("tools", ToolNode(research_tools))

workflow.add_edge(START, "agent")

workflow.add_conditional_edges(
    "agent",
    tools_condition,
    {
        "tools": "tools",
        END: END
    }
)

workflow.add_edge("tools", "agent")

# Compile the workflow.
research_agent = workflow.compile()
