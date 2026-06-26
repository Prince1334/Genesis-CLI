from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

import chromadb
from pymongo import MongoClient


class RunStorage:
    def __init__(self, mongo_uri: str, mongo_db: str, chroma_dir: str) -> None:
        self.mongo_client = None
        self.mongo_runs = None

        if mongo_uri:
            self.mongo_client = MongoClient(mongo_uri)
            self.mongo_runs = self.mongo_client[mongo_db]["runs"]

        self.chroma_client = chromadb.PersistentClient(path=chroma_dir)
        self.chroma_collection = self.chroma_client.get_or_create_collection(
            name="multi_agent_artifacts"
        )

    def save_run(self, run_id: str, payload: dict[str, Any]) -> None:
        if self.mongo_runs is not None:
            self.mongo_runs.insert_one(
                {
                    "run_id": run_id,
                    "created_at": datetime.now(timezone.utc),
                    "payload": payload,
                }
            )

    def index_text(self, run_id: str, name: str, text: str) -> None:
        if not text.strip():
            return
        self.chroma_collection.add(
            ids=[f"{run_id}:{name}"],
            documents=[text],
            metadatas=[{"run_id": run_id, "name": name}],
        )


def env_or_default(name: str, default: str = "") -> str:
    return os.getenv(name, default)
