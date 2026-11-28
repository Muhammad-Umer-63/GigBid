from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from agent import settings


def test_chat_initialization_uses_yaml_and_explicit_local_target(monkeypatch):
    values = {"GROQ_API_KEY": "unit-test-placeholder"}
    monkeypatch.setattr(settings, "setting", values.get)

    scout = settings.build_chat_model("scout")
    writer = settings.build_chat_model("writer")
    local = settings.build_chat_model("writer", local=True)

    assert isinstance(scout, ChatGroq) and scout.model_name == "openai/gpt-oss-20b"
    assert isinstance(writer, ChatGroq) and writer.model_name == "openai/gpt-oss-120b"
    assert isinstance(local, ChatOllama) and local.model == "qwen2.5:3b"
