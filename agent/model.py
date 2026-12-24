
import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

from agent.tools import research_tools

load_dotenv(override=True)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is missing from .env")

llm = ChatGroq(
    model=LLM_MODEL,
    api_key=GROQ_API_KEY,
    temperature=0,
    max_tokens=1024,
    timeout=60,
    max_retries=2
)

# Bind research tools to the model.
llm_with_tools = llm.bind_tools(research_tools)
