"""The agent journey: ordered steps, each recorded with status and latency; friction is logged separately.

A step is PASS (worked), FAIL (broke the journey), WARN (worked but an agent would struggle) or SKIP.
Friction entries are what a human reviewer would file as bugs: unclear errors, name-vs-id mismatches,
stale examples in tool descriptions, missing tools.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from .config import Settings
from .redact import redact
from .toolcall import parse_result, pick, render


@dataclass
class Step:
    name: str
    status: str
    seconds: float
    notes: str = ""


@dataclass
class Friction:
    title: str
    detail: str
    priority: str  # P1 | P2
    area: str


@dataclass
class Journey:
    steps: list[Step] = field(default_factory=list)
    friction: list[Friction] = field(default_factory=list)
    catalog: dict[str, Any] = field(default_factory=dict)
    cleanup: dict[str, Any] = field(default_factory=dict)


class Runner:
    def __init__(self, session: Any, settings: Settings, tool_map: dict) -> None:
        self.s, self.session, self.map = settings, session, tool_map
        self.j = Journey()
        self.created: list[str] = []  # ids created by THIS run: the only things cleanup may delete
        self.run_tag = uuid.uuid4().hex[:6]

    # -- plumbing ---------------------------------------------------------------------------
    def values(self, **extra: Any) -> dict[str, Any]:
        base = {"region": self.s.region, "flavor": self.s.flavor, "template": self.s.template, "ttl": self.s.ttl_seconds}
        base.update(extra)
        return base

    async def op(self, logical: str, **values: Any) -> tuple[bool, Any, str]:
        spec = self.map[logical]
        args = render(spec["args"], self.values(**values))
        try:
            result = await self.session.call_tool(spec["tool"], args)
        except Exception as exc:  # protocol-level failure
            return False, None, repr(exc)
        return parse_result(result)

    def record(self, name: str, status: str, started: float, notes: str = "") -> None:
        self.j.steps.append(Step(name, status, round(time.perf_counter() - started, 3), redact(notes, 400)))
        print(f"[{status:4}] {name} ({self.j.steps[-1].seconds}s) {self.j.steps[-1].notes[:90]}", flush=True)

    def friction(self, title: str, detail: str, priority: str, area: str) -> None:
        self.j.friction.append(Friction(title, redact(detail, 400), priority, area))

    def id_of(self, data: Any) -> str | None:
        return pick(data, self.map.get("_response_paths", {}).get("id", ["id"]))

    async def wait_status(self, rid: str, wanted: set[str], limit: float = 90) -> str | None:
        deadline, status = time.time() + limit, None
        while time.time() < deadline:
            ok, data, _ = await self.op("describe", id=rid)
            status = pick(data, self.map.get("_response_paths", {}).get("status", ["status"])) if ok else None
            if status and str(status).upper() in {w.upper() for w in wanted}:
                return str(status)
            await _sleep(2)
        return status

    # -- the journey ------------------------------------------------------------------------
    async def run(self) -> Journey:
        await self.catalog()
        await self.negative_cases()
        rid = await self.create()
        if rid:
            await self.use(rid)
            await self.lifecycle(rid)
            await self.remove(rid)
        return self.j

    async def catalog(self) -> None:
        t0 = time.perf_counter()
        listing = await self.session.list_tools()
        names = [t.name for t in listing.tools]
        mapped = {spec["tool"] for key, spec in self.map.items() if isinstance(spec, dict) and "tool" in spec}
        missing = sorted(mapped - set(names))
        self.j.catalog = {"tool_count": len(names), "mapped_tools_missing": missing}
        self.record("list_mcp_catalog", "PASS" if not missing else "FAIL", t0, f"tools={len(names)} missing_mapped={missing}")
        for tool in listing.tools:
            if not (tool.description or "").strip():
                self.friction(f"tool {tool.name} has no description", "An agent chooses tools by description.", "P2", "docs")
        for logical in ("list_flavors", "list_templates"):
            t0 = time.perf_counter()
            ok, data, raw = await self.op(logical)
            self.record(logical, "PASS" if ok else "FAIL", t0, raw[:200])

    async def negative_cases(self) -> None:
        t0 = time.perf_counter()
        spec = self.map["list_flavors"]
        result = await self.session.call_tool(spec["tool"], render(spec["args"], self.values(region=self.s.bad_region)))
        ok, _data, raw = parse_result(result)
        clear = (not ok) and any(w in raw.lower() for w in ("region", "unknown", "invalid", "not found"))
        self.record("error_bad_region", "PASS" if clear else "WARN", t0, raw[:200])
        if ok:
            self.friction("bad region returns success", "An agent cannot tell a typo from an empty catalogue.", "P2", "errors")
        elif not clear:
            self.friction("bad region error is not actionable", raw[:200], "P2", "errors")

        t0 = time.perf_counter()
        ok, _d, raw = await self.op("create", name=f"{self.s.name_prefix}-{self.run_tag}-bad", flavor="no-such-size")
        self.record("error_bad_flavor", "PASS" if not ok else "FAIL", t0, raw[:200])
        if ok:  # something was created by a negative test: track it for cleanup
            rid = self.id_of(_d)
            if rid:
                self.created.append(rid)

    async def create(self) -> str | None:
        t0 = time.perf_counter()
        name = f"{self.s.name_prefix}-{self.run_tag}"
        ok, data, raw = await self.op("create", name=name)
        rid = self.id_of(data) if ok else None
        if rid:
            self.created.append(rid)
        if not ok or not rid:
            self.record("create_sandbox", "FAIL", t0, raw[:300])
            return None
        status = await self.wait_status(rid, {"ACTIVE", "RUNNING", "READY"})
        self.record("create_sandbox_until_active", "PASS" if status else "FAIL", t0, f"final_status={status}")
        return rid

    async def use(self, rid: str) -> None:
        t0 = time.perf_counter()
        ok, data, raw = await self.op("exec", id=rid, cmd="echo agent-ready")
        self.record("first_exec", "PASS" if ok and "agent-ready" in raw else "FAIL", t0, raw[:200])
        # Shell metacharacters are legitimate in agent commands; edge filters often mis-handle them.
        for label, cmd in (("exec_semicolon", "echo one; echo two"), ("exec_and_chain", "echo one && echo two")):
            t0 = time.perf_counter()
            ok, data, raw = await self.op("exec", id=rid, cmd=cmd)
            self.record(label, "PASS" if ok and "two" in raw else "WARN", t0, raw[:200])
            if not ok:
                self.friction(f"{label} rejected", "Common shell syntax fails; agents will see this constantly.", "P1", "exec")
        t0 = time.perf_counter()
        ok, _d, raw = await self.op("open_port", id=rid)
        self.record("open_port", "PASS" if ok else "WARN", t0, raw[:200])
        if ok:
            await self.op("close_port", id=rid)
        t0 = time.perf_counter()
        ok, _d, raw = await self.op("usage", id=rid)
        self.record("usage", "PASS" if ok else "WARN", t0, raw[:200])
        if not ok:
            self.friction("no usage/stats tool", "Agents cannot self-monitor cost or load.", "P2", "tools")
        ok, _d, raw = await self.op("get_network", id=rid)
        self.record("get_network", "PASS" if ok else "WARN", time.perf_counter(), raw[:200])

    async def lifecycle(self, rid: str) -> None:
        t0 = time.perf_counter()
        ok, _d, raw = await self.op("stop", id=rid)
        status = await self.wait_status(rid, {"DOWN", "STOPPED"}, limit=60) if ok else None
        self.record("stop", "PASS" if status else "FAIL", t0, f"status={status} {raw[:100]}")
        t0 = time.perf_counter()
        ok, _d, raw = await self.op("start", id=rid)
        status = await self.wait_status(rid, {"ACTIVE", "RUNNING", "READY"}, limit=90) if ok else None
        self.record("start", "PASS" if status else "FAIL", t0, f"status={status} {raw[:100]}")

    async def remove(self, rid: str) -> None:
        t0 = time.perf_counter()
        ok, _d, raw = await self.op("delete", id=rid)
        if ok and rid in self.created:
            self.created.remove(rid)
        ok2, _d2, raw2 = await self.op("describe", id=rid)
        self.record("delete_and_confirm_gone", "PASS" if ok and not ok2 else "WARN", t0, raw2[:150])

    async def cleanup(self) -> dict[str, Any]:
        """Delete only ids this run created and recorded."""
        removed = 0
        for rid in list(self.created):
            ok, _d, _raw = await self.op("delete", id=rid)
            removed += int(ok)
        self.j.cleanup = {"tracked": len(self.created), "removed": removed}
        return self.j.cleanup


async def _sleep(seconds: float) -> None:
    import asyncio

    await asyncio.sleep(seconds)
