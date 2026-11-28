"""Load GigBid configuration and build chat models for named graph roles."""

import os
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values
from langchain_core.language_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config() -> dict[str, Any]:
    return yaml.safe_load(files("agent").joinpath("config.yaml").read_text(encoding="utf-8"))


def load_prompt(filename: str) -> str:
    return files("agent").joinpath("prompts", filename).read_text(encoding="utf-8").strip()


def setting(name: str) -> str | None:
    """Read one setting, with the existing shell environment taking precedence."""
    return os.getenv(name) or dotenv_values(PROJECT_ROOT / ".env", interpolate=False).get(name)


def build_chat_model(node: str, *, local: bool = False) -> BaseChatModel:
    models = load_config()["models"]
    profile = models["profiles"][setting("MODEL_PROFILE") or models["profile"]]
    node_target = profile["nodes"][node]
    target = profile["targets"][profile["fallback"] if local else node_target]
    if target["provider"] == "ollama":
        return ChatOllama(model=target["model"], base_url=target["base_url"], temperature=0)
    if target["provider"] == "groq":
        key = setting("GROQ_API_KEY")
        if not key:
            raise RuntimeError("Set GROQ_API_KEY or explicitly select the local model.")
        return ChatGroq(
            model=target["model"], api_key=key, temperature=0, timeout=30, max_retries=1,
        )
    raise ValueError(f"Unknown chat provider {target['provider']!r}")
