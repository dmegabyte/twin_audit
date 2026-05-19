---
name: twin24-bpl-builder
description: Use when tasks involve writing, fixing, explaining, or validating Twin24 BPL expressions and scripts for `Выражение`, `Функция`, request payload shaping, data preparation, or AI-related helper logic. Builds ready-to-use BPL from the user's request, asks for missing context before guessing, and explains documented BPL functions using official Twin documentation.
---

# Twin24 BPL Builder

## Overview

This skill writes Twin24 BPL code from a user request.
It is for generation, correction, and explanation of BPL that belongs in `Выражение`, `Функция`, request payload preparation, response parsing, or similar scenario-side procedural logic.

Use Twin terms precisely:

- `Выражение` for computation and transformation
- `Условие` for branching
- `Функция` for Twin AI-oriented function execution
- `Запрос к серверу` for API execution

The main output is a ready-to-use BPL snippet, followed by a brief explanation and the relevant official Twin docs anchor.

## When To Use

Use this skill when the user asks to:

- write BPL for a Twin24 scenario
- generate an expression for `Выражение`
- prepare variables before `Условие`
- build a request payload or parse a response
- rewrite a broken BPL snippet
- explain which BPL function family should be used
- map syntax to the right BPL docs section
- produce Twin-compatible helper logic for strings, dates, math, facts, HTTP, AI, UUID, or system helpers

Do not use this skill for:

- structural workflow analysis of a JSON export
- NLU routing analysis
- graph-level audits

For those, use `twin24-workflow-audit`.

## Default Workflow

1. Read the user's request and classify the target:
   - `Выражение`
   - `Функция`
   - request payload shaping
   - response parsing
   - data normalization before `Условие`
2. If the request is underspecified, ask for the minimum missing context before generating code:
   - available input variables
   - expected output variable or final value
   - target block type
   - format constraints
3. Identify the needed BPL function family from syntax and intent:
   - strings
   - math
   - dates
   - HTTP / Request / Response
   - facts
   - NLP / NLU-related helpers
   - GPT / AI helpers
   - UUID / system helpers
4. Generate the final BPL code.
5. Explain the code briefly:
   - what it changes
   - which variables it reads or writes
   - which documented BPL family it uses
6. Point to the relevant Twin docs section instead of retelling the documentation.

## Output Standard

The default answer format is:

1. final BPL code in a fenced block
2. 2-4 short lines explaining what it does
3. the BPL functions or function family used
4. the relevant official Twin docs page or section

Keep the explanation short.
Do not leave documented functions unnamed.

## Behavior Rules

- If the user provided enough context, produce final code directly.
- If the context is missing critical details, ask concise follow-up questions before writing final code.
- Do not guess undocumented syntax when the docs anchor is unclear.
- If the exact function is unclear, identify the closest documented family and say so explicitly.
- Do not call branching logic BPL just because it uses values prepared by `Выражение`.
- If the user gives a broken snippet, preserve the intent and return a corrected version, not just a critique.
- If a request actually concerns workflow structure or node behavior, route to `twin24-workflow-audit`.

## References

- `references/bpl-builder-workflow.md`
  Use for the generation workflow, clarification rules, and response shape.
- `references/bpl-patterns.md`
  Use for common BPL construction patterns and ready-made prompt-to-code mappings.
- `references/bpl-function-families.md`
  Use when you need to map syntax or intent to the right BPL function family and docs section.
- `../twin24-workflow-audit/references/bpl-notes.md`
  Use for the shared BPL interpretation rules already established in this repository.
- `../twin24-workflow-audit/references/docs-links.md`
  Use to open the official Twin pages for BPL, functions, `Функция`, and related blocks.

## Guardrails

- This skill should prefer official Twin documentation over memory when naming BPL functions or families.
- Do not copy large chunks of documentation into the answer.
- Explain the role of each documented BPL function that appears in the final snippet.
- Prefer practical code over abstract theory.
- If the user asks for a script that depends on runtime data not yet defined, ask for the missing variables first.
