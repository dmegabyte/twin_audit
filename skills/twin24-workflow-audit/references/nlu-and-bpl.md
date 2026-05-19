# Twin24 NLU and BPL Notes

Deprecated: this file is kept only for backward compatibility. Use:

- `references/nlu-notes.md`
- `references/bpl-notes.md`
- `references/ai-notes.md`
- `references/nlu-vs-bpl.md`

This file explains how to talk about NLU, BPL, and AI-related logic when auditing a Twin24 workflow JSON export.

## NLU in Twin24

Twin24 uses dedicated routing from `Вопрос` blocks for understanding user answers. In JSON exports this usually appears on `QuestionNode` outgoing edges:

- `TwinAIQuestionLink`
  Use this when routing is based on intents and sometimes entities. In exports this is the main sign that NLU is active.

- `KeywordsQuestionLink`
  Use this when routing is based on keyword or phrase matching rather than intent classification.

- `DefaultQuestionLink`
  Use this when the workflow needs a fallback route if no other branch matches.

## How to explain where NLU works

Say that NLU works anywhere a `QuestionNode` / `Вопрос` contains:

- `expectedIntents`
- entity assignments
- keyword or phrase matching lists
- button-backed question links

Say that the workflow is rule-based anywhere it relies on:

- `ConditionNode`
- `RequestNode` success or default routing
- `StatementNode` or BPL-like expressions
- `PortalNode` or `EmptyNode` structural jumps

## BPL

Twin24 documentation describes `Выражение` as the block for robot logic implemented through BPL expressions. In exports, this logic often surfaces in:

- `StatementNode`
- strings that contain `$variable = ...`
- blocks or labels mentioning `BPL`

When you see BPL, explain it as scenario-side procedural logic used to:

- assign variables
- transform values
- call helper functions
- orchestrate AI or request-related state

Do not call a `ConditionNode` / `Условие` itself BPL. A `ConditionNode` may consume values that were prepared by BPL, but its role is branching/routing, not computation.

### What we understand well

We understand BPL at the level of common Twin scenario patterns:

- variable assignments
- string and date transformations
- function calls
- HTTP-related objects and payload building
- fact and queue operations
- NLU-related data processing

For audits, this is enough to explain what the expression does and where it lives in the scenario.

### What we do not promise

- full compiler-level parsing of every possible BPL construct
- exact support for undocumented or newly added functions
- interpretation of unfamiliar syntax without checking the official Twin docs

### Rule for BPL functions

If a workflow contains a BPL function, always explain it using the official Twin documentation and the observed role in the scenario.

Do not leave BPL functions unnamed or hand-wave them as "some helper":

- identify the function family or purpose when it is documented
- explain what it changes in the scenario
- mention the official docs link for the function or the closest matching BPL page

If a fragment looks like computation or assignment, treat it as `Выражение` / BPL-layer logic.
If a fragment chooses the next path, treat it as `Условие` / branching.
If the syntax is unfamiliar, describe the observed behavior and link the official Twin documentation instead of guessing.

### Syntax navigator

Use the syntax shape to choose the right BPL docs section:

- string operations, concatenation, trimming, splitting, replacement -> string functions
- math operators, rounding, comparisons on numbers -> mathematical functions
- date parsing, formatting, offsets, timestamps -> date and time functions
- HTTP objects, request payloads, response reading -> HTTP functions or Request / Response objects
- facts, lookup queries, filters, persistence -> FactQuery and FactQueryCondition
- NLU entities, intents, recognized sentence data -> NLU / NLP functions and Sentence/UserMessage objects
- GPT, assistants, chat threads, AI calls -> GPT or AI-related functions / `Функция`
- IDs, tokens, generated keys -> UUID or system functions

This is not a full parser. It is a routing rule: first identify the function family, then consult the official Twin docs for the exact syntax.

### BPL quick mapping

If you see:

- `text + text`, string splits, trims, replacements -> look at string functions
- arithmetic or numeric comparison -> look at math functions
- date parsing or formatting -> look at date and time functions
- `Request` / `Response` objects, HTTP payloads, headers, status codes -> look at HTTP functions
- `FactQuery`, `FactQueryCondition`, facts lookup, filters -> look at facts functions
- intent / entity / sentence objects -> look at NLP or NLU functions
- GPT / AI assistants / chat-thread helpers -> look at GPT or `Функция`
- UUID-like generation or system helpers -> look at UUID or system functions

Use this as a fast path when auditing: the syntax shape tells you which official BPL section to open first.

### How to describe a BPL function in an audit

Use this compact pattern:

- `What it is`: the official function name or the closest documented Twin BPL category
- `What it does`: the observed scenario effect in one sentence
- `Where it matters`: which variable, payload, branch, or AI/request state it changes
- `Doc`: official Twin page or closest matching BPL reference

Do not write a vague placeholder like "some BPL helper". The goal is to explain the function's role in the pipeline, not to hide it under a generic label.

## Function and AI Hub

Twin24 docs describe the `Функция` block as a simplified way to send requests to ChatGPT or AI Hub assistants. In exports, AI behavior may appear either as:

- dedicated function-like blocks, depending on the export
- `RequestNode` calls to AI endpoints
- BPL expressions that create threads or call GPT helpers

Important distinction:

- NLU classifies or routes user answers inside scenario logic.
- `Функция`, AI Hub, or GPT requests generate or transform content via external AI models.

## Practical interpretation for audit

When the user asks "where is AI and where is business logic", split the answer into:

- NLU routing
  Question links with intents, entities, keywords, and fallbacks.
- Graph logic
  `Условие`, `Телепорт`, `Случайный выбор` or `Порядковый выбор`, and branch topology.
- Procedural logic
  Statement or BPL-like expressions and variable transformations.
  Do not merge this with `ConditionNode`; that node consumes results but is not itself BPL.
- External execution
  Request nodes and AI endpoints.

## Official references

- NLU quick start:
  https://wiki.twin24.ai/nlu/quick-start
- BPL quick start:
  https://wiki.twin24.ai/ru/bpl/quick-start
- Function block:
  https://wiki.twin24.ai/ru/scripts/blocks/function
- AI Hub overview:
  https://wiki.twin24.ai/ai-hub/ai-hab-obrabotka
