"""
llm.py
Groq LLM setup — free tier, no credit card needed.
Model: llama-3.3-70b-versatile (best free Groq model for structured output)
"""
import os
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

def get_llm(temperature: float = 0.4) -> ChatGroq:
    """
    Returns a ChatGroq instance.
    Set GROQ_API_KEY in your .env file.
    Get free key at: https://console.groq.com
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "GROQ_API_KEY not found.\n"
            "Get your FREE key at https://console.groq.com\n"
            "Then add it to your .env: GROQ_API_KEY=gsk_..."
        )
    return ChatGroq(
        model="llama-3.3-70b-versatile",  # Best free model for structured JSON
        temperature=temperature,
        api_key=api_key,
    )
