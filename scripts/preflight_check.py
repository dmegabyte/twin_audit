#!/usr/bin/env python3
"""Pre-flight check for TWIN_AUDIT project dependencies."""
import shutil
import subprocess
import sys
import json
import os
from pathlib import Path


REQUIRED_PYTHON_PACKAGES = ["openpyxl"]
MCP_SERVERS = {
    "twin24-security-scan": {
        "path": "scripts/mcp_security_proxy.py",
        "type": "python",
        "venv": ".venv/bin/python",
    },
    "drawio-mcp": {
        "command": ["npx", "@drawio/mcp"],
        "type": "npx",
    },
    "notebooklm-mcp": {
        "path": None,
        "type": "external",
        "note": "server.py in knowledge_mcp project",
    },
}

class Check:
    def __init__(self, name, status=True, detail=""):
        self.name = name
        self.status = status
        self.detail = detail

    def __str__(self):
        icon = "OK" if self.status else "FAIL"
        return f"  [{icon}] {self.name}" + (f"  {self.detail}" if self.detail else "")

def run(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return False, str(e)

def check_python():
    results = []
    py = sys.executable
    ver = sys.version.split()[0]
    results.append(Check("Python", True, f"{py} ({ver})"))

    # venv
    venv_python = Path(".venv/bin/python")
    py_for_pkgs = py
    if venv_python.exists():
        ok, out = run([str(venv_python), "--version"])
        results.append(Check("Venv Python", ok, out if ok else "not found"))
        if ok:
            py_for_pkgs = str(venv_python)

    # packages — проверяем через venv Python
    for pkg in REQUIRED_PYTHON_PACKAGES:
        ok, out = run([py_for_pkgs, "-c", f"import {pkg}; print({pkg}.__version__)"])
        results.append(Check(f"Python package: {pkg}", ok, out if ok else "not installed"))
    
    # tw doctor
    ok, out = run([py, "scripts/tw.py", "doctor"])
    results.append(Check("tw doctor", ok, "" if ok else out[:200]))

    return results

def check_node():
    results = []
    ok, out = run(["node", "--version"])
    results.append(Check("Node.js", ok, out if ok else "not found"))
    ok, out = run(["npx", "--version"])
    results.append(Check("npx", ok, out if ok else "not found"))
    return results

def find_mcp_config():
    """Find MCP config from opencode config files (handles JSONC with comments)."""
    paths = [
        Path.home() / ".config/opencode/opencode.jsonc",
        Path.home() / ".config/opencode/opencode.json",
        Path.cwd() / ".opencode/opencode.json",
        Path.cwd() / "opencode.json",
        Path.cwd() / "opencode.jsonc",
    ]
    for cp in paths:
        if cp.exists():
            raw = cp.read_text()
            # Try to extract mcp section using pattern matching (JSONC-safe)
            # Find the "mcp" key and extract its value
            mcp_start = raw.find('"mcp"')
            if mcp_start < 0:
                continue
            # Find the opening { after "mcp":
            brace = raw.find('{', mcp_start)
            if brace < 0:
                continue
            # Count braces to find the matching closing }
            depth = 0
            mcp_end = brace
            for i in range(brace, len(raw)):
                if raw[i] == '{':
                    depth += 1
                elif raw[i] == '}':
                    depth -= 1
                    if depth == 0:
                        mcp_end = i + 1
                        break
            mcp_block = raw[brace:mcp_end]
            return mcp_block
    return None

def parse_mcp_servers(mcp_block):
    """Extract server names from MCP config block."""
    servers = {}
    # Find each top-level key in the MCP block
    import re
    keys = re.findall(r'"([^"]+)"\s*:', mcp_block)
    for key in keys:
        servers[key] = True
    return servers

def check_mcp_servers():
    results = []
    mcp_block = find_mcp_config()
    if mcp_block:
        servers = parse_mcp_servers(mcp_block)
    else:
        servers = {}

    for name, info in MCP_SERVERS.items():
        registered = name in servers
        if not registered:
            results.append(Check(f"MCP: {name}", False, "not registered in config"))
            continue

        if info["type"] == "npx":
            ok, out = run(info["command"], timeout=10)
            results.append(Check(f"MCP: {name}", ok, "npx package available" if ok else out[:100]))
        elif info["type"] == "python" and info.get("path"):
            script = Path(info["path"])
            if script.exists():
                results.append(Check(f"MCP: {name}", True, f"script found ({script})"))
            else:
                results.append(Check(f"MCP: {name}", False, f"script not found: {script}"))
        else:
            results.append(Check(f"MCP: {name}", True, info.get("note", "external")))

    return results

def check_drawio():
    results = []
    ok, _ = run(["which", "drawio"])
    results.append(Check("draw.io Desktop CLI", ok, "" if ok else "not installed (optional)"))
    # Check the generated file
    dwg = Path("workflow_architecture.drawio")
    if dwg.exists():
        results.append(Check("workflow_architecture.drawio", True, f"{dwg.stat().st_size} bytes"))
    return results

def check_env():
    results = []
    for var in ["TELEGRAM_TOKEN", "GOOGLE_SHEETS_CREDENTIALS"]:
        val = os.environ.get(var, "")
        if val:
            masked = val[:8] + "..." if len(val) > 8 else "..."
            results.append(Check(f"ENV: {var}", True, masked))
        else:
            results.append(Check(f"ENV: {var}", False, "not set (ok for local dev)"))
    return results

def auto_install():
    """Attempt to install missing Python packages via venv pip."""
    venv_python = Path(".venv/bin/python")
    if not venv_python.exists():
        return [Check("Auto-install", False, ".venv not found")]
    
    missing = []
    for pkg in REQUIRED_PYTHON_PACKAGES:
        ok, _ = run([str(venv_python), "-c", f"import {pkg}"])
        if not ok:
            missing.append(pkg)
    
    if not missing:
        return []
    
    results = []
    venv_pip = Path(".venv/bin/pip")
    for pkg in missing:
        ok, out = run([str(venv_pip), "install", pkg], timeout=60)
        if ok:
            results.append(Check(f"Auto-install: {pkg}", True, "installed"))
        else:
            results.append(Check(f"Auto-install: {pkg}", False, out[:100]))
    return results

def main():
    print("=" * 60)
    print("  TWIN_AUDIT Pre-flight Check")
    print("=" * 60)

    all_ok = True
    sections = []

    # Python
    print("\n[ Python ]")
    sec = check_python()
    for r in sec:
        print(r)
        if not r.status:
            all_ok = False
    sections.append(("Python", sec))

    # Node
    print("\n[ Node.js ]")
    sec = check_node()
    for r in sec:
        print(r)
        if not r.status:
            all_ok = False
    sections.append(("Node", sec))

    # MCP
    print("\n[ MCP Servers ]")
    sec = check_mcp_servers()
    for r in sec:
        print(r)
        if not r.status:
            all_ok = False
    sections.append(("MCP", sec))

    # draw.io
    print("\n[ draw.io ]")
    sec = check_drawio()
    for r in sec:
        print(r)
    sections.append(("Drawio", sec))

    # Env
    print("\n[ Environment ]")
    sec = check_env()
    for r in sec:
        print(r)
    sections.append(("Env", sec))

    # Auto-install
    print("\n[ Auto-install ]")
    sec = auto_install()
    if sec:
        for r in sec:
            print(r)
        sections.append(("AutoInstall", sec))
    else:
        print("  All Python packages already installed.")

    print("\n" + "=" * 60)
    if all_ok:
        print("  RESULT: ALL SYSTEMS OK")
    else:
        print("  RESULT: Some checks FAILED (see above)")
    print("=" * 60)

    return 0 if all_ok else 1

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent.parent)
    sys.exit(main())
