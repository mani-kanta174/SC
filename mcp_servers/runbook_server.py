"""Runbook MCP server.

Tool contract is PERMANENT. Today it keyword-scores test_data/runbook/;
later, swap _find for a vector search over your real runbook store/wiki.
"""
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("runbook")

# ----------------------------------------------------------------------
# DATA SOURCE - swap for vector/wiki search when ready
# ----------------------------------------------------------------------
DATA = Path(__file__).resolve().parents[1] / "test_data" / "runbook"


def _load() -> dict:
    return json.loads((DATA / "runbooks.json").read_text())


def _find(symptoms: str) -> list[dict]:
    words = {w.lower().strip(".,:") for w in symptoms.split() if len(w) > 2}
    scored = []
    for rb in _load().values():
        blob = (rb["title"] + " " + " ".join(rb["keywords"])).lower()
        score = sum(1 for w in words if w in blob)
        if score:
            scored.append((score, rb))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [rb for _, rb in scored[:3]]
# ----------------------------------------------------------------------


@mcp.tool()
def find_runbook(symptoms: str) -> str:
    """Find remediation runbooks matching an incident's symptoms. Use AFTER
    you know the service and failure mode (e.g. 'api-checkout connection
    pool exhausted 5xx') to get concrete, approved fix steps."""
    hits = _find(symptoms)
    if not hits:
        return "No runbook matched these symptoms."
    return json.dumps(hits, indent=2)


@mcp.tool()
def get_runbook(runbook_id: str) -> str:
    """Fetch one runbook in full by its id (e.g. RB-042)."""
    rb = _load().get(runbook_id.upper())
    return json.dumps(rb, indent=2) if rb else f"No runbook {runbook_id}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
