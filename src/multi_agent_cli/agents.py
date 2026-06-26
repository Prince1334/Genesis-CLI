from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.prompt import Confirm, Prompt

from .config import AppConfig
from .llm_factory import create_ollama_chat
from .prompts import (
    SYSTEM_AGENT_1,
    SYSTEM_AGENT_10,
    SYSTEM_AGENT_2,
    SYSTEM_AGENT_3,
    SYSTEM_AGENT_4,
    SYSTEM_AGENT_5,
    SYSTEM_AGENT_6,
    SYSTEM_AGENT_7,
    SYSTEM_AGENT_8,
    SYSTEM_AGENT_9,
)
from .state import GraphState
from .storage import RunStorage
from .tools.file_tools import create_folder, edit_file, write_file

console = Console()


@dataclass
class RuntimeContext:
    config: AppConfig
    workspace_root: Path
    apply_actions: bool
    interactive_approvals: bool
    storage: RunStorage


def _invoke(agent_name: str, system_prompt: str, user_prompt: str, cfg: AppConfig) -> str:
    model = cfg.get_model(agent_name)
    llm = create_ollama_chat(model)
    text = f"SYSTEM:\n{system_prompt}\n\nUSER:\n{user_prompt}"
    response = llm.invoke(text)
    return str(response.content).strip()


def _extract_revised_prompt(review_text: str, fallback: str) -> str:
    pattern = re.compile(r"revised\s*prompt\s*:?\s*(.+)", re.IGNORECASE | re.DOTALL)
    match = pattern.search(review_text)
    if not match:
        return fallback
    revised = match.group(1).strip()
    return revised or fallback


def _review_status(text: str) -> str:
    upper = text.upper()
    if "REVIEW_STATUS=REWRITE" in upper:
        return "REWRITE"
    if "REVIEW_STATUS=APPROVED" in upper:
        return "APPROVED"
    if "REWRITE" in upper and "APPROVED" not in upper:
        return "REWRITE"
    return "APPROVED"


def _extract_json_actions(text: str) -> list[dict[str, Any]]:
    fenced = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
    candidate = fenced.group(1) if fenced else None

    if candidate is None:
        brace = re.search(r"(\{[\s\S]*\})", text)
        candidate = brace.group(1) if brace else ""

    if not candidate:
        return []

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return []

    actions = parsed.get("actions", []) if isinstance(parsed, dict) else []
    if not isinstance(actions, list):
        return []
    return [a for a in actions if isinstance(a, dict)]


def _approval_checkpoint(
    title: str,
    revised_prompt: str,
    current_prompt: str,
) -> dict[str, Any]:
    console.rule(title)
    console.print("A rewrite was proposed by the review agent.")
    approved = Confirm.ask("Approve this rewrite and continue loop?", default=True)
    if approved:
        return {
            "approved": True,
            "selected_prompt": revised_prompt,
            "note": "rewrite approved by human",
        }

    use_manual = Confirm.ask("Provide a manual replacement prompt instead?", default=False)
    if use_manual:
        manual = Prompt.ask("Enter replacement prompt")
        selected = manual.strip() or current_prompt
        return {
            "approved": False,
            "selected_prompt": selected,
            "note": "rewrite rejected, manual prompt provided",
        }

    return {
        "approved": False,
        "selected_prompt": current_prompt,
        "note": "rewrite rejected, continuing without rewrite",
    }


def _run_actions(actions: list[dict[str, Any]], workspace_root: Path) -> list[str]:
    logs: list[str] = []
    for action in actions:
        action_type = str(action.get("type", "")).lower()
        path = str(action.get("path", "")).strip()
        if not path:
            continue

        if action_type == "mkdir":
            logs.append(create_folder(workspace_root, path))
        elif action_type == "write":
            content = str(action.get("content", ""))
            logs.append(write_file(workspace_root, path, content))
        elif action_type == "edit":
            find = str(action.get("find", ""))
            replace = str(action.get("replace", ""))
            logs.append(edit_file(workspace_root, path, find, replace))
    return logs


def agent1_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    out = _invoke("agent1", SYSTEM_AGENT_1, state["user_prompt"], ctx.config)
    return {"agent1_summary": out}


def agent2_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = f"Original user input:\n{state['user_prompt']}\n\nAgent1 summary:\n{state['agent1_summary']}"
    out = _invoke("agent2", SYSTEM_AGENT_2, prompt, ctx.config)
    return {"agent2_prompt": out}


def agent3_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"User input:\n{state['user_prompt']}\n\n"
        f"Current production prompt:\n{state['agent2_prompt']}"
    )
    out = _invoke("agent3", SYSTEM_AGENT_3, prompt, ctx.config)

    updates: GraphState = {"agent3_review": out, "agent3_force_continue": False}
    if _review_status(out) == "REWRITE":
        revised = _extract_revised_prompt(out, state["agent2_prompt"])
        if ctx.interactive_approvals:
            decision = _approval_checkpoint(
                title="Agent 3 Approval Checkpoint",
                revised_prompt=revised,
                current_prompt=state["agent2_prompt"],
            )
            updates["agent3_human_note"] = str(decision["note"])
            updates["agent2_prompt"] = str(decision["selected_prompt"])
            if bool(decision["approved"]):
                updates["revision_count_prompt"] = state.get("revision_count_prompt", 0) + 1
            else:
                updates["agent3_force_continue"] = True
        else:
            updates["agent2_prompt"] = revised
            updates["revision_count_prompt"] = state.get("revision_count_prompt", 0) + 1
    return updates


def route_after_agent3(state: GraphState) -> str:
    if state.get("agent3_force_continue", False):
        return "agent4"
    status = _review_status(state.get("agent3_review", ""))
    if status == "REWRITE" and state.get("revision_count_prompt", 0) < state.get(
        "max_revision_loops", 2
    ):
        return "agent2"
    return "agent4"


def agent4_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"Approved production prompt:\n{state['agent2_prompt']}\n\n"
        f"Agent3 review context:\n{state['agent3_review']}"
    )
    out = _invoke("agent4", SYSTEM_AGENT_4, prompt, ctx.config)
    return {"agent4_architecture": out}


def agent5_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = f"Architecture:\n{state['agent4_architecture']}"
    out = _invoke("agent5", SYSTEM_AGENT_5, prompt, ctx.config)
    return {"agent5_database": out}


def agent6_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"Architecture context:\n{state['agent4_architecture']}\n\n"
        f"Database context:\n{state['agent5_database']}"
    )
    out = _invoke("agent6", SYSTEM_AGENT_6, prompt, ctx.config)
    return {"agent6_uiux_prompt": out}


def agent7_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = f"UI/UX prompt to review:\n{state['agent6_uiux_prompt']}"
    out = _invoke("agent7", SYSTEM_AGENT_7, prompt, ctx.config)

    updates: GraphState = {"agent7_uiux_review": out, "agent7_force_continue": False}
    if _review_status(out) == "REWRITE":
        revised = _extract_revised_prompt(out, state["agent6_uiux_prompt"])
        if ctx.interactive_approvals:
            decision = _approval_checkpoint(
                title="Agent 7 Approval Checkpoint",
                revised_prompt=revised,
                current_prompt=state["agent6_uiux_prompt"],
            )
            updates["agent7_human_note"] = str(decision["note"])
            updates["agent6_uiux_prompt"] = str(decision["selected_prompt"])
            if bool(decision["approved"]):
                updates["revision_count_ui"] = state.get("revision_count_ui", 0) + 1
            else:
                updates["agent7_force_continue"] = True
        else:
            updates["agent6_uiux_prompt"] = revised
            updates["revision_count_ui"] = state.get("revision_count_ui", 0) + 1
    return updates


def route_after_agent7(state: GraphState) -> str:
    if state.get("agent7_force_continue", False):
        return "agent9"
    status = _review_status(state.get("agent7_uiux_review", ""))
    if status == "REWRITE" and state.get("revision_count_ui", 0) < state.get("max_revision_loops", 2):
        return "agent6"
    return "agent9"


def agent9_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"Production prompt:\n{state['agent2_prompt']}\n\n"
        f"Architecture:\n{state['agent4_architecture']}\n\n"
        f"Database:\n{state['agent5_database']}\n\n"
        f"UI/UX prompt:\n{state['agent6_uiux_prompt']}"
    )
    out = _invoke("agent9", SYSTEM_AGENT_9, prompt, ctx.config)
    return {"agent9_bug_report": out}


def agent10_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"Production prompt:\n{state['agent2_prompt']}\n\n"
        f"Architecture:\n{state['agent4_architecture']}\n\n"
        f"Database:\n{state['agent5_database']}\n\n"
        f"UI/UX prompt:\n{state['agent6_uiux_prompt']}\n\n"
        f"Bug report:\n{state['agent9_bug_report']}"
    )
    out = _invoke("agent10", SYSTEM_AGENT_10, prompt, ctx.config)
    return {"agent10_security_report": out}


def agent7_feedback_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    prompt = (
        f"Current UI/UX prompt:\n{state['agent6_uiux_prompt']}\n\n"
        f"Bug report:\n{state['agent9_bug_report']}\n\n"
        f"Security report:\n{state['agent10_security_report']}\n\n"
        "Improve the UI/UX prompt while keeping the strict light-theme rules."
    )
    out = _invoke("agent7", SYSTEM_AGENT_7, prompt, ctx.config)

    if _review_status(out) == "REWRITE":
        revised = _extract_revised_prompt(out, state["agent6_uiux_prompt"])
        return {"agent7_uiux_review": out, "agent6_uiux_prompt": revised}
    return {"agent7_uiux_review": out}


def agent8_node(state: GraphState, ctx: RuntimeContext) -> GraphState:
    build_input = (
        f"Agent3 output:\n{state['agent3_review']}\n\n"
        f"Agent4 architecture:\n{state['agent4_architecture']}\n\n"
        f"Agent5 db design:\n{state['agent5_database']}\n\n"
        f"Agent6/7 uiux prompt:\n{state['agent6_uiux_prompt']}\n\n"
        f"Agent9 bug report:\n{state['agent9_bug_report']}\n\n"
        f"Agent10 security report:\n{state['agent10_security_report']}"
    )
    out = _invoke("agent8", SYSTEM_AGENT_8, build_input, ctx.config)
    actions = _extract_json_actions(out)

    execution_logs: list[str] = []
    if ctx.apply_actions and actions:
        execution_logs = _run_actions(actions, ctx.workspace_root)

    final_output = (
        "MULTI-AGENT BUILD PACKET\n\n"
        f"Agent2 Final Prompt:\n{state['agent2_prompt']}\n\n"
        f"Agent4 Architecture:\n{state['agent4_architecture']}\n\n"
        f"Agent5 Database:\n{state['agent5_database']}\n\n"
        f"Agent6/7 UI Prompt:\n{state['agent6_uiux_prompt']}\n\n"
        f"Agent9 Bug Report:\n{state['agent9_bug_report']}\n\n"
        f"Agent10 Security Report:\n{state['agent10_security_report']}\n\n"
        f"Agent8 Build Output:\n{out}\n\n"
        f"Action Execution Logs:\n{chr(10).join(execution_logs) if execution_logs else 'No actions executed.'}"
    )

    run_id = state.get("run_id", str(uuid.uuid4()))
    payload = {
        "agent1_summary": state.get("agent1_summary", ""),
        "agent2_prompt": state.get("agent2_prompt", ""),
        "agent3_review": state.get("agent3_review", ""),
        "agent4_architecture": state.get("agent4_architecture", ""),
        "agent5_database": state.get("agent5_database", ""),
        "agent6_uiux_prompt": state.get("agent6_uiux_prompt", ""),
        "agent7_uiux_review": state.get("agent7_uiux_review", ""),
        "agent3_human_note": state.get("agent3_human_note", ""),
        "agent7_human_note": state.get("agent7_human_note", ""),
        "agent8_build_packet": out,
        "agent9_bug_report": state.get("agent9_bug_report", ""),
        "agent10_security_report": state.get("agent10_security_report", ""),
        "actions": actions,
        "action_logs": execution_logs,
        "final_output": final_output,
    }

    ctx.storage.save_run(run_id=run_id, payload=payload)
    for key in (
        "agent2_prompt",
        "agent4_architecture",
        "agent5_database",
        "agent6_uiux_prompt",
        "agent9_bug_report",
        "agent10_security_report",
        "agent8_build_packet",
    ):
        ctx.storage.index_text(run_id, key, str(payload.get(key, "")))

    return {
        "agent8_build_packet": out,
        "agent8_actions": actions,
        "final_output": final_output,
        "run_id": run_id,
    }
