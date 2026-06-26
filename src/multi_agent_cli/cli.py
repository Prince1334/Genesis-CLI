from __future__ import annotations

import sys
import uuid
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from .agents import RuntimeContext
from .config import load_config
from .graph_builder import build_graph
from .storage import RunStorage

app = typer.Typer(help="Multi-Agent CLI powered by Ollama + LangChain + LangGraph")
console = Console()


def _default_downloads_dir() -> Path:
    """Return a cross-platform Downloads directory, creating it if missing."""
    downloads = Path.home() / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    return downloads.resolve()


@app.command()
def run(
    prompt: str = typer.Option(..., "--prompt", "-p", help="User requirement prompt"),
    config: str | None = typer.Option(None, "--config", "-c", help="Path to YAML config"),
    apply: bool = typer.Option(False, "--apply", help="Apply Agent8 file actions to workspace"),
    interactive_approvals: bool = typer.Option(
        True,
        "--interactive-approvals/--no-interactive-approvals",
        help="Enable human approval checkpoints for Agent3 and Agent7 rewrite loops",
    ),
    workspace: str | None = typer.Option(
        None,
        "--workspace",
        "-w",
        help="Base workspace directory (default: Downloads folder)",
    ),
    parent_folder: str = typer.Option(
        "genesis_output",
        "--parent-folder",
        help="Single parent folder under workspace where all generated files/folders are created",
    ),
) -> None:
    console.print("GenesisCLI")

    raw_args = set(sys.argv[1:])
    if "--config" in raw_args and (config is None or not str(config).strip()):
        console.print("[red]Configuration error:[/red] --config was provided without a file path.")
        console.print("[yellow]Use:[/yellow] --config config/agents.yaml")
        raise typer.Exit(code=2)

    try:
        app_config = load_config(config)
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        console.print(
            "[yellow]Tip:[/yellow] use [bold]--config config/agents.yaml[/bold] "
            "or omit --config to use defaults."
        )
        raise typer.Exit(code=2)

    base_workspace = _default_downloads_dir() if workspace is None else Path(workspace).resolve()
    parent_name = parent_folder.strip()
    if not parent_name:
        console.print("[red]Configuration error:[/red] --parent-folder cannot be empty.")
        raise typer.Exit(code=2)

    workspace_root = (base_workspace / parent_name).resolve()
    workspace_root.mkdir(parents=True, exist_ok=True)
    console.print(f"Output parent folder: {workspace_root}")

    storage = RunStorage(
        mongo_uri=app_config.general.mongo_uri,
        mongo_db=app_config.general.mongo_db,
        chroma_dir=app_config.general.chroma_dir,
    )

    ctx = RuntimeContext(
        config=app_config,
        workspace_root=workspace_root,
        apply_actions=apply,
        interactive_approvals=interactive_approvals,
        storage=storage,
    )

    graph = build_graph(ctx)

    run_id = str(uuid.uuid4())
    initial_state = {
        "user_prompt": prompt,
        "revision_count_prompt": 0,
        "revision_count_ui": 0,
        "max_revision_loops": app_config.general.max_revision_loops,
        "run_id": run_id,
    }

    result = graph.invoke(initial_state)

    output = result.get("final_output", "No final output generated.")
    console.print(Panel(output, title=f"Run Complete: {result.get('run_id', run_id)}", expand=True))


if __name__ == "__main__":
    app()
