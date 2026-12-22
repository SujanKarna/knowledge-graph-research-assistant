
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

api_key = os.getenv("OPENALEX_API_KEY")

if not api_key:
    raise ValueError("OPENALEX_API_KEY was not found in .env")

print("OpenAlex API key loaded successfully!")
