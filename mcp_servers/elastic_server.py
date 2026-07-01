"""Elastic MCP server.

Tool contract is PERMANENT. Today it reads test_data/elastic/;
later, replace _search with a real Elasticsearch _search query.

Note: search_logs returns AGGREGATED patterns (message + count), not raw
lines. Keeping tool output small is what keeps the orchestrator's
context window healthy - preserve this shape in the real implementation.
"""
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("elastic")

# ----------------------------------------------------------------------
# DATA SOURCE - swap when real Elastic is ready
# ----------------------------------------------------------------------
DATA = Path(__file__).resolve().parents[1] / "test_data" / "elastic"


def _search(service: str, level: str, contains: str) -> list[dict]:
    logs = json.loads((DATA / "logs.json").read_text())["logs"]
    out = []
    for row in logs:
        if service and row["service"] != service:
            continue
        if level and row["level"] != level:
            continue
        if contains and contains.lower() not in row["message"].lower():
            continue
        out.append(row)
    return out
    # REAL IMPLEMENTATION (later): POST {ELASTIC_URL}/logs-*/_search with a
    # bool query + terms aggregation on message pattern; return top buckets.
# ----------------------------------------------------------------------


@mcp.tool()
def search_logs(service: str, level: str = "error", contains: str = "") -> str:
    """Search recent application logs for a service. Returns the TOP error
    patterns with occurrence counts (not raw lines). Use to find the actual
    failure message behind a symptom. level: error|warn|info, or '' for all.
    Optional 'contains' filters by substring."""
    rows = _search(service, level, contains)
    if not rows:
        return f"No {level or 'any'}-level logs matched for '{service}'."
    rows = sorted(rows, key=lambda r: r.get("count_similar", 1), reverse=True)[:10]
    return json.dumps(rows, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
