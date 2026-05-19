#!/usr/bin/env python3
"""Background security snapshot daemon for the local workspace."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.mcp_security_server import audit_report


def _write_snapshot(output: Path, root: Path) -> None:
    report = audit_report(str(root))
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "report": report,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Poll the security scanner and write snapshots."
    )
    parser.add_argument(
        "--root", default=str(Path.cwd()), help="Workspace root to scan"
    )
    parser.add_argument(
        "--output",
        default=str(Path.home() / ".codex" / "twin24-security-snapshot.json"),
        help="Snapshot file path",
    )
    parser.add_argument(
        "--interval", type=int, default=300, help="Polling interval in seconds"
    )
    parser.add_argument(
        "--once", action="store_true", help="Write one snapshot and exit"
    )
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()

    while True:
        _write_snapshot(output, root)
        if args.once:
            return 0
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
