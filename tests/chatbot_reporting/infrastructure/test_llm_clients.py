from osm_berlin.chatbot_reporting.application.ports import LLMClient
from osm_berlin.chatbot_reporting.infrastructure.openai_client import FakeClient, OpenAIClient


def test_fake_client_returns_its_answer_and_remembers_the_prompt():
    client = FakeClient("hello")
    assert client.ask("question?") == "hello"
    assert client.prompts == ["question?"]


def test_both_clients_implement_the_llm_port():
    assert isinstance(FakeClient(), LLMClient)
    assert isinstance(OpenAIClient("key", "http://localhost", "model"), LLMClient)


def test_fake_client_streams_the_answer_and_remembers_the_conversation():
    client = FakeClient("two words")
    conversation = [{"role": "user", "content": "hi"}]
    assert "".join(client.stream(conversation)) == "two words "
    assert client.conversations == [conversation]
