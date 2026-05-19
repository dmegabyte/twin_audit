# Twin24 BPL Function Families

Use syntax and intent to route to the right Twin docs section.

## Core Families

- Strings
  - text building, splitting, trimming, replacing, normalization
- Math
  - arithmetic, rounding, numeric comparison, counters
- Date and time
  - parsing, formatting, offsets, timestamps
- HTTP / Request / Response
  - payload shaping, headers, response extraction, status handling
- Facts
  - fact lookup, filtering, persistence helpers
- NLP / NLU helpers
  - entity or sentence-derived processing inside expressions
- GPT / AI helpers
  - prompt shaping, assistant calls, AI-related helper logic
- UUID / system
  - generated identifiers, technical helpers

## Syntax Navigator

If you see:

- text concatenation or replacements -> strings
- arithmetic or numeric thresholds -> math
- timestamps or human-readable dates -> date and time
- payload objects, headers, or response fields -> HTTP / Request / Response
- fact queries or filters -> facts
- sentence, intent, or entity-shaped data inside computation -> NLP / NLU helpers
- prompt assembly or assistant interaction -> GPT / AI helpers
- generated keys or IDs -> UUID / system

## Docs Anchors

Use the official Twin docs as the source of truth:

- BPL overview:
  https://wiki.twin24.ai/ru/bpl
- BPL quick start:
  https://wiki.twin24.ai/ru/bpl/quick-start
- BPL functions:
  https://wiki.twin24.ai/bpl/functions
- BPL data types:
  https://wiki.twin24.ai/bpl/main-concepts/data-types
- `Функция` block:
  https://wiki.twin24.ai/ru/scripts/blocks/function

Do not restate those pages in full.
Use them to name the family correctly and explain only the local role in the snippet.
