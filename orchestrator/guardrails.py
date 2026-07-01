"""Guardrails (node 5). Enforced in code, never trusted to the prompt.

Two layers:
1. DENY patterns  - any tool whose name matches a destructive verb is
                    blocked, even if someone adds it to a server later.
2. ALLOW list     - explicit read-only tools that may run. Anything not
                    on the list is blocked by default.

When you reach Phase 4 (write actions with human approval), move a tool
from BLOCKED to a new 'requires_approval' set instead of ALLOWED.
"""
import re

# Tools allowed to execute (read-only diagnostics).
# NOTE: no write tools currently exist on any connected server, but the
# guardrail stays in place: it will automatically block any destructive
# tool a future server adds (e.g. a real ServiceNow's update_incident,
# an Azure restart_pod, or a runbook execute_step tool).
ALLOWED_TOOLS = {
    # prometheus
    "list_metrics", "query_metric", "check_firing_alerts",
    # elastic
    "search_logs",
    # azure
    "list_deployments", "get_resource_health",
    # runbook
    "find_runbook", "get_runbook",
    # wiki
    "search_wiki",
}

# Anything matching these verbs is destructive/write - always blocked
# in the current phase, even if it appears on a server.
DENY_PATTERNS = re.compile(
    r"(delete|remove|restart|rollback|roll_back|swap|scale|exec|kill|"
    r"update|create|write|post|patch|put|deploy|drain|reboot)",
    re.IGNORECASE,
)


def check_tool_call(tool_name: str) -> tuple[bool, str]:
    """Return (allowed, reason). Called for every tool the LLM requests."""
    if DENY_PATTERNS.search(tool_name):
        return False, (f"'{tool_name}' looks like a write/destructive action. "
                       "Write actions are disabled in this phase.")
    if tool_name not in ALLOWED_TOOLS:
        return False, (f"'{tool_name}' is not on the read-only allowlist. "
                       "Add it to orchestrator/guardrails.py if it should be.")
    return True, "ok"
