"""SRE assistant - CLI chat.

Run:  python main.py
Then ask things like:
  Why is checkout failing? Started around 14:23 today, service is api-checkout.
  What deployed to api-checkout in the last hour?
  Is there a runbook for connection pool exhaustion?
  payments-svc pods are OOMKilled and restarting - what should I check?
"""
import asyncio

from langchain_core.messages import HumanMessage

from orchestrator.runtime import build_runtime, first_turn, normalize


async def main():
    print("Starting MCP servers and loading tools...")
    graph, system_message, tools = await build_runtime()
    print(f"Ready. {len(tools)} tools loaded: "
          f"{', '.join(sorted(t.name for t in tools))}")
    print("Type your question (or 'exit').\n")

    messages = None  # conversation history across turns
    while True:
        try:
            user = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user or user.lower() in {"exit", "quit"}:
            break

        if messages is None:
            messages = first_turn(system_message, normalize(user))
        else:
            messages.append(HumanMessage(content=user))
        result = await graph.ainvoke(
            {"messages": messages, "iterations": 0, "trace": []})
        messages = result["messages"]

        # print which tools ran this turn, then the answer
        for step in result.get("trace", []):
            mark = "BLOCKED" if step["blocked"] else "ok"
            print(f"  [tool:{mark}] {step['tool']}({step['args']})")
        print(f"\nassistant> {messages[-1].content}\n")

    print("bye")


if __name__ == "__main__":
    asyncio.run(main())
