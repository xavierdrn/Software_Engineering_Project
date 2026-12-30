"""Ports of the chatbot_reporting context: what the application needs from the outside world."""
from typing import Iterator, Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    def ask(self, prompt: str) -> str:
        """Sends one prompt to a language model and returns its answer as text."""
        ...

    def stream(self, messages: list) -> Iterator[str]:
        """Sends a whole conversation (list of {"role", "content"}) and yields the answer in text chunks."""
        ...
