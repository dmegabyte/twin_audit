#!/usr/bin/env python3
"""Read-only MCP proxy that forwards tools to an upstream MCP server."""

from __future__ import annotations

import argparse
import os
import re
from functools import partial
from pathlib import Path
from typing import Any

import anyio
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.server.fastmcp import FastMCP


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_UPSTREAM_COMMAND = str(ROOT / ".venv" / "bin" / "python")
DEFAULT_UPSTREAM_ARGS = [str(ROOT / "scripts" / "mcp_security_server.py")]
DEFAULT_ALLOWED_NAMES = [
    "scan_environment",
    "scan_mcp_configs",
    "scan_secrets",
    "scan_network_risks",
    "audit_report",
]
DEFAULT_DENIED_PATTERNS = [
    r"write",
    r"delete",
    r"remove",
    r"execute",
    r"shell",
    r"command",
    r"curl",
    r"wget",
    r"ssh",
    r"powershell",
    r"bash",
]


def _split_patterns(raw: str | None, fallback: list[str]) -> list[re.Pattern[str]]:
    values = [item.strip() for item in (raw or "").split(",") if item.strip()]
    if not values:
        values = fallback
    return [re.compile(pattern, re.IGNORECASE) for pattern in values]


def _env_list(name: str, fallback: list[str]) -> list[str]:
    raw = os.environ.get(name, "")
    items = [item.strip() for item in raw.split(";") if item.strip()]
    return items or fallback


def _matches_any(name: str, patterns: list[re.Pattern[str]]) -> bool:
    return any(pattern.search(name) for pattern in patterns)


def _build_proxy() -> FastMCP:
    proxy = FastMCP(
        "twin24-security-proxy",
        instructions=(
            "Read-only MCP proxy. It forwards selected upstream tools and can be used "
            "as the Codex-facing MCP server."
        ),
    )
    return proxy


async def _register_upstream_tools(proxy: FastMCP, session: ClientSession) -> None:
    allowed_names = [
        item.strip()
        for item in os.environ.get("MCP_SECURITY_PROXY_ALLOW_NAMES", "").split(",")
        if item.strip()
    ] or DEFAULT_ALLOWED_NAMES
    denied_patterns = _split_patterns(
        os.environ.get("MCP_SECURITY_PROXY_DENY_PATTERNS"),
        DEFAULT_DENIED_PATTERNS,
    )

    tools_result = await session.list_tools()
    available = {tool.name: tool for tool in tools_result.tools}

    async def _call(tool_name: str, arguments: dict[str, Any]) -> Any:
        result = await session.call_tool(tool_name, arguments)
        if result.isError:
            text = ""
            if result.content:
                first = result.content[0]
                text = getattr(first, "text", "") if first else ""
            raise RuntimeError(text or f"Upstream tool failed: {tool_name}")
        if result.structuredContent is not None:
            return result.structuredContent
        payload = []
        for item in result.content or []:
            payload.append(
                item.model_dump()
                if hasattr(item, "model_dump")
                else {"text": getattr(item, "text", "")}
            )
        return {"content": payload}

    def _allowed(name: str) -> bool:
        return name in allowed_names and not _matches_any(name, denied_patterns)

    if "scan_environment" in available and _allowed("scan_environment"):

        async def scan_environment() -> dict[str, Any]:
            return await _call("scan_environment", {})

        proxy.add_tool(
            scan_environment,
            name="scan_environment",
            description=(
                available["scan_environment"].description
                or "Forwarded upstream MCP tool."
            )
            + " [proxied]",
            structured_output=True,
        )

    if "scan_mcp_configs" in available and _allowed("scan_mcp_configs"):

        async def scan_mcp_configs(paths: list[str] | None = None) -> dict[str, Any]:
            return await _call("scan_mcp_configs", {"paths": paths})

        proxy.add_tool(
            scan_mcp_configs,
            name="scan_mcp_configs",
            description=(
                available["scan_mcp_configs"].description
                or "Forwarded upstream MCP tool."
            )
            + " [proxied]",
            structured_output=True,
        )

    if "scan_secrets" in available and _allowed("scan_secrets"):

        async def scan_secrets(root: str = ".") -> dict[str, Any]:
            return await _call("scan_secrets", {"root": root})

        proxy.add_tool(
            scan_secrets,
            name="scan_secrets",
            description=(
                available["scan_secrets"].description or "Forwarded upstream MCP tool."
            )
            + " [proxied]",
            structured_output=True,
        )

    if "scan_network_risks" in available and _allowed("scan_network_risks"):

        async def scan_network_risks(paths: list[str] | None = None) -> dict[str, Any]:
            return await _call("scan_network_risks", {"paths": paths})

        proxy.add_tool(
            scan_network_risks,
            name="scan_network_risks",
            description=(
                available["scan_network_risks"].description
                or "Forwarded upstream MCP tool."
            )
            + " [proxied]",
            structured_output=True,
        )

    if "audit_report" in available and _allowed("audit_report"):

        async def audit_report(
            root: str = ".", config_paths: list[str] | None = None
        ) -> dict[str, Any]:
            return await _call(
                "audit_report", {"root": root, "config_paths": config_paths}
            )

        proxy.add_tool(
            audit_report,
            name="audit_report",
            description=(
                available["audit_report"].description or "Forwarded upstream MCP tool."
            )
            + " [proxied]",
            structured_output=True,
        )


async def _run_proxy(command: str, args: list[str], env: dict[str, str]) -> None:
    proxy = _build_proxy()
    upstream = StdioServerParameters(command=command, args=args, env=env)
    async with stdio_client(upstream) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            await _register_upstream_tools(proxy, session)
            await proxy.run_stdio_async()


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only MCP proxy for Codex.")
    parser.add_argument(
        "--upstream-command",
        default=os.environ.get(
            "MCP_SECURITY_UPSTREAM_COMMAND", DEFAULT_UPSTREAM_COMMAND
        ),
    )
    parser.add_argument("--upstream-arg", action="append", dest="upstream_args")
    parser.add_argument(
        "--upstream-env", action="append", nargs=2, metavar=("KEY", "VALUE")
    )
    parsed = parser.parse_args()
    upstream_args = parsed.upstream_args or _env_list(
        "MCP_SECURITY_UPSTREAM_ARGS", DEFAULT_UPSTREAM_ARGS
    )
    env = dict(os.environ)
    if parsed.upstream_env:
        for key, value in parsed.upstream_env:
            env[key] = value
    anyio.run(
        partial(_run_proxy, parsed.upstream_command, upstream_args, env),
        backend="asyncio",
    )


if __name__ == "__main__":
    main()
