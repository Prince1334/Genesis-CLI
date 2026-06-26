from __future__ import annotations

from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    user_prompt: str
    revision_count_prompt: int
    revision_count_ui: int
    max_revision_loops: int

    agent1_summary: str
    agent2_prompt: str
    agent3_review: str
    agent3_force_continue: bool
    agent3_human_note: str

    agent4_architecture: str
    agent5_database: str
    agent6_uiux_prompt: str
    agent7_uiux_review: str
    agent7_force_continue: bool
    agent7_human_note: str

    agent8_build_packet: str
    agent8_actions: list[dict[str, Any]]

    agent9_bug_report: str
    agent10_security_report: str

    final_output: str
    run_id: str
