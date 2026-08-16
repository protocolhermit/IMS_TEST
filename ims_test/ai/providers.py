"""Pluggable LLM Provider Clients with Deterministic Offline Fallback."""
import os
from typing import Optional

class AIProvider:
    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.openai_key = os.getenv("OPENAI_API_KEY")

    def has_api_key(self) -> bool:
        return bool(self.gemini_key or self.openai_key)
