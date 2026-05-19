# Handoff

This repository is a self-contained workspace for Twin24 workflow auditing plus the Google Sheets and Telegram integrations used by the workflow.

The audit skill should use Twin documentation names for blocks and the canonical node-audit template: block, example question, mini-scheme, break point, user effect, and conclusion.
Use the official Twin block names from the wiki as the primary vocabulary: `Настройки`, `Информация`, `Вопрос`, `Результат`, `Пустой`, `Телепорт`, `Порядковый выбор`, `Случайный выбор`, `Запрос к серверу`, `Условие`, `Выражение`, `Функция`, and `Пауза`.

## Included local skills

- `skills/twin24-workflow-audit`
- `skills/twin24-bpl-builder`
- `skills/google-sheets`
- `skills/telegram`

## What to do first

1. Open the repository in the Codex workspace.
2. Keep the `skills/` directory as part of the project.
3. If you need to export a workflow, open `js.txt`, paste it into the browser console, and save the resulting JSON download.
4. Put the exported JSON into `json/`.
5. Install the Python dependency required by the audit tool:
```bash
python3 -m pip install -r requirements.txt
```

Suggested filename format for exports:

```text
json/SAVE-<workflow-name>-<timestamp>.json
```

## Verify the workspace

Run the smoke check:

```bash
python3 skills/twin24-workflow-audit/scripts/analyze_workflow.py summary "json/SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json"
```

If that works, the local audit skill is ready.

## Which skill to use

- `twin24-workflow-audit` for workflow JSON analysis, branches, variables, requests, and traces
- `twin24-bpl-builder` for writing ready-to-use Twin24 BPL from a user request
- `google-sheets` for sheet lookup/update requests and spreadsheet validation
- `telegram` for bot notifications, `chat_id`, and message payloads

## Quick CLI launcher

Use `scripts/tw.py` as the single entrypoint for fast local runs:

```bash
python3 scripts/tw.py summary <workflow.json>
python3 scripts/tw.py explain <workflow.json>
python3 scripts/tw.py explain <workflow.json> --style brief
python3 scripts/tw.py explain <workflow.json> --style cards
python3 scripts/tw.py explain <workflow.json> --map-depth 3
python3 scripts/tw.py audit <workflow.json>
python3 scripts/tw.py vars <workflow.json>
python3 scripts/tw.py blocks <workflow.json>
python3 scripts/tw.py nlu <workflow.json>
python3 scripts/tw.py diff <old.json> <new.json>
python3 scripts/tw.py batch <folder> --recursive
python3 scripts/tw.py excel <workflow.json>
python3 scripts/tw.py sheets inspect <source>
python3 scripts/tw.py sheets compare <source> --column <name> --expected a b c
python3 scripts/tw.py sheets scan <workflow.json>
python3 scripts/tw.py setup
python3 scripts/tw.py smoke
python3 scripts/tw.py doctor
python3 scripts/tw.py env
```

`tw sheets inspect` and `tw sheets compare` include recovery heuristics for shifted header rows and known column aliases. If a sheet format changes, the helper will flag the recovery in its notes instead of silently treating the new layout as authoritative.

`tw setup` creates a repo-local `.venv/` and installs `requirements.txt` there. The `bin/tw` wrapper prefers `.venv/bin/python` automatically when it exists.

Aliases:

- `vars` -> `variables`
- `blocks` -> `information-blocks`
- `nlu` -> `nlu-map`
- `excel` -> `export-table`
- `env` -> `doctor`

Use `tw explain` first when you need a newcomer-friendly scenario report, scenario map, and branch table.
Use `tw explain --style brief` when you need a shorter overview, but still want the scenario map.
Use `tw explain --style cards` when you want branch cards instead of a table, but still want the scenario map.
Use `tw explain --map-depth 3` when the scenario needs a deeper visual map.
Use the canonical audit template from `skills/twin24-workflow-audit/references/audit-rules.md` when you need to explain where one node actually breaks the pipeline.

To run it as `tw`, add the repo `bin/` directory to `PATH` (из корня репозитория):

```bash
export PATH="$PWD/bin:$PATH"
tw help
```

For automatic shell setup, source `scripts/tw-path.sh` from `~/.bashrc` or `~/.zshrc`:

```bash
export TWIN_AUDIT_ROOT=/path/to/twin_audit
. $TWIN_AUDIT_ROOT/scripts/tw-path.sh
```

For Bash completion, source `scripts/tw-completion.sh` after the PATH snippet:

```bash
. /path/to/twin_audit/scripts/tw-completion.sh
```

Or let the launcher add both lines to your active shell rc file:

```bash
tw install-shell
tw install-shell --force
```

## Handoff rules

- Do not commit secrets into the repository.
- Pass Telegram tokens and Google Sheets credentials through the runtime or environment.
- Use `requirements.txt` as the dependency baseline.
- If Excel export is needed from the audit tool, install `openpyxl` through the requirements file.
- Analyzer and `tw` redact secret-like output by default. Use `--unsafe-output` only for local debugging when exact values are required.
