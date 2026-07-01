# SRE Incident Assistant (LangGraph + MCP)

A chatbot that investigates incidents. Describe the symptom; it queries
Prometheus, Elastic, Azure, runbooks and the wiki through MCP servers,
then returns findings plus a recommended fix, with every finding traced
to a tool result.

**Current mode:** all MCP servers are file-backed - they read sample data
from `test_data/`. When your real backends are ready, you swap the inside
of each server (see "Going live" below). The orchestrator never changes.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # then put your API key in .env
python main.py
```

Try:

```
Why is checkout failing? Started around 14:23 today, service is api-checkout.
What deployed to api-checkout in the last hour?
Is there a known issue about connection pool exhaustion?
payments-svc pods are OOMKilled - what should I check?
```

Requires Python 3.11+. Every investigation writes an audit trace to
`logs/trace_*.json` (which tools ran, what they returned, the final answer).

## Project layout

```
main.py                      CLI chat entry
orchestrator/
  runtime.py                 node 1 normalize + node 2 build context
  graph.py                   nodes 3-8: the LangGraph agent loop
  state.py                   graph state (messages, iterations, trace)
  guardrails.py              node 5: allowlist + destructive-verb block
  prompts.py                 system prompt (your SRE expertise lives here)
  servers.py                 MCP server registry (the tool menu)
mcp_servers/                 one file-backed MCP server per backend
test_data/                   sample data (one folder per backend)
logs/                        audit traces, one JSON per investigation
```

Graph shape: `call_llm -> route -> (guarded_tools -> call_llm)* -> finalize`.
The loop is capped by `MAX_ITERATIONS` (env, default 10); on exhaustion the
graph answers pending tool calls and forces a final summary.

## Going live: swapping test data for real backends

Each server file in `mcp_servers/` has a marked `DATA SOURCE` section
containing small `_fetch_*` / `_search_*` functions that currently read
JSON from `test_data/`. Two options, per backend, one at a time:

**Option A (recommended)** - keep the server, change its data source.
Edit only the functions in the DATA SOURCE section to call the real API
(commented examples are already in each file). Tool names, arguments and
return shapes stay identical, so nothing else in the repo changes.

**Option B** - use a vendor/official MCP server instead. Replace that
backend's entry in `orchestrator/servers.py` with the vendor server's
command or URL. Its tool names will differ, so also update
`ALLOWED_TOOLS` in `orchestrator/guardrails.py`.

You can migrate one backend per day; mixed mode (some real, some
test-data) works fine. To disable a backend temporarily, comment out its
entry in `orchestrator/servers.py`.

## Adding a new backend later (e.g. ServiceNow, PagerDuty, Datadog)

Three steps:
1. Add a new file under `mcp_servers/`, e.g. `servicenow_server.py`. Use
   any existing server as a template. Define `@mcp.tool()` functions with
   clear docstrings.
2. Register it in `orchestrator/servers.py` (`SERVER_CONFIG`).
3. Add its tool names to `ALLOWED_TOOLS` in `orchestrator/guardrails.py`.
   If any tool is destructive (writes back to the system), do NOT put it
   on the allowlist - the deny-regex catches common verbs but the
   allowlist is the real gate.

Update the system prompt in `orchestrator/prompts.py` to mention the new
capability so the model knows when to use it.

## Safety model

- Write/destructive tools are blocked in **code**
  (`orchestrator/guardrails.py`): a deny-regex on destructive verbs plus a
  read-only allowlist. Any tool not on the allowlist is blocked by default.
- The loop guard (`MAX_ITERATIONS`) stops runaway investigations.
- Add write actions later behind human approval - move the tool to a new
  `requires_approval` set rather than `ALLOWED_TOOLS`.

## Tuning quality

The three levers, in order of impact:
1. **Tool docstrings** in `mcp_servers/*.py` - they drive which tools the
   model picks and when.
2. **System prompt** in `orchestrator/prompts.py` - investigation strategy
   and answer format.
3. **Evals** - keep `logs/` traces from good investigations; when you change
   prompts or tools, re-run those incidents and compare.
