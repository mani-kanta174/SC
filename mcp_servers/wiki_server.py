"""Wiki / knowledge-base MCP server.

Tool contract is PERMANENT. Data source is swappable:
today it reads test_data/wiki/, later replace the function in the
DATA SOURCE section with Confluence/SharePoint search API calls,
or a vector-store query for semantic search.
"""
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("wiki")

# ----------------------------------------------------------------------
# DATA SOURCE - swap this section when the real backend is ready
# ----------------------------------------------------------------------
DATA = Path(__file__).resolve().parents[1] / "test_data" / "wiki"


def _search(query: str) -> list[dict]:
    pages = json.loads((DATA / "pages.json").read_text())["pages"]
    words = [w.lower() for w in query.split() if len(w) > 2]
    scored = []
    for p in pages:
        blob = (p["title"] + " " + " ".join(p["keywords"]) + " " + p["content"]).lower()
        score = sum(1 for w in words if w in blob)
        if score:
            scored.append((score, p))
    scored.sort(key=lambda x: -x[0])
    return [p for _, p in scored]
    # REAL IMPLEMENTATION (later):
    # resp = httpx.get(f"{CONFLUENCE_URL}/rest/api/search",
    #                  params={"cql": f'text ~ "{query}"'},
    #                  headers={"Authorization": f"Bearer {CONFLUENCE_TOKEN}"})
    # return resp.json()["results"]
# ----------------------------------------------------------------------


@mcp.tool()
def search_wiki(query: str) -> str:
    """Search the internal wiki / knowledge base for service documentation,
    architecture notes and known issues. Use to get context about a service
    or to check whether a failure pattern is a documented known issue."""
    hits = _search(query)
    if not hits:
        return f"No wiki pages matched '{query}'."
    return json.dumps(hits[:3], indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
