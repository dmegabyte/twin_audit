#!/usr/bin/env python3
"""Quick launcher for Twin24 workflow audit commands."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ANALYZER = ROOT / "skills" / "twin24-workflow-audit" / "scripts" / "analyze_workflow.py"
EXPLAINER = ROOT / "skills" / "twin24-workflow-audit" / "scripts" / "explain_workflow.py"
SHEETS_ADVISOR = ROOT / "scripts" / "google_sheets_advisor.py"
REQS = ROOT / "requirements.txt"
DEFAULT_SMOKE = ROOT / "json" / "SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json"
VERSION = "0.1.0"
PATH_SNIPPET = ROOT / "scripts" / "tw-path.sh"
COMPLETION_SNIPPET = ROOT / "scripts" / "tw-completion.sh"
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "bin" / "python"

ALIASES = {
    "vars": "variables",
    "blocks": "information-blocks",
    "nlu": "nlu-map",
    "excel": "export-table",
    "env": "doctor",
}

COMMANDS = {
    "summary",
    "graph",
    "variables",
    "information-blocks",
    "conditions",
    "branches",
    "nlu-map",
    "requests",
    "audit",
    "mermaid",
    "trace",
    "explain",
    "diff",
    "batch",
    "export-table",
    "sheets",
}

COMMON_ARG_COMMANDS = {"branches", "mermaid", "trace", "explain"}


def preferred_python() -> Path:
    return VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable)


def runtime_has_openpyxl() -> bool:
    completed = subprocess.run(
        [str(preferred_python()), "-c", "import openpyxl"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return completed.returncode == 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tw", description="Quick launcher for Twin24 workflow audit commands.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_workflow(subparser: argparse.ArgumentParser, *, include_output: bool = True, include_focus: bool = False) -> None:
        subparser.add_argument("workflow", nargs="?", help="Path to workflow JSON")
        if include_focus:
            subparser.add_argument("--root", help="Node id, marker, or label to use as a focus root")
            subparser.add_argument("--query", help="User query text for trace")
            subparser.add_argument("--intent", help="Intent id for trace")
            subparser.add_argument("--depth", type=int, default=4, help="Graph depth from root")
            subparser.add_argument("--max-nodes", type=int, default=60, help="Node limit in rendered graph")
        if include_output:
            subparser.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
        subparser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")

    for name in sorted(COMMANDS | set(ALIASES)):
        target = ALIASES.get(name, name)
        help_text = f"Run {target} via the Twin24 analyzer"
        if target == "explain":
            help_text = "Run the human-friendly workflow explainer with a scenario map"
        if target == "sheets":
            help_text = "Run the Google Sheets advisory helper"
        subparser = subparsers.add_parser(name, help=help_text)
        if target in COMMON_ARG_COMMANDS:
            add_workflow(subparser, include_focus=True)
            if target == "explain":
                subparser.add_argument("--map-depth", type=int, default=2, help="Depth of the visual scenario map")
                subparser.add_argument("--style", choices=("report", "brief", "cards"), default="report", help="Choose between the full report, a shorter brief, or a card-style view")
                subparser.add_argument("--compact", action="store_true", help="Legacy shortcut for --style brief")
        elif target == "sheets":
            subparser.add_argument("sheet_args", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
        elif target not in {"diff", "batch", "export-table"}:
            add_workflow(subparser)
        elif target == "diff":
            subparser.add_argument("left_workflow", help="Path to the baseline workflow JSON")
            subparser.add_argument("right_workflow", help="Path to the changed workflow JSON")
            subparser.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
            subparser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")
        elif target == "batch":
            subparser.add_argument("folder", help="Folder with workflow JSON files")
            subparser.add_argument("--pattern", default="*.json", help="Glob pattern for workflow files")
            subparser.add_argument("--recursive", action="store_true", help="Search subfolders recursively")
            subparser.add_argument("--max-files", type=int, default=50, help="Maximum number of workflow files to analyze")
            subparser.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
            subparser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")
        elif target == "export-table":
            subparser.add_argument("workflow", help="Path to workflow JSON")
            subparser.add_argument("--output-path", help="Path to the .xlsx file to create")
            subparser.add_argument("--output-format", choices=("text", "json"), default="text", help="Output format")
            subparser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking workbook values")

    setup = subparsers.add_parser("setup", help="Install Python dependencies")
    smoke = subparsers.add_parser("smoke", help="Run a smoke check on the bundled sample workflow")
    smoke.add_argument("--workflow", default=str(DEFAULT_SMOKE), help="Path to a workflow JSON for the smoke check")
    install_shell = subparsers.add_parser("install-shell", help="Append PATH and completion hooks to the active shell rc file")
    install_shell.add_argument("--force", action="store_true", help="Rewrite the managed shell block even if it already exists")
    subparsers.add_parser("self-test", help="Run a local launcher smoke test suite")
    subparsers.add_parser("doctor", help="Show a readable environment and launcher health report")
    subparsers.add_parser("help", help="Show launcher help")
    subparsers.add_parser("version", help="Print launcher version")
    return parser


def run_analyzer(args: list[str]) -> int:
    completed = subprocess.run([str(preferred_python()), str(ANALYZER), *args], cwd=ROOT)
    return completed.returncode


def run_explainer(args: list[str]) -> int:
    completed = subprocess.run([str(preferred_python()), str(EXPLAINER), *args], cwd=ROOT)
    return completed.returncode


def run_sheets(args: list[str]) -> int:
    completed = subprocess.run([str(preferred_python()), str(SHEETS_ADVISOR), *args], cwd=ROOT)
    return completed.returncode


def shell_rc_path() -> Path | None:
    shell = os.environ.get("SHELL", "")
    home = Path.home()
    if shell.endswith("zsh"):
        return home / ".zshrc"
    if shell.endswith("bash"):
        return home / ".bashrc"
    if (home / ".bashrc").exists():
        return home / ".bashrc"
    if (home / ".zshrc").exists():
        return home / ".zshrc"
    return None


def install_shell_hooks(*, force: bool = False) -> int:
    rc_path = shell_rc_path()
    if rc_path is None:
        print("Could not determine a shell rc file. Set PATH manually:", file=sys.stderr)
        print(f". {PATH_SNIPPET}", file=sys.stderr)
        print(f". {COMPLETION_SNIPPET}", file=sys.stderr)
        return 1

    path_line = f". {PATH_SNIPPET}"
    completion_line = f". {COMPLETION_SNIPPET}"
    rc_path.parent.mkdir(parents=True, exist_ok=True)
    existing = rc_path.read_text(encoding="utf-8") if rc_path.exists() else ""
    block_start = "# Twin24 audit launcher START"
    block_end = "# Twin24 audit launcher END"
    block_lines = [
        block_start,
        f". {PATH_SNIPPET}",
        f". {COMPLETION_SNIPPET}",
        block_end,
    ]

    if force:
        if block_start in existing and block_end in existing:
            before, _sep, rest = existing.partition(block_start)
            _middle, _sep2, after = rest.partition(block_end)
            new_content = before.rstrip()
            if new_content:
                new_content += "\n"
            new_content += "\n".join(block_lines)
            if after.strip():
                new_content += "\n" + after.lstrip("\n")
        else:
            new_content = existing.rstrip()
            if new_content:
                new_content += "\n"
            new_content += "\n".join(block_lines)
    else:
        additions = []
        if path_line not in existing:
            additions.append(path_line)
        if completion_line not in existing:
            additions.append(completion_line)
        if not additions:
            print(f"No changes needed: {rc_path}")
            return 0
        new_content = existing.rstrip()
        if new_content:
            new_content += "\n"
        new_content += "# Twin24 audit launcher\n" + "\n".join(additions)

    if not new_content.endswith("\n"):
        new_content += "\n"
    rc_path.write_text(new_content, encoding="utf-8")
    print(f"Updated {rc_path}")
    return 0


def self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="tw-self-test-") as tmpdir:
        home = Path(tmpdir)
        excel_output = home / "self-test.xlsx"
        sheet_csv = home / "sheet.csv"
        sheet_csv.write_text(
            "shop_type,delivery\npickup,shop\nСДЭК,curier\n5POST,curier\ndepot,shop\n",
            encoding="utf-8",
        )
        recovery_csv = home / "sheet-recovery.csv"
        recovery_csv.write_text(
            "Справочник по типам\nТип выдачи,Тип доставки\npickup,shop\nСДЭК,curier\n5POST,curier\ndepot,shop\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["HOME"] = str(home)
        env["SHELL"] = "/bin/bash"
        shell_checks = [
            (
                "path-snippet",
                [
                    "bash",
                    "-lc",
                    f'. {PATH_SNIPPET} && command -v tw >/dev/null',
                ],
            ),
            (
                "completion-snippet",
                [
                    "bash",
                    "-lc",
                    f'. {PATH_SNIPPET} && . {COMPLETION_SNIPPET} && COMP_WORDS=(tw branches "{DEFAULT_SMOKE}" --root ""); COMP_CWORD=4; _tw_complete && test "${{#COMPREPLY[@]}}" -gt 0',
                ],
            ),
            (
                "install-shell-temp-home",
                [sys.executable, str(Path(__file__).resolve()), "install-shell", "--force"],
            ),
        ]

        checks = [
            ("help", [sys.executable, str(Path(__file__).resolve()), "help"], None),
            ("smoke", [sys.executable, str(Path(__file__).resolve()), "smoke"], None),
            (
                "sheets-inspect",
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "sheets",
                    "inspect",
                    str(sheet_csv),
                    "--column",
                    "shop_type",
                ],
                None,
            ),
            (
                "sheets-compare",
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "sheets",
                    "compare",
                    str(sheet_csv),
                    "--column",
                    "shop_type",
                    "--expected",
                    "pickup",
                    "СДЭК",
                    "5POST",
                    "depot",
                ],
                None,
            ),
            (
                "sheets-recovery-inspect",
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "sheets",
                    "inspect",
                    str(recovery_csv),
                    "--column",
                    "shop_type",
                ],
                None,
            ),
            (
                "sheets-recovery-compare",
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "sheets",
                    "compare",
                    str(recovery_csv),
                    "--column",
                    "order_delivery",
                    "--expected",
                    "shop",
                    "curier",
                ],
                None,
            ),
            (
                "sheets-scan",
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "sheets",
                    "scan",
                    str(DEFAULT_SMOKE),
                ],
                None,
            ),
        ]
        explain = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--style",
                "report",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain.returncode != 0 or "Обзор сценария:" not in explain.stdout or "Схема сценария:" not in explain.stdout or "Карта рабочего пространства:" not in explain.stdout:
            print("FAILED: explain", file=sys.stderr)
            return explain.returncode or 1
        explain_brief = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--style",
                "brief",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain_brief.returncode != 0 or "Карта рабочего пространства:" in explain_brief.stdout or "Обзор сценария:" not in explain_brief.stdout or "Схема сценария:" not in explain_brief.stdout:
            print("FAILED: explain-brief", file=sys.stderr)
            return explain_brief.returncode or 1
        explain_cards = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--style",
                "cards",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain_cards.returncode != 0 or "Карточки основных тем:" not in explain_cards.stdout or "Схема сценария:" not in explain_cards.stdout:
            print("FAILED: explain-cards", file=sys.stderr)
            return explain_cards.returncode or 1
        explain_map_depth = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--map-depth",
                "1",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain_map_depth.returncode != 0 or "Схема сценария:" not in explain_map_depth.stdout:
            print("FAILED: explain-map-depth", file=sys.stderr)
            return explain_map_depth.returncode or 1
        explain_compact = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--compact",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain_compact.returncode != 0 or "Карта рабочего пространства:" in explain_compact.stdout or "Обзор сценария:" not in explain_compact.stdout or "Схема сценария:" not in explain_compact.stdout:
            print("FAILED: explain-compact", file=sys.stderr)
            return explain_compact.returncode or 1
        explain_json = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "explain",
                str(DEFAULT_SMOKE),
                "--output",
                "json",
                "--style",
                "report",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if explain_json.returncode != 0:
            print("FAILED: explain-json", file=sys.stderr)
            return explain_json.returncode
        try:
            explain_payload = json.loads(explain_json.stdout)
        except json.JSONDecodeError:
            print("FAILED: explain-json did not return valid JSON", file=sys.stderr)
            return 1
        if "focusRoot" not in explain_payload or "report" not in explain_payload:
            print("FAILED: explain-json missing expected keys", file=sys.stderr)
            return 1
        recovery_inspect = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "sheets",
                "inspect",
                str(recovery_csv),
                "--column",
                "shop_type",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if recovery_inspect.returncode != 0 or "format recovery: yes" not in recovery_inspect.stdout or "header row 2" not in recovery_inspect.stdout:
            print("FAILED: sheets-recovery-inspect-output", file=sys.stderr)
            return recovery_inspect.returncode or 1
        recovery_compare = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "sheets",
                "compare",
                str(recovery_csv),
                "--column",
                "order_delivery",
                "--expected",
                "shop",
                "curier",
            ],
            cwd=ROOT,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if recovery_compare.returncode != 0 or "format recovery: yes" not in recovery_compare.stdout or "status: match" not in recovery_compare.stdout:
            print("FAILED: sheets-recovery-compare-output", file=sys.stderr)
            return recovery_compare.returncode or 1
        if runtime_has_openpyxl():
            checks.append(
                (
                    "excel-unsafe-output",
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "excel",
                        str(DEFAULT_SMOKE),
                        "--unsafe-output",
                        "--output-path",
                        str(excel_output),
                    ],
                    None,
                )
            )
        for name, cmd, extra_env in checks:
            merged_env = os.environ.copy()
            if extra_env:
                merged_env.update(extra_env)
            completed = subprocess.run(cmd, cwd=ROOT, env=merged_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if completed.returncode != 0:
                print(f"FAILED: {name}", file=sys.stderr)
                return completed.returncode

        for name, cmd in shell_checks:
            merged_env = env.copy()
            completed = subprocess.run(cmd, cwd=ROOT, env=merged_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if completed.returncode != 0:
                print(f"FAILED: {name}", file=sys.stderr)
                return completed.returncode

        rc_path = home / ".bashrc"
        if not rc_path.exists():
            print("FAILED: install-shell did not create ~/.bashrc in temp HOME", file=sys.stderr)
            return 1
        content = rc_path.read_text(encoding="utf-8")
        if str(PATH_SNIPPET) not in content or str(COMPLETION_SNIPPET) not in content:
            print("FAILED: install-shell missing expected snippet references", file=sys.stderr)
            return 1
        if runtime_has_openpyxl() and not excel_output.exists():
            print("FAILED: excel self-test did not create workbook output", file=sys.stderr)
            return 1

    print("self-test: ok")
    return 0


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def doctor() -> int:
    checks: list[CheckResult] = []
    runtime_python = preferred_python()
    checks.append(CheckResult("launcher", True, f"tw {VERSION}"))
    checks.append(CheckResult("python", True, sys.executable))
    checks.append(CheckResult("runtime-python", runtime_python.exists(), str(runtime_python)))
    checks.append(CheckResult("venv-python", VENV_PYTHON.exists(), str(VENV_PYTHON)))
    checks.append(CheckResult("analyzer", ANALYZER.exists(), str(ANALYZER)))
    checks.append(CheckResult("explainer", EXPLAINER.exists(), str(EXPLAINER)))
    checks.append(CheckResult("sheets-advisor", SHEETS_ADVISOR.exists(), str(SHEETS_ADVISOR)))
    checks.append(CheckResult("sample-json", DEFAULT_SMOKE.exists(), str(DEFAULT_SMOKE)))
    checks.append(CheckResult("requirements", REQS.exists(), str(REQS)))
    checks.append(CheckResult("path-snippet", PATH_SNIPPET.exists(), str(PATH_SNIPPET)))
    checks.append(CheckResult("completion-snippet", COMPLETION_SNIPPET.exists(), str(COMPLETION_SNIPPET)))

    try:
        openpyxl_check = subprocess.run(
            [str(runtime_python), "-c", "import openpyxl; print(openpyxl.__version__)"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if openpyxl_check.returncode == 0:
            checks.append(CheckResult("openpyxl", True, f"installed ({openpyxl_check.stdout.strip()})"))
        else:
            detail = openpyxl_check.stderr.strip() or "missing"
            checks.append(CheckResult("openpyxl", True, f"optional, missing: {detail}"))
    except Exception as exc:  # noqa: BLE001
        checks.append(CheckResult("openpyxl", True, f"optional, missing: {exc}"))

    try:
        summary = subprocess.run(
            [str(runtime_python), str(ANALYZER), "summary", str(DEFAULT_SMOKE)],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        checks.append(CheckResult("smoke-summary", summary.returncode == 0, f"exit={summary.returncode}"))
    except Exception as exc:  # noqa: BLE001
        checks.append(CheckResult("smoke-summary", False, str(exc)))

    width = max(len(item.name) for item in checks)
    failures = 0
    print(f"Twin24 launcher doctor: {ROOT}")
    for item in checks:
        status = "OK" if item.ok else "FAIL"
        if not item.ok:
            failures += 1
        print(f"- {item.name.ljust(width)}  {status}  {item.detail}")
    if failures:
        print(f"Doctor completed with {failures} issue(s).")
        return 1
    print("Doctor completed cleanly.")
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command in {"setup", "smoke", "explain", "install-shell", "self-test", "doctor", "env", "help", "version"}:
        if args.command == "setup":
            if not VENV_PYTHON.exists():
                completed = subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], cwd=ROOT)
                if completed.returncode != 0:
                    return completed.returncode
            completed = subprocess.run([str(VENV_PYTHON), "-m", "pip", "install", "-r", str(REQS)], cwd=ROOT)
            return completed.returncode
        if args.command == "smoke":
            workflow = Path(args.workflow)
            if not workflow.exists():
                parser.error(f"Smoke workflow not found: {workflow}")
            return run_analyzer(["summary", str(workflow)])
        if args.command == "explain":
            return run_explainer(sys.argv[2:])
        if args.command == "install-shell":
            return install_shell_hooks(force=args.force)
        if args.command == "self-test":
            return self_test()
        if args.command in {"doctor", "env"}:
            return doctor()
        if args.command == "help":
            parser.print_help()
            print("\nAliases:")
            for alias, target in ALIASES.items():
                print(f"- {alias} -> {target}")
            return 0
        print(VERSION)
        return 0

    command = ALIASES.get(args.command, args.command)
    if command == "sheets":
        return run_sheets(getattr(args, "sheet_args", []))
    forwarded: list[str] = [command]
    if command in {"diff", "batch"}:
        forwarded.extend(sys.argv[2:])
        return run_analyzer(forwarded)

    workflow = getattr(args, "workflow", None)
    if not workflow:
        parser.error(f"{args.command} requires a workflow path")

    forwarded.append(workflow)

    if getattr(args, "root", None):
        forwarded.extend(["--root", args.root])
    if getattr(args, "query", None):
        forwarded.extend(["--query", args.query])
    if getattr(args, "intent", None):
        forwarded.extend(["--intent", args.intent])
    if getattr(args, "depth", None) is not None:
        forwarded.extend(["--depth", str(args.depth)])
    if getattr(args, "max_nodes", None) is not None:
        forwarded.extend(["--max-nodes", str(args.max_nodes)])
    if getattr(args, "output", None):
        forwarded.extend(["--output", args.output])
    if getattr(args, "output_path", None):
        forwarded.extend(["--output", args.output_path])
    if getattr(args, "output_format", None):
        forwarded.extend(["--output-format", args.output_format])
    if getattr(args, "unsafe_output", False):
        forwarded.append("--unsafe-output")

    return run_analyzer(forwarded)


if __name__ == "__main__":
    raise SystemExit(main())
