# MCP agent-journey tester

[![CI](https://github.com/aparnabn/mcp-agent-journey-tester/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/aparnabn/mcp-agent-journey-tester/actions/workflows/ci.yml)

Drives an MCP (Model Context Protocol) server over stdio **the way a customer's AI agent would**: discover tools, make mistakes, create a resource, run commands, expose a port, stop and start, clean up. It records latency per step and a *friction list* of everything that would make an agent (or its developer) struggle.

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

> **Disclaimer:** this is a generic re-implementation of testing methods and harness patterns. It contains no proprietary data, no real endpoints, credentials, account identifiers or customer information, and it is not affiliated with any vendor. Point it only at systems you own or are explicitly authorised to test.

## The problem

MCP servers are tested like REST APIs: do the calls return 200? Agents fail differently. They choose tools from descriptions, copy example values literally, retry on vague errors, and use shell syntax that an edge filter may reject. A tool can be technically correct and still unusable by an agent. This runner exercises the real MCP tool surface end to end and turns agent-visible friction into prioritised, file-able findings.

## What a run does

1. **Catalog**: list tools, check that every tool in your mapping exists, flag tools without descriptions.
2. **Negative cases**: unknown region and unknown size/flavor. Are the errors clear enough for an agent to self-correct?
3. **Create and wait** until the resource is active.
4. **Use it**: first command, shell metacharacters (`;` and `&&`), open and close a port, usage counters, network policy.
5. **Lifecycle**: stop, start, delete, and confirm it is really gone.
6. **Cleanup**: delete only the ids this run created.
7. **Report**: `results/report.json` and `report.md` with step status, latency, and the friction list (P1/P2).

A *missing-key probe* (`--no-key`) starts the server without a credential to check that the failure message is clear.

## Components

| Path | What it is |
|---|---|
| `mcp_journey/journey.py` | The ordered journey, step recorder and friction log |
| `mcp_journey/toolcall.py` | Logical-operation to tool-call mapping, argument templating, result parsing |
| `mcp_journey/config.py` | Environment-only configuration |
| `mcp_journey/redact.py` | Secret, host, id, IP and token redaction applied to every note and friction entry |
| `tool_map.example.json` | Maps logical operations (`create`, `exec`, ...) to your server's tool names and arguments |
| `examples/fake_sandbox_server.py` | A synthetic in-memory MCP server so you can try the runner with no real platform |
| `tests/` | Offline unit tests |

See [ARCHITECTURE.md](ARCHITECTURE.md).

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                       # fill in your own values
python -m unittest discover -s tests
python -m mcp_journey --plan               # list the steps, no server started

# self-test against the bundled synthetic server (no credentials needed):
MCP_SERVER_COMMAND=python MCP_SERVER_ARGS=examples/fake_sandbox_server.py TARGET_API_KEY=dummy-key-1234 python -m mcp_journey
```

## Configure the target

Set `MCP_SERVER_COMMAND` / `MCP_SERVER_ARGS` to the command that starts your MCP server on stdio, and `TARGET_API_KEY` to a throwaway
credential. `MCP_KEY_ENV_NAME` names the environment variable your server reads its credential from; the runner injects it into the
server process only. Copy `tool_map.example.json`, change tool names and argument templates to match your server, and point
`MCP_TOOL_MAP` at it. `{placeholders}` are filled by the runner; a value that is exactly `"{ttl}"` keeps its numeric type.

All configuration comes from environment variables or a local `.env` file (ignored by git). Keys are never read from
files that are committed and never written to logs, reports or evidence.

## Safety design

- **Redaction.** Credentials are registered with the redactor at start-up; every note and friction entry is scrubbed (host names, resource ids, bearer tokens, IPs, emails, long opaque strings).
- **The key never leaves the server process.** It is injected into the child process environment only and is never printed or written.
- **Self-created-resource-only cleanup.** The runner records each id it creates and deletes only those, in a `finally` block. It never lists-and-deletes by name pattern, so pre-existing resources are untouched.
- **Read-only first.** Catalog and negative cases run before anything is created; destructive tool arguments use explicit `confirm` flags from the tool map.
- Names carry a per-run tag and a prefix you control (`QA_NAME_PREFIX`).

## Engineering notes

- [What broke and how I fixed it](WHAT_BROKE.md): real failures, root causes, fixes and the tests that keep them fixed.

## License

MIT, see [LICENSE](LICENSE).
