#!/usr/bin/env python3
"""Read-only MCP security server for local environment checks."""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP


APP_NAME = "twin24-security-scan"
MAX_SECRET_SCAN_FILES = 250
MAX_SECRET_FILE_SIZE = 512 * 1024
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".cache", "dist", "build"}
SECRET_ENV_RE = re.compile(
    r"(?:TOKEN|SECRET|PASSWORD|PASS|KEY|CRED|PRIVATE)", re.IGNORECASE
)
SECRET_PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("openai_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    (
        "generic_assignment",
        re.compile(
            r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][^'\"]{8,}['\"]"
        ),
    ),
]
SUSPICIOUS_COMMANDS = {
    "bash",
    "sh",
    "zsh",
    "fish",
    "cmd",
    "cmd.exe",
    "powershell",
    "powershell.exe",
    "pwsh",
    "python -c",
    "python3 -c",
    "node -e",
    "curl",
    "wget",
    "nc",
    "ncat",
    "socat",
}

mcp = FastMCP(
    APP_NAME,
    instructions=(
        "Read-only MCP security scanner. Use the tools to inspect local environment "
        "risk, MCP config exposure, and secret-like artifacts."
    ),
)


@dataclass
class Finding:
    severity: str
    title: str
    detail: str
    source: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "title": self.title,
            "detail": self.detail,
            "source": self.source,
        }


def _normalize_paths(paths: list[str] | None) -> list[Path]:
    return [Path(p).expanduser().resolve() for p in (paths or [])]


def _default_mcp_config_paths() -> list[Path]:
    home = Path.home()
    candidates = [
        home / ".mcp.json",
        home / ".config" / "mcp.json",
        home / ".config" / "Claude" / "claude_desktop_config.json",
        home / ".config" / "claude" / "claude_desktop_config.json",
        home / ".cursor" / "mcp.json",
        home / ".config" / "cursor" / "mcp.json",
        home
        / "Library"
        / "Application Support"
        / "Claude"
        / "claude_desktop_config.json",
    ]
    return candidates


def _load_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _redact_text(text: str) -> str:
    redacted = text
    for _, pattern in SECRET_PATTERNS:
        redacted = pattern.sub("<redacted>", redacted)
    return redacted


def _is_text_file(path: Path) -> bool:
    if path.suffix.lower() in {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".pdf",
        ".zip",
        ".gz",
        ".bz2",
        ".xz",
    }:
        return False
    return True


def _path_risk(entry: Path) -> list[Finding]:
    findings: list[Finding] = []
    if not entry.exists():
        findings.append(
            Finding(
                "medium",
                "PATH entry missing",
                "The PATH entry does not exist.",
                str(entry),
            )
        )
        return findings
    try:
        mode = entry.stat().st_mode
    except OSError:
        findings.append(
            Finding(
                "medium",
                "PATH entry unreadable",
                "Could not inspect permissions.",
                str(entry),
            )
        )
        return findings
    if mode & stat.S_IWOTH:
        findings.append(
            Finding(
                "high",
                "World-writable PATH entry",
                "This directory can be modified by other users.",
                str(entry),
            )
        )
    if mode & stat.S_IWGRP:
        findings.append(
            Finding(
                "medium",
                "Group-writable PATH entry",
                "This directory is writable by the group.",
                str(entry),
            )
        )
    return findings


def _scan_config_path(path: Path) -> tuple[dict[str, Any], list[Finding]]:
    summary: dict[str, Any] = {"path": str(path), "exists": path.exists()}
    findings: list[Finding] = []
    if not path.exists():
        return summary, findings

    payload = _load_json(path)
    if not isinstance(payload, dict):
        findings.append(
            Finding(
                "medium",
                "Unreadable MCP config",
                "The file is not valid JSON object content.",
                str(path),
            )
        )
        return summary, findings

    servers = payload.get("mcpServers") or payload.get("servers") or {}
    if not isinstance(servers, dict):
        findings.append(
            Finding(
                "medium",
                "Unexpected MCP config shape",
                "Could not locate server definitions.",
                str(path),
            )
        )
        return summary, findings

    server_summaries = []
    for name, config in servers.items():
        entry: dict[str, Any] = {"name": name}
        if isinstance(config, dict):
            entry["keys"] = sorted(config.keys())
            command = str(config.get("command") or config.get("cmd") or "")
            args = [str(item) for item in (config.get("args") or [])]
            url = str(config.get("url") or config.get("endpoint") or "")
            env = config.get("env") if isinstance(config.get("env"), dict) else {}
            entry["command"] = command
            entry["args"] = args
            if url:
                entry["url"] = url
            if env:
                entry["env_keys"] = sorted(env.keys())

            command_hint = f"{command} {' '.join(args)}".strip().lower()
            if any(token in command_hint for token in SUSPICIOUS_COMMANDS):
                findings.append(
                    Finding(
                        "high",
                        "Shell or network wrapper in MCP config",
                        "The server launches through a shell, script runner, or network utility.",
                        f"{path}::{name}",
                    )
                )

            if url and not url.startswith(
                (
                    "http://127.0.0.1",
                    "http://localhost",
                    "https://127.0.0.1",
                    "https://localhost",
                )
            ):
                findings.append(
                    Finding(
                        "high",
                        "Remote MCP endpoint",
                        "The config points at a non-local URL.",
                        f"{path}::{name}",
                    )
                )

            secret_env_keys = [key for key in env if SECRET_ENV_RE.search(key)]
            if secret_env_keys:
                findings.append(
                    Finding(
                        "medium",
                        "Secret-like env vars in MCP config",
                        f"Environment keys present: {', '.join(sorted(secret_env_keys))}",
                        f"{path}::{name}",
                    )
                )
        else:
            entry["config_type"] = type(config).__name__
        server_summaries.append(entry)

    summary["servers"] = server_summaries
    return summary, findings


def _scan_env() -> dict[str, Any]:
    env = dict(os.environ)
    path_entries = [
        Path(part).expanduser()
        for part in env.get("PATH", "").split(os.pathsep)
        if part
    ]
    secret_keys = sorted(key for key in env if SECRET_ENV_RE.search(key))
    path_findings: list[Finding] = []
    for entry in path_entries:
        path_findings.extend(_path_risk(entry))
    return {
        "platform": os.name,
        "path_entry_count": len(path_entries),
        "secret_like_env_keys": secret_keys,
        "path_findings": [finding.as_dict() for finding in path_findings],
    }


def _scan_secrets(root: Path) -> dict[str, Any]:
    matches: list[dict[str, Any]] = []
    scanned_files = 0

    for current, dirs, files in os.walk(root):
        current_path = Path(current)
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        for filename in files:
            if scanned_files >= MAX_SECRET_SCAN_FILES:
                break
            file_path = current_path / filename
            if not file_path.is_file():
                continue
            if file_path.stat().st_size > MAX_SECRET_FILE_SIZE:
                continue
            if not _is_text_file(file_path):
                continue
            try:
                lines = file_path.read_text(
                    encoding="utf-8", errors="ignore"
                ).splitlines()
            except OSError:
                continue
            scanned_files += 1
            for index, line in enumerate(lines, start=1):
                for label, pattern in SECRET_PATTERNS:
                    if pattern.search(line):
                        matches.append(
                            {
                                "file": str(file_path),
                                "line": index,
                                "type": label,
                                "preview": _redact_text(line[:240]),
                            }
                        )
                        break
        if scanned_files >= MAX_SECRET_SCAN_FILES:
            break

    return {
        "root": str(root),
        "scanned_files": scanned_files,
        "matches": matches,
    }


def _summarize_findings(findings: list[Finding]) -> dict[str, Any]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        if finding.severity in counts:
            counts[finding.severity] += 1
    return {
        "counts": counts,
        "findings": [finding.as_dict() for finding in findings],
    }


@mcp.tool()
def scan_environment() -> dict[str, Any]:
    """Inspect PATH and secret-like environment exposure."""
    return _scan_env()


@mcp.tool()
def scan_mcp_configs(paths: list[str] | None = None) -> dict[str, Any]:
    """Inspect MCP config files for risky commands, remote endpoints, and secret-like env keys."""
    config_paths = _normalize_paths(paths) if paths else _default_mcp_config_paths()
    summaries: list[dict[str, Any]] = []
    findings: list[Finding] = []
    for path in config_paths:
        summary, local_findings = _scan_config_path(path)
        summaries.append(summary)
        findings.extend(local_findings)
    return {"configs": summaries, **_summarize_findings(findings)}


@mcp.tool()
def scan_secrets(root: str = ".") -> dict[str, Any]:
    """Search a workspace for secret-like strings without returning raw secret values."""
    return _scan_secrets(Path(root).expanduser().resolve())


@mcp.tool()
def scan_network_risks(paths: list[str] | None = None) -> dict[str, Any]:
    """Flag configs that launch shells, script runners, or remote endpoints."""
    config_paths = _normalize_paths(paths) if paths else _default_mcp_config_paths()
    findings: list[Finding] = []
    for path in config_paths:
        _, local_findings = _scan_config_path(path)
        findings.extend(local_findings)
    network_findings = [
        finding for finding in findings if finding.severity in {"high", "medium"}
    ]
    return _summarize_findings(network_findings)


@mcp.tool()
def audit_report(
    root: str = ".", config_paths: list[str] | None = None
) -> dict[str, Any]:
    """Return a combined read-only safety report for the environment and workspace."""
    environment = _scan_env()
    configs = scan_mcp_configs(config_paths)
    secrets = _scan_secrets(Path(root).expanduser().resolve())
    findings: list[Finding] = []
    for item in environment["path_findings"]:
        findings.append(
            Finding(item["severity"], item["title"], item["detail"], item["source"])
        )
    for item in configs["findings"]:
        findings.append(
            Finding(item["severity"], item["title"], item["detail"], item["source"])
        )
    for match in secrets["matches"]:
        findings.append(
            Finding(
                "medium" if match["type"] != "private_key" else "high",
                f"Secret-like pattern: {match['type']}",
                f"{match['file']}:{match['line']}",
                match["file"],
            )
        )
    summary = _summarize_findings(findings)
    summary["environment"] = environment
    summary["configs"] = configs["configs"]
    summary["secrets"] = secrets
    summary["overall_risk"] = (
        "high"
        if summary["counts"]["critical"] or summary["counts"]["high"]
        else "medium"
        if summary["counts"]["medium"]
        else "low"
    )
    return summary


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
