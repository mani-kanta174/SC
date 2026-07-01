"""Azure MCP server.

Tool contract is PERMANENT. Today it reads test_data/azure/;
later, replace the DATA SOURCE functions with azure-sdk / az REST calls.
"""
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("azure")

# ----------------------------------------------------------------------
# DATA SOURCE - swap when real Azure access is ready
# ----------------------------------------------------------------------
DATA = Path(__file__).resolve().parents[1] / "test_data" / "azure"


def _load() -> dict:
    return json.loads((DATA / "deployments.json").read_text())
# ----------------------------------------------------------------------


@mcp.tool()
def list_deployments(service: str) -> str:
    """List recent deployments for a service, newest first. ALWAYS check
    this when an error spike has a clear start time - a deploy just before
    the spike is the most common root cause."""
    rows = [d for d in _load()["deployments"] if d["service"] == service]
    if not rows:
        return f"No deployments recorded for '{service}'."
    rows.sort(key=lambda d: d["deployed_at"], reverse=True)
    return json.dumps(rows, indent=2)


@mcp.tool()
def get_resource_health(service: str) -> str:
    """Get Azure resource health status for a service (Available/Degraded
    and why). Use to confirm whether the platform itself sees a problem."""
    health = _load()["resource_health"].get(service)
    if not health:
        return f"No resource health entry for '{service}'."
    return json.dumps({"service": service, **health}, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
