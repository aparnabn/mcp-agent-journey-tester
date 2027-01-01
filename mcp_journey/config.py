"""Configuration: everything comes from environment variables or a local .env file."""
from __future__ import annotations

import json
import os
import shlex
from dataclasses import dataclass, field

from .redact import REDACT

def load_dotenv(path: str = ".env") -> None:
    """Tiny .env loader (no third-party dependency). Existing environment variables win."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


@dataclass
class Settings:
    server_command: str
    server_args: list[str]
    api_key: str
    key_env_name: str  # name of the variable the MCP server reads its key from
    region: str
    bad_region: str
    flavor: str
    template: str
    name_prefix: str
    ttl_seconds: int
    tool_map_path: str
    forward_env: list[str] = field(default_factory=list)
    results_dir: str = "results"


def load_settings(require_key: bool = True) -> Settings:
    load_dotenv()
    command = os.environ.get("MCP_SERVER_COMMAND", "").strip()
    if not command:
        raise SystemExit("MCP_SERVER_COMMAND is required (see .env.example)")
    key_env = os.environ.get("MCP_KEY_ENV_NAME", "TARGET_API_KEY")
    key = os.environ.get("TARGET_API_KEY", "")
    if require_key and not key:
        raise SystemExit("TARGET_API_KEY is required (see .env.example)")
    REDACT.add_secret(key)
    REDACT.add_url(os.environ.get("TARGET_BASE_URL"))
    return Settings(
        server_command=command,
        server_args=shlex.split(os.environ.get("MCP_SERVER_ARGS", "")),
        api_key=key,
        key_env_name=key_env,
        region=os.environ.get("TARGET_REGION", "region-a"),
        bad_region=os.environ.get("QA_BAD_REGION", "no-such-region"),
        flavor=os.environ.get("QA_FLAVOR", "small"),
        template=os.environ.get("QA_TEMPLATE", "base"),
        name_prefix=os.environ.get("QA_NAME_PREFIX", "mcpagt"),
        ttl_seconds=int(os.environ.get("QA_TTL_SECONDS", "900")),
        tool_map_path=os.environ.get("MCP_TOOL_MAP", "tool_map.example.json"),
        forward_env=[v for v in os.environ.get("MCP_FORWARD_ENV", "").split(",") if v],
    )


def load_tool_map(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
