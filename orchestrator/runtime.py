"""Runtime setup for the CLI.

Covers nodes 1 and 2 of the design:
  1. normalize()      - user text -> internal shape (trivial now that we
                        have no ticket source; kept as an extension point)
  2. build_runtime()  - connect MCP servers, load the tool menu,
                        create the LLM, compile the graph
"""
import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from orchestrator.graph import build_graph
from orchestrator.prompts import SYSTEM_PROMPT
from orchestrator.servers import SERVER_CONFIG

load_dotenv()


def normalize(text: str) -> dict:
    """Node 1: currently just wraps the user's text. Extension point for
    later - e.g. detect a service name, attach conversation metadata."""
    return {"query": (text or "").strip()}


async def build_runtime():
    """Node 2 (setup part): returns (graph, system_message, tools)."""
    client = MultiServerMCPClient(SERVER_CONFIG)
    tools = await client.get_tools()

    # Provider-agnostic model selection via env, e.g.:
    #   MODEL=anthropic:claude-sonnet-4-6
    #   MODEL=azure_openai:gpt-4o          (set AZURE_OPENAI_* env vars)
    #   MODEL=openai:gpt-4o
    model_id = os.getenv("MODEL", "anthropic:claude-sonnet-4-6")
    llm = init_chat_model(model_id, temperature=0)

    graph = build_graph(llm, tools)
    return graph, SystemMessage(content=SYSTEM_PROMPT), tools


def first_turn(system_message, normalized: dict) -> list:
    """Node 2 (per-request part): assemble the opening message list."""
    return [system_message, HumanMessage(content=normalized["query"])]
