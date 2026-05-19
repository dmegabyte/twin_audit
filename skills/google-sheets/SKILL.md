---
name: google-sheets
description: Use when tasks in this project involve reading, validating, preparing, or updating Google Sheets data used by Twin24 workflow exports and related integrations.
---

# Google Sheets

## Overview

This local skill covers the Google Sheets flows used by this project: reading table data, preparing update payloads, and validating spreadsheet identifiers and worksheet names before a request is made.

The read-only advisory helper lives in `scripts/google_sheets_advisor.py` and is exposed through `tw sheets ...`.
Use it when a sheet should be treated as a hinting source: the helper can compare documented values against the sheet and point out drift, but it should not be treated as the final source of truth.
The helper also has a recovery mode for layout drift: it can re-detect shifted header rows and known column aliases, then flag that the sheet format had to be recovered.

Use it for project-specific work that touches:

- `spreadsheet_url`
- `spreadsheetId`
- `gid`
- worksheet names
- row/column updates
- lookup data stored in Sheets and consumed by the workflow
- advisory checks that compare documentation against live sheet values

## When To Use

Use this skill when the user asks to:

- inspect or normalize Google Sheets URLs used in the workflow
- explain how a request node reads from or writes to a table
- map a sheet lookup to workflow variables
- prepare a safe test payload for a Sheets request
- verify which sheet, tab, or range is used by a flow
- inspect or compare a sheet when the workflow needs a manual consistency check
- recover a sheet when the header row or column labels drifted slightly from the documented format

## Project Conventions

- Prefer explicit `spreadsheet_url` or `spreadsheetId` values in documentation and config.
- Treat `gid` as the worksheet/tab identifier, not a separate spreadsheet.
- Keep example values redacted unless the user explicitly asks for live credentials.
- When a workflow node uses a proxy service such as `intgr.twin24.io`, describe the integration shape, not just the raw URL.
- Treat advisory comparisons as signals: they can reveal stale documentation, but they should not overwrite workflow logic.
- If the sheet layout changes, rely on the recovery notes first, then verify the underlying doc manually before changing workflow logic.

## Quick Checks

1. Confirm which sheet the flow uses.
2. Confirm the worksheet/tab name or `gid`.
3. Confirm whether the node reads data or writes data.
4. Confirm the key columns involved in lookup or update.
5. Validate that any row/range references are consistent with the workflow variable names.
6. Use the advisory helper to surface possible sheet/document drift before trusting a value set.

## Typical Questions

- "Which sheet does this request node hit?"
- "What columns does the lookup use?"
- "What range is updated on write?"
- "How should I prepare a test spreadsheet for this flow?"
- "Does the current table still match the documented values?"
- "Which Google Sheets references are embedded in this workflow?"

## Guardrails

- Do not paste live spreadsheet contents into logs unless the user explicitly asks for them.
- Do not assume a request is safe to execute without checking whether it writes data.
- If a sheet URL contains sensitive identifiers, redact them in summaries.
- Keep this skill focused on the project's own sheet patterns instead of generic Google Sheets administration.
- Do not treat the advisory helper as authoritative when a workflow and a sheet disagree; surface the disagreement instead.
