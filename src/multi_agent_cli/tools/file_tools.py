from __future__ import annotations

from pathlib import Path


def ensure_within_workspace(workspace_root: Path, rel_path: str) -> Path:
    candidate = (workspace_root / rel_path).resolve()
    root = workspace_root.resolve()
    if not str(candidate).startswith(str(root)):
        raise ValueError(f"Path escapes workspace: {rel_path}")
    return candidate


def create_folder(workspace_root: Path, rel_path: str) -> str:
    target = ensure_within_workspace(workspace_root, rel_path)
    target.mkdir(parents=True, exist_ok=True)
    return f"created folder: {rel_path}"


def write_file(workspace_root: Path, rel_path: str, content: str) -> str:
    target = ensure_within_workspace(workspace_root, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"wrote file: {rel_path}"


def edit_file(workspace_root: Path, rel_path: str, find: str, replace: str) -> str:
    target = ensure_within_workspace(workspace_root, rel_path)
    if not target.exists():
        raise FileNotFoundError(f"File not found for edit: {rel_path}")
    text = target.read_text(encoding="utf-8")
    if find not in text:
        raise ValueError(f"Edit target not found in {rel_path}")
    target.write_text(text.replace(find, replace), encoding="utf-8")
    return f"edited file: {rel_path}"
