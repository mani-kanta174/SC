"""Shared state that flows through the LangGraph nodes."""
from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    # Full conversation: system/user/assistant/tool messages.
    # add_messages appends instead of replacing (node 7 happens for free).
    messages: Annotated[list, add_messages]
    # Loop guard: how many LLM passes this investigation has used.
    iterations: int
    # Audit trail of every tool call this turn: [{tool, args, blocked}]
    trace: list
