"""Adapters of the chatbot_reporting context: implementations of the LLMClient port."""


class OpenAIClient:
    """Any provider with an OpenAI-compatible chat API (OpenAI, Mistral, DeepSeek, Ollama ...)."""

    def __init__(self, api_key, base_url, model, max_tokens=800, timeout=60):
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._max_tokens = max_tokens
        self._timeout = timeout

    def _client(self):
        from openai import OpenAI                  # imported here: tests never need the package or a key
        return OpenAI(api_key=self._api_key, base_url=self._base_url, timeout=self._timeout)

    def ask(self, prompt: str) -> str:
        response = self._client().chat.completions.create(
            model=self._model, messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=self._max_tokens)
        return response.choices[0].message.content or ""

    def stream(self, messages):
        chunks = self._client().chat.completions.create(
            model=self._model, messages=messages, stream=True,
            temperature=0.2, max_tokens=self._max_tokens)
        for chunk in chunks:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class FakeClient:
    """Answers with a fixed text and remembers what it received. For tests: no key, no network."""

    def __init__(self, answer="(fake answer)"):
        self.answer = answer
        self.prompts = []
        self.conversations = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer

    def stream(self, messages):
        self.conversations.append(messages)
        for word in self.answer.split(" "):
            yield word + " "
