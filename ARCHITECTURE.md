# Architecture

> **How this was built:** outcome-directed agentic engineering. Aparna Narayana wrote the specs, test harnesses, acceptance gates and verification loops; AI coding agents wrote much of the code; she reviewed, tested and decided what shipped.

## Components and data flow

```mermaid
flowchart LR
  ENV[".env / environment"] --> CFG["config.load_settings()"]
  MAP["tool_map.json (logical op -> tool + args)"] --> RUN
  CFG --> RUN["Runner (journey.py)"]
  RUN -->|"render args, call_tool"| SES["MCP ClientSession (stdio)"]
  SES <-->|JSON-RPC over stdio| SRV["MCP server under test (child process)"]
  SRV -->|"HTTP / SDK"| PLAT[("Target platform (staging)")]
  RUN --> STEPS["Step log: status, latency, notes"]
  RUN --> FRIC["Friction list: P1 / P2 + area"]
  RUN --> OWN["Created-ids registry"]
  OWN -->|"cleanup (finally)"| SES
  RED["Redactor"] --> STEPS
  RED --> FRIC
  STEPS & FRIC --> REP["results/report.json + report.md"]
```

## Journey and gates

```mermaid
flowchart TD
  A["1 Catalog: tools exist? descriptions present?"] --> B["2 Negative cases: bad region, bad size"]
  B --> C["3 Create and wait until active"]
  C -->|created| D["4 Use: first exec, ; and && chains, port, usage, network"]
  C -->|failed| Z["Report"]
  D --> E["5 Lifecycle: stop, start"]
  E --> F["6 Delete and confirm gone"]
  F --> G["7 Cleanup own ids"]
  G --> Z
```

Steps 4 and later run only if a resource was created. Cleanup always runs.

## Why it is non-trivial

- **Logical operations over concrete tools.** The journey is written once against logical names; `tool_map.json` binds them to any server, including argument shape.
- **Agent-centred oracle.** A step can PASS, FAIL (journey broken) or WARN (worked, but an agent would struggle). WARN plus a friction entry is how doc and naming problems become findings.
- **Edge-filter awareness.** Shell metacharacters are exercised explicitly because an intermediary may reject them even though the product supports them.
- **Safety by construction.** Credential injection into the child process only, redaction on every output path, created-id-only cleanup.

## Extending

Add a step as an `async def` on `Runner` and call it from `run()`; add a logical operation by adding an entry to the tool map.
