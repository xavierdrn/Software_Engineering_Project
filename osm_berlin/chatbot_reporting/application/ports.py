"""Ports of the chatbot_reporting context: what the application needs from the outside world."""
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    def ask(self, prompt: str) -> str:
        """Sends one prompt to a language model and returns its answer as text."""
        ...
