"""A tiny in-memory MCP server that imitates a sandbox platform, for self-testing the runner.

Run the journey against it with:  MCP_SERVER_COMMAND=python MCP_SERVER_ARGS=examples/fake_sandbox_server.py \
  TARGET_API_KEY=dummy-key python -m mcp_journey
Everything here is synthetic.
"""
import json
import uuid

from mcp.server.fastmcp import FastMCP

app = FastMCP("fake-sandbox")
STATE: dict[str, dict] = {}
REGIONS = {"region-a", "region-b"}


def _check(region: str) -> None:
    if region not in REGIONS:
        raise ValueError(f"unknown region {region!r}; known regions: {sorted(REGIONS)}")


@app.tool()
def list_flavors(region: str) -> str:
    """List available sizes in a region."""
    _check(region)
    return json.dumps({"flavors": [{"name": "small"}, {"name": "large"}]})


@app.tool()
def list_templates(region: str) -> str:
    """List available templates in a region."""
    _check(region)
    return json.dumps({"templates": [{"id": "base"}]})


@app.tool()
def create_sandbox(name: str, flavor: str, template: str, ttl_seconds: int, region: str) -> str:
    """Create a sandbox."""
    _check(region)
    if flavor not in ("small", "large"):
        raise ValueError(f"flavor not found: {flavor}")
    rid = "sbx-" + uuid.uuid4().hex[:8]
    STATE[rid] = {"id": rid, "name": name, "status": "ACTIVE"}
    return json.dumps({"id": rid, "status": "ACTIVE"})


@app.tool()
def describe_sandbox(id: str, region: str) -> str:
    """Describe a sandbox."""
    if id not in STATE:
        raise ValueError("not found")
    return json.dumps(STATE[id])


@app.tool()
def list_sandboxes(region: str, limit: int = 50) -> str:
    """List sandboxes."""
    return json.dumps({"sandboxes": list(STATE.values())[:limit]})


@app.tool()
def exec_command(id: str, cmd: str, region: str) -> str:
    """Run a shell command (simulated: echoes the arguments of echo commands)."""
    if id not in STATE or STATE[id]["status"] != "ACTIVE":
        raise ValueError("sandbox not active")
    parts = [p.strip()[5:] for p in cmd.replace("&&", ";").split(";") if p.strip().startswith("echo ")]
    return json.dumps({"stdout": "\n".join(parts), "exit_code": 0})


@app.tool()
def open_port(id: str, port: int, region: str) -> str:
    """Open a port."""
    return json.dumps({"port": port, "url": "https://example.test/port"})


@app.tool()
def close_port(id: str, port: int, region: str, confirm: bool) -> str:
    """Close a port."""
    return json.dumps({"closed": port})


@app.tool()
def stop_sandbox(id: str, region: str, confirm: bool) -> str:
    """Stop a sandbox."""
    STATE[id]["status"] = "DOWN"
    return json.dumps({"status": "DOWN"})


@app.tool()
def start_sandbox(id: str, region: str, confirm: bool) -> str:
    """Start a sandbox."""
    STATE[id]["status"] = "ACTIVE"
    return json.dumps({"status": "ACTIVE"})


@app.tool()
def get_usage(id: str, region: str) -> str:
    """Get usage counters for a sandbox."""
    return json.dumps({"cpu_seconds": 1, "memory_mib": 64})


@app.tool()
def get_network(id: str, region: str) -> str:
    """Get network policy."""
    return json.dumps({"egress": {"default_action": "allow"}})


@app.tool()
def delete_sandbox(id: str, region: str, confirm: bool) -> str:
    """Delete a sandbox."""
    STATE.pop(id, None)
    return json.dumps({"deleted": id})


if __name__ == "__main__":
    app.run()
