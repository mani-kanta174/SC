"""Prometheus MCP server.

Tool contract is PERMANENT. Today it reads test_data/prometheus/;
later, replace the DATA SOURCE functions with real HTTP calls to
/api/v1/query_range and /api/v1/alerts.
"""
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("prometheus")

# ----------------------------------------------------------------------
# DATA SOURCE - swap when real Prometheus is ready
# ----------------------------------------------------------------------
DATA = Path(__file__).resolve().parents[1] / "test_data" / "prometheus"


def _load() -> dict:
    return json.loads((DATA / "metrics.json").read_text())
    # REAL IMPLEMENTATION (later):
    # httpx.get(f"{PROMETHEUS_URL}/api/v1/query_range",
    #           params={"query": promql, "start": ..., "end": ..., "step": "60s"})
# ----------------------------------------------------------------------


@mcp.tool()
def list_metrics(service: str) -> str:
    """List which metrics are available for a service. Use this if unsure
    what metric names exist before querying."""
    data = _load()
    svc = data.get(service)
    if not svc:
        return f"No metrics recorded for service '{service}'."
    return json.dumps(sorted(svc.keys()))


@mcp.tool()
def query_metric(service: str, metric: str) -> str:
    """Get the recent time series for one metric of one service, e.g.
    query_metric('api-checkout', 'http_5xx_rate'). Use to confirm error
    spikes, latency changes, or resource saturation and WHEN they started."""
    data = _load()
    series = data.get(service, {}).get(metric)
    if not series:
        return (f"No data for metric '{metric}' on service '{service}'. "
                f"Call list_metrics('{service}') to see what exists.")
    return json.dumps({"service": service, "metric": metric, **series}, indent=2)


@mcp.tool()
def check_firing_alerts(service: str = "") -> str:
    """List currently firing Prometheus alerts, optionally filtered by
    service. Good early step to see what monitoring already flagged."""
    alerts = _load().get("firing_alerts", [])
    if service:
        alerts = [a for a in alerts if a["service"] == service]
    return json.dumps(alerts, indent=2) if alerts else "No alerts firing."


if __name__ == "__main__":
    mcp.run(transport="stdio")
