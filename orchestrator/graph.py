"""The orchestrator graph (LangGraph).

Node map (matches the design we discussed):
  3. call_llm       - model reads history, decides next move
  4. route          - conditional edge: tools requested? budget left?
  5+6. guarded_tools- guardrail check, then parallel MCP execution
  7. (append)       - free via add_messages reducer on state.messages
  8. finalize       - answer any leftover tool calls on budget exhaustion,
                      force a final summary, write the audit trace

Nodes 1 (normalize) and 2 (build context) live in runtime.py because
they run once per request, before the loop.
"""
import asyncio
import json
import os
import time
from pathlib import Path
from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from orchestrator.guardrails import check_tool_call
from orchestrator.state import AgentState

MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "10"))
LOG_DIR = Path(__file__).resolve().parents[1] / "logs"


def _to_text(out) -> str:
    """MCP adapters may return a list of content blocks; flatten to text."""
    if isinstance(out, list):
        parts = []
        for block in out:
            if isinstance(block, dict) and "text" in block:
                parts.append(block["text"])
            else:
                parts.append(str(block))
        return "\n".join(parts)
    return str(out)


def build_graph(llm, tools):
    llm_with_tools = llm.bind_tools(tools)
    tools_by_name = {t.name: t for t in tools}

    # ---- node 3: call the LLM ---------------------------------------
    async def call_llm(state: AgentState):
        response = await llm_with_tools.ainvoke(state["messages"])
        return {"messages": [response],
                "iterations": state.get("iterations", 0) + 1}

    # ---- node 4: route (conditional edge) ---------------------------
    def route(state: AgentState) -> Literal["guarded_tools", "finalize"]:
        last = state["messages"][-1]
        wants_tools = bool(getattr(last, "tool_calls", None))
        if wants_tools and state["iterations"] < MAX_ITERATIONS:
            return "guarded_tools"
        return "finalize"

    # ---- nodes 5+6: guardrail check, then execute in parallel -------
    async def guarded_tools(state: AgentState):
        last = state["messages"][-1]
        results, trace, to_run = [], [], []

        for tc in last.tool_calls:
            allowed, reason = check_tool_call(tc["name"])
            trace.append({"tool": tc["name"], "args": tc["args"],
                          "blocked": not allowed})
            if allowed:
                to_run.append(tc)
            else:
                results.append(ToolMessage(
                    content=f"BLOCKED by guardrail: {reason}",
                    tool_call_id=tc["id"], name=tc["name"]))

        async def run_one(tc):
            tool = tools_by_name.get(tc["name"])
            if tool is None:
                out = f"Unknown tool '{tc['name']}'."
            else:
                try:
                    out = await tool.ainvoke(tc["args"])
                except Exception as e:  # tool failure must not kill the loop
                    out = f"Tool error in {tc['name']}: {e}"
            return ToolMessage(content=_to_text(out),
                               tool_call_id=tc["id"], name=tc["name"])

        results += await asyncio.gather(*(run_one(tc) for tc in to_run))
        return {"messages": results, "trace": trace}

    # ---- node 8: finalize --------------------------------------------
    async def finalize(state: AgentState):
        extra = []
        last = state["messages"][-1]

        # Budget exhausted mid-request: answer pending tool calls, then
        # force one summary pass WITHOUT tools so history stays valid.
        if getattr(last, "tool_calls", None):
            for tc in last.tool_calls:
                extra.append(ToolMessage(
                    content="Investigation budget exhausted; call not run.",
                    tool_call_id=tc["id"], name=tc["name"]))
            # one summary pass with the plain llm (no tools bound)
            summary = await llm.ainvoke(state["messages"] + extra)
            extra.append(summary)

        _write_trace(state)
        return {"messages": extra}

    def _write_trace(state: AgentState):
        LOG_DIR.mkdir(exist_ok=True)
        path = LOG_DIR / f"trace_{time.strftime('%Y%m%d_%H%M%S')}.json"
        path.write_text(json.dumps({
            "iterations": state.get("iterations", 0),
            "tool_calls": state.get("trace", []),
            "final_answer": getattr(state["messages"][-1], "content", ""),
        }, indent=2, default=str))

    g = StateGraph(AgentState)
    g.add_node("call_llm", call_llm)
    g.add_node("guarded_tools", guarded_tools)
    g.add_node("finalize", finalize)
    g.add_edge(START, "call_llm")
    g.add_conditional_edges("call_llm", route)
    g.add_edge("guarded_tools", "call_llm")   # loop back (node 7 -> 3)
    g.add_edge("finalize", END)
    return g.compile()
