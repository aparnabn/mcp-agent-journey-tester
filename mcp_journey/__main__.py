"""Entry point: python -m mcp_journey [--plan] [--tool-map FILE]"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict

from .config import load_settings, load_tool_map


def write_report(j, settings) -> str:
    os.makedirs(settings.results_dir, exist_ok=True)
    path = os.path.join(settings.results_dir, "report.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"steps": [asdict(s) for s in j.steps], "friction": [asdict(f) for f in j.friction], "catalog": j.catalog, "cleanup": j.cleanup}, handle, indent=2)
    passed = sum(1 for s in j.steps if s.status == "PASS")
    with open(os.path.join(settings.results_dir, "report.md"), "w", encoding="utf-8") as handle:
        handle.write(f"# Agent journey report\n\n{passed}/{len(j.steps)} steps passed.\n\n| Step | Status | Seconds | Notes |\n|---|---|---|---|\n")
        for s in j.steps:
            handle.write(f"| {s.name} | {s.status} | {s.seconds} | {s.notes.replace('|', '/')} |\n")
        handle.write("\n## Friction\n\n")
        for f in j.friction:
            handle.write(f"- **{f.priority}** [{f.area}] {f.title}: {f.detail}\n")
    return path


async def main_async(args) -> int:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from .journey import Runner

    settings = load_settings(require_key=not args.no_key)
    tool_map = load_tool_map(args.tool_map or settings.tool_map_path)
    env = {k: os.environ[k] for k in ("PATH", "HOME", "SYSTEMROOT") if k in os.environ}
    for name in settings.forward_env:
        if name in os.environ:
            env[name] = os.environ[name]
    if settings.api_key and not args.no_key:
        env[settings.key_env_name] = settings.api_key  # reaches only the server process, never logs
    params = StdioServerParameters(command=settings.server_command, args=settings.server_args, env=env)

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            runner = Runner(session, settings, tool_map)
            try:
                await runner.run()
            finally:
                await runner.cleanup()
    path = write_report(runner.j, settings)
    print("report:", path)
    return 0 if all(s.status != "FAIL" for s in runner.j.steps) else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", action="store_true", help="print the journey steps and exit")
    parser.add_argument("--tool-map")
    parser.add_argument("--no-key", action="store_true", help="start the server without a credential (missing-key probe)")
    args = parser.parse_args()
    if args.plan:
        for step in ("list_mcp_catalog", "list_flavors/templates", "error_bad_region", "error_bad_flavor", "create_sandbox_until_active", "first_exec", "exec_semicolon / exec_and_chain", "open_port", "usage", "get_network", "stop", "start", "delete_and_confirm_gone"):
            print("-", step)
        return 0
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
