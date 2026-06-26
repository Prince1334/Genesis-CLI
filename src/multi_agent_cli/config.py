from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class AgentModelConfig(BaseModel):
    model: str = Field(..., description="Ollama model name")


class GeneralConfig(BaseModel):
    max_revision_loops: int = 2
    mongo_uri: str = ""
    mongo_db: str = "multi_agent_cli"
    chroma_dir: str = ".chroma"


class AppConfig(BaseModel):
    general: GeneralConfig
    agents: dict[str, AgentModelConfig]

    def get_model(self, agent_name: str) -> str:
        cfg = self.agents.get(agent_name)
        if cfg is None:
            raise KeyError(f"Missing model configuration for {agent_name}")
        return cfg.model


DEFAULT_AGENT_CONFIG = {
    "general": {
        "max_revision_loops": 2,
        "mongo_uri": "",
        "mongo_db": "multi_agent_cli",
        "chroma_dir": ".chroma",
    },
    "agents": {
        f"agent{i}": {"model": "qwen2.5-coder:7b"} for i in range(1, 11)
    },
}


def load_config(path: str | Path | None) -> AppConfig:
    default_config_path = Path("config") / "agents.yaml"

    if path is None:
        if default_config_path.exists():
            raw: dict[str, Any] = yaml.safe_load(default_config_path.read_text(encoding="utf-8"))
            return AppConfig.model_validate(raw)
        return AppConfig.model_validate(DEFAULT_AGENT_CONFIG)

    path_str = str(path).strip()
    # Defensive handling for accidental `--config` without value.
    # In that case, the next CLI token may be consumed as the path (e.g. `--apply`).
    if path_str.startswith("-"):
        if default_config_path.exists():
            raw: dict[str, Any] = yaml.safe_load(default_config_path.read_text(encoding="utf-8"))
            return AppConfig.model_validate(raw)
        raise ValueError(
            "Invalid --config value. It looks like the config path is missing. "
            "Use: --config config/agents.yaml"
        )

    config_path = Path(path_str)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    raw: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return AppConfig.model_validate(raw)
