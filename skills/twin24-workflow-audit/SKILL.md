---
name: twin24-workflow-audit
description: Use when tasks involve reading, auditing, comparing, batching, mapping, or explaining Twin24 workflow JSON exports. Supports extracting variables, information blocks, conditions, NLU routing, request nodes, Mermaid schemes, dialog traces, workflow diffs, human-friendly report explanations, folder-level analysis, and logical issues in Graph\\v1 / GraphSolver scenarios.
---

# Twin24 Workflow Audit

## Overview

This skill analyzes any Twin24 workflow JSON export in read-only mode. It combines a local graph analyzer with targeted Twin24 references so Codex can explain how the scenario works, where NLU is used, where BPL logic lives, where condition routing happens, and which branches or nodes may be risky.
Use Twin editor names precisely: `Настройки`, `Информация`, `Вопрос`, `Результат`, `Пустой`, `Телепорт`, `Порядковый выбор`, `Случайный выбор`, `Запрос к серверу`, `Условие`, `Выражение`, `Функция`, and `Пауза`.

If the user wants new BPL code to be written from requirements, use `twin24-bpl-builder`. This audit skill explains existing BPL and where it lives in the scenario, but it is not the primary skill for generating fresh expressions.

For BPL, keep the explanation practical and compact:

- BPL is the computation and transformation layer inside the scenario.
- It usually covers variable assignments, string/date processing, function calls, HTTP-related payload shaping, and similar procedural work.
- It does not replace `Условие`; `Условие` is branching, while `Выражение` is computation.
- We understand BPL syntax at the level of common scenario patterns, not as a full compiler.
- If the syntax is unfamiliar or only partially documented, explain the observed behavior and point to the official Twin docs instead of guessing.
- If a BPL function is present, always explain it using the official documentation and the observed role in the scenario; do not leave it unnamed.
- Use the syntax shape as a navigator for the docs: strings, math, dates, HTTP, facts, NLU/NLP, GPT, UUID, and system functions each point to a different BPL function family.

Short rule of thumb:

- if it transforms data, it is probably BPL / `Выражение`
- if it chooses a branch, it is `Условие`
- if it calls a documented BPL function, explain that function from the official docs
- if the syntax is unfamiliar, identify the closest BPL family and say what the node is doing, then link the docs

## When To Use

Use this skill when the user asks to:

- read a Twin24 or TwinAI workflow JSON export
- list variables, information blocks, conditions, requests, or branch roots
- draw a scheme of how the workflow works
- trace how a dialog will move for a question, intent, or branch
- explain where NLU is used and where the logic is rule-based
- find graph issues such as dead ends, missing defaults, dangling links, or suspicious request handling
- compare two workflow exports to see structural, variable, request, and branch changes
- batch-analyze a folder of workflow exports to find the risky scenarios first
- explain unknown Twin24 block types with help from the official docs without assuming the workflow belongs to any specific template
- keep block names aligned with the Twin documentation and note when semantics are only observed, not fully documented

## Quick Start

1. Confirm the workflow JSON path.
2. Use `tw` as the canonical entrypoint from the repo root.
3. If the environment or shell setup is unclear, verify it first:

```bash
tw doctor
tw smoke
```

4. Start with a structural pass:

```bash
tw summary /path/to/workflow.json
```

5. If the user is new to the repo or wants a plain-language walkthrough, use:

```bash
tw explain /path/to/workflow.json
```

6. Use focused commands depending on the question.

Variables:

```bash
tw vars /path/to/workflow.json
```

Информационные блоки:

```bash
tw blocks /path/to/workflow.json
```

Условия:

```bash
tw conditions /path/to/workflow.json
```

Карта NLU:

```bash
tw nlu /path/to/workflow.json
```

Запросы:

```bash
tw requests /path/to/workflow.json
```

Основные ветки:

```bash
tw branches /path/to/workflow.json
```

Полный аудит:

```bash
tw audit /path/to/workflow.json
```

Compare two exports:

```bash
tw diff /path/to/old.json /path/to/new.json
```

Batch-analyze a folder:

```bash
tw batch /path/to/folder --recursive
```

Mermaid scheme:

```bash
tw mermaid /path/to/workflow.json
```

Human-first explanation:

```bash
tw explain /path/to/workflow.json
```

Choose a shorter view:

```bash
tw explain /path/to/workflow.json --style brief
```

For a more presentation-friendly layout:

```bash
tw explain /path/to/workflow.json --style cards
```

To expand the visible scenario map:

```bash
tw explain /path/to/workflow.json --map-depth 3
```

Trace from a user query:

```bash
tw trace /path/to/workflow.json --query "where is my order"
```

Export an Excel workbook:

```bash
tw excel /path/to/workflow.json
```

If `tw` is not available, use the direct fallback:

```bash
python3 skills/twin24-workflow-audit/scripts/analyze_workflow.py summary /path/to/workflow.json
```

## Core Workflow

1. If shell or dependency state is uncertain, run `tw doctor` and `tw smoke` first.
2. Run `summary` first unless the user already points to a specific node or branch.
3. If the user asks "what is this workflow made of", follow with `branches`, `variables`, `information-blocks`, `conditions`, or `requests`.
4. If the user asks "where does NLU happen", run `nlu-map` and read `references/nlu-notes.md`.
5. If the user asks "how does this branch work", run `trace` or `mermaid` with a narrowed root and then inspect nearby nodes.
6. If the user asks "what changed", run `diff` first and then inspect `branches`, `requests`, or `variables` on the changed file.
7. If the user asks for portfolio-level triage, run `batch` and then drill into the noisiest workflows.
8. If the user asks "what is wrong here", run `audit` first, then drill into `conditions`, `requests`, or `graph` as needed.
9. If block semantics are unclear, read `references/block-catalog.md`, `references/block-examples.md`, and `references/node-types.md` first, then `references/docs-links.md` only for the specific Twin24 page you need.
10. For a risky node audit, use the canonical template from `references/audit-rules.md`: block, example question, mini-scheme, break point, user effect, conclusion.

## Commands

The analyzer script supports these subcommands:

- `summary`: high-level structure, roots, counts, defaults, request and NLU summary
- `graph`: normalized graph export
- `variables`: variable definitions, references, and suspicious gaps
- `information-blocks`: information-bearing nodes and their messages
- `conditions`: condition nodes and their outgoing logic
- `branches`: top-level branch roots from the main question or entry path
- `nlu-map`: question routing by NLU, keywords, and default edges
- `requests`: external API nodes, methods, URLs, and assignments
- `audit`: graph and logic findings, grouped by severity and explained in human language
- `mermaid`: Mermaid graph for the full flow or a chosen branch
- `trace`: likely path for a query or intent from a question block
- `explain`: newcomer-friendly scenario report with a visible scenario map, branch tables, and route steps
- `explain --style brief`: shorter report without the workspace map and next commands, but still with the scenario map
- `explain --style cards`: card-style branch layout for presentations, still with the scenario map
- `explain --map-depth`: control how many nested levels the scenario map shows
- `diff`: structural comparison of two workflow exports
- `batch`: folder-level summary and audit aggregation across many exports
- `export-table`: export workflow data to a filterable Excel workbook

Use `--output json` when you need machine-friendly data for follow-up processing.
Output is redacted by default for secret-like values and sensitive URL fragments. Use `--unsafe-output` only when exact values are required for local debugging.
When auditing one node, prefer the canonical report format from `references/audit-rules.md` instead of a vague risk list.
For first-time readers, prefer `tw explain` before diving into branch-level commands.

Common focus options:

- `--root`: narrow `branches`, `mermaid`, or `trace` to a node `id`, `marker`, or label
- `--query`: drive `trace` with a user utterance
- `--intent`: drive `trace` with an explicit intent id
- `--depth` and `--max-nodes`: limit large Mermaid renders

Workspace launcher helpers:

- `tw doctor`: verify launcher, analyzer, sample JSON, and optional dependencies
- `tw smoke`: run a bundled smoke check
- `tw explain`: show a newcomer-friendly scenario report with a scenario map and branch table
- `tw explain --style brief`: show a shorter report for large exports, still with the scenario map
- `tw explain --style cards`: show card-style branches for presentations, still with the scenario map
- `tw explain --map-depth 3`: show a deeper scenario map when the branch shape needs more context
- `tw install-shell`: add PATH and Bash completion hooks
- `tw help`: show commands and aliases

## References

- `references/node-types.md`
  Use when you need to map JSON node types to Twin24 editor blocks or explain a node's role.
- `references/block-catalog.md`
  Use when you need a short human-readable explanation of what each block does, what it is for, and what official docs to consult.
- `references/block-examples.md`
  Use when you need a quick example of how a block behaves in a real flow, especially to separate computation from branching.
- `references/explain-style.md`
  Use when you need the output style rules for newcomer-friendly report explanations.
- `references/nlu-notes.md`
  Use when the user asks about NLU routing, agents, intents, entities, phrases, or scenario integration.
- `references/bpl-notes.md`
  Use when the user asks about BPL expressions, function families, data transformation, or syntax routing.
- `references/ai-notes.md`
  Use when the user asks about AI Hub, GPT, or `Функция` blocks and external AI execution.
- `references/nlu-vs-bpl.md`
  Use when you need a short boundary note between NLU and BPL.
- `references/audit-rules.md`
  Use when explaining why a finding matters or deciding which findings to prioritize.
- `references/docs-links.md`
  Use when you need the official Twin24 wiki page for a specific block or concept.

## Guardrails

- This skill is read-only in v2. It analyzes and explains, but does not rewrite workflow JSON.
- Prefer `tw` from the repo root for examples and execution. Only fall back to the direct analyzer path when the launcher is unavailable.
- Prefer `tw explain` when the user wants a clear orientation first; it is the fastest way to show the scenario shape and branch layout.
- Work on one workflow file at a time unless the user explicitly asks for `diff` or folder-level `batch` analysis later.
- Do not assume full runtime parity from static JSON alone. `trace` is a static path estimation, not an execution engine.
- Do not label a `ConditionNode` as BPL by default. Treat BPL as expression-level computation or assignments, and treat `ConditionNode` as branching logic that consumes computed values.
- If a fragment looks like `$x = $y != ""`, explain it as a BPL-style expression or assignment only when it is inside an `Выражение` block. If it lives inside a `Условие` block, explain it as condition logic instead.
- Be careful with secrets. If the workflow contains tokens, credentials, internal URLs, chat ids, or spreadsheet identifiers, summarize their presence and redact sensitive fragments unless the user explicitly asks for exact values.
- Prefer reporting request endpoints by host, path, and purpose instead of pasting a full query string when sensitive parameters are present.
- Prefer precise node references by `id`, `marker`, or visual `label` when explaining branches.
- Keep explainer output readable in a terminal: short labels, numbered route steps, and compact tables.
- When describing nodes, use the Twin documentation term first and the JSON type only as a secondary clarification.



