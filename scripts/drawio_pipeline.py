#!/usr/bin/env python3
"""
drawio_pipeline.py — полный пайплайн:
экстракция → классификация → группировка → генерация → загрузка в drawio

Usage:
    python3 scripts/drawio_pipeline.py
    python3 scripts/drawio_pipeline.py --no-open   # только генерация без открытия
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [
    ("extract",   ROOT / "scripts" / "extract_candidates.py"),
    ("classify",  ROOT / "scripts" / "classify_branches.py"),
    ("group",     ROOT / "scripts" / "group_topics.py"),
    ("generate",  ROOT / "scripts" / "draw_scenario.py"),
]
CANDIDATES = ROOT / "scenario_candidates.json"
OUTPUT = ROOT / "scenario_flow.drawio"


def step(name, cmd):
    print(f"  [{name}]...", end=" ", flush=True)
    t0 = time.time()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    elapsed = time.time() - t0
    if r.returncode != 0:
        print(f"FAIL ({elapsed:.1f}s)")
        print(r.stderr[:500])
        sys.exit(1)
    print(f"done ({elapsed:.1f}s)")
    for line in r.stdout.strip().splitlines():
        print(f"    {line}")


def open_in_drawio(drawio_path):
    print("  [open in drawio]...", end=" ", flush=True)
    with open(drawio_path) as f:
        xml_content = f.read()

    request = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "open_drawio_xml",
            "arguments": {
                "content": xml_content,
                "lightbox": False,
                "dark": "auto",
            },
        },
    })

    t0 = time.time()
    proc = subprocess.Popen(
        ["npx", "@drawio/mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        stdout, stderr = proc.communicate(input=request + "\n", timeout=30)
        result = json.loads(stdout)
        url = result["result"]["content"][0]["text"]
        elapsed = time.time() - t0
        print(f"done ({elapsed:.1f}s)")
        print(f"    {url}")
    except Exception as e:
        print(f"FAIL: {e}")
        sys.exit(1)


def main():
    print("=== Draw.io Pipeline ===")
    for name, script in SCRIPTS:
        step(name, [sys.executable, str(script)])

    if "--no-open" not in sys.argv and OUTPUT.exists():
        open_in_drawio(OUTPUT)
    print("=== Done ===")


if __name__ == "__main__":
    main()
