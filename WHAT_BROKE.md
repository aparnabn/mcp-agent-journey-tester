# What broke and how I fixed it: mcp-agent-journey-tester

This file records real failures and risks found while building, deploying and hardening this project, and how each one is now guarded. The project was built through outcome-directed agentic engineering: AI agents wrote much of the code, and I set the specs, test harnesses and acceptance gates and verified the results. Evidence for this repo is thin: it was re-implemented cleanly for publication, so most entries are design guards backed by tests.

Entries marked **Guarded against** describe a failure mode the code and tests are built to stop. They are not claims that an incident happened.

## 1. Guarded against: tool arguments silently changing type

- **What broke / risk:** Agents copy example values literally. If templating turns `900` into `"900"`, a tool rejects the call or misbehaves, and the test blames the server.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Naive string substitution into JSON tool arguments.
- **Fix:** `toolcall.render` substitutes placeholders and keeps the original types for whole-value placeholders.
- **How we verify it stays fixed:** `tests/test_offline.py::test_render_keeps_types`.
- **Evidence:** `mcp_journey/toolcall.py`; test above.

## 2. Guarded against: losing track of created resources when response shapes differ

- **What broke / risk:** Different servers return the new resource's id under different keys. If the runner misses it, cleanup cannot delete what was created.
- **How it showed up:** Design guard. No incident is claimed.
- **Root cause:** Assuming every server uses one id field name.
- **Fix:** `pick()` searches nested responses for a configurable list of id keys taken from the tool map. Every created id is recorded and deleted in a `finally` block.
- **How we verify it stays fixed:** `tests/test_offline.py::test_pick`.
- **Evidence:** `mcp_journey/toolcall.py`, `mcp_journey/journey.py`.

## 3. Keeping credentials out of logs and friction notes

- **What broke / risk:** Agent-journey logs capture tool output verbatim, so keys, hosts and resource ids would end up in shared reports.
- **How it showed up:** The original notes contained environment details and had to be rebuilt for publication.
- **Root cause:** Verbose logging with no redaction step.
- **Fix:** Credentials are registered with a redactor at start-up, and every note and friction entry is scrubbed. The key is injected only into the server child process's environment.
- **How we verify it stays fixed:** `tests/test_offline.py::test_redact`. The bundled fake server lets the full journey run with no real credentials.
- **Evidence:** Build session notes (16 December 2026); `mcp_journey/redact.py`.

## Lessons that changed how I build

- **Test agents the way agents behave.** They copy examples, retry on vague errors and choose tools from descriptions, so the harness has to model that, not just HTTP status codes.
- **Redaction is part of the harness, not a clean-up step afterwards.**
