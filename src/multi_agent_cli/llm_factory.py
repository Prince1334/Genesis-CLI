from __future__ import annotations

from langchain_ollama import ChatOllama


def create_ollama_chat(model_name: str, temperature: float = 0.2) -> ChatOllama:
    return ChatOllama(model=model_name, temperature=temperature)
