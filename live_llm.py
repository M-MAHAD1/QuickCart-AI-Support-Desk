
"""The real Gemini model for run_live.py. Set GOOGLE_API_KEY first; never write the key in a file."""
import os
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

MODEL = "gemini-3.5-flash-lite"   # if you get "model not found", try "gemini-3.1-flash-lite"


def get_llm():
    if not os.environ.get("GOOGLE_API_KEY"):
        raise SystemExit("GOOGLE_API_KEY is not set. Set it in your terminal or Colab secrets first.")
    return ChatGoogleGenerativeAI(model=MODEL, temperature=0)
