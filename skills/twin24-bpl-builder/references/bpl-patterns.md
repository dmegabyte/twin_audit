# Twin24 BPL Patterns

Use these as pattern families, not as a substitute for the official docs.

## Common Requests

- Format or normalize a string
- Build a response text from variables
- Convert or compare dates
- Prepare a request payload
- Parse response fields into scenario variables
- Build AI prompt text
- Normalize values before `Условие`
- Generate IDs or technical keys

## Pattern Mapping

- User asks to clean or combine text -> string functions and assignments
- User asks to compare or transform numbers -> math functions
- User asks to work with time or timestamps -> date and time functions
- User asks to build or read request data -> HTTP or Request / Response helpers
- User asks to query or update facts -> facts family
- User asks to prepare a GPT or AI input -> `Функция` or AI-related helpers
- User asks to make values safe for branching -> `Выражение` first, then `Условие`

## Good Answer Characteristics

- Final code is ready to paste into Twin
- Variable names are explicit
- Temporary values are introduced only when needed
- The explanation mentions what the expression reads and writes
- The explanation names the documented family when a function is used

## Bad Answer Characteristics

- Pseudocode instead of BPL
- Unnamed helper functions
- No output variable
- Branching logic disguised as `Выражение`
- Blind guessing about syntax that should have been checked against docs
