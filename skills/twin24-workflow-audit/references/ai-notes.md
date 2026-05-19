# Twin24 AI Notes

This file explains how to talk about AI-related logic when auditing a Twin24 workflow JSON export.

## Twin AI-related blocks and calls

Twin docs describe the `Функция` block as a simplified way to send requests to ChatGPT or AI Hub assistants.

In exports, AI behavior may appear either as:

- dedicated function-like blocks, depending on the export
- `RequestNode` calls to AI endpoints
- BPL expressions that create threads or call GPT helpers

Important distinction:

- NLU classifies or routes user answers inside scenario logic.
- `Функция`, AI Hub, or GPT requests generate or transform content via external AI models.

## How to explain AI in an audit

When the user asks "where is AI", split the answer into:

- AI call or helper
  `Функция`, GPT, or another documented AI-related block.
- External execution
  Request nodes and AI endpoints.
- Scenario usage
  Which variable, answer, or branch is affected by the model result.

## What to do when the exact page is unclear

If the exact block page is not available, explain the observed role and link the closest official Twin reference page instead of guessing.

