"""MCP server registry (the 'tool menu' source).

Each entry launches one MCP server as a stdio subprocess. This is the
SINGLE place you touch when a real server replaces a file-backed one:

  Option A (recommended): keep the entry, edit the DATA SOURCE section
           inside mcp_servers/<name>_server.py to call the real API.
  Option B: replace the entry entirely with a vendor-provided MCP server,
           e.g. {"transport": "streamable_http", "url": "https://..."}
           or a different command. Tool names may differ - update
           guardrails.ALLOWED_TOOLS to match.

To temporarily disable a backend, just comment its entry out; the
orchestrator adapts to whatever tools are present.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def _stdio(server_file: str) -> dict:
    return {
        "command": PY,
        "args": [str(ROOT / "mcp_servers" / server_file)],
        "transport": "stdio",
    }


SERVER_CONFIG = {
    "prometheus": _stdio("prometheus_server.py"),
    "elastic":    _stdio("elastic_server.py"),
    "azure":      _stdio("azure_server.py"),
    "runbook":    _stdio("runbook_server.py"),
    "wiki":       _stdio("wiki_server.py"),
}
