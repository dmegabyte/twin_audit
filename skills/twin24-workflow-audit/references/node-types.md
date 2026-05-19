# Twin24 Node Types

This file maps the JSON types seen in Twin24 workflow exports to Twin24 editor concepts and the way the local analyzer interprets them. It is designed to stay generic across any Twin24 workflow export, including unfamiliar or custom nodes.

## Core mapping

- `Graph\\v1\\Node\\EntryNode`
  Interpreted as `Настройки`. In the Twin24 docs this corresponds to the initial block with scenario-wide settings such as default question block, timeouts, and cycle limits.

- `Graph\\v1\\Node\\QuestionNode`
  Interpreted as `Вопрос`. This is where the workflow waits for user input and routes by NLU, keywords, buttons, or default fallback.

- `Graph\\v1\\Node\\InformationNode`
  Interpreted as `Информация`. It sends information to the user without expecting an answer.

- `Graph\\v1\\Node\\ConditionNode`
  Interpreted as `Условие`. It routes by explicit conditions or by default.

- `Graph\\v1\\Node\\RequestNode`
  Interpreted as `Запрос к серверу`. It performs an external HTTP request and usually assigns fields from the response into variables.

- `Graph\\v1\\Node\\StatementNode`
  Interpreted as `Выражение` when the node contains BPL-like logic or scripted assignments. In real exports this is often where BPL expressions or lightweight procedural logic live.

- `Graph\\v1\\Node\\PortalNode`
  Interpreted as `Телепорт`. It is usually used for graph organization and jumping between distant parts of the scenario.

- `Graph\\v1\\Node\\EmptyNode`
  Interpreted as the `Пустой` block. It is usually structural and does not itself produce user-facing behavior.

- `Graph\\v1\\Node\\CommitResultNode`
  Interpreted as `Результат`. It fixes outcome, state, step markers, or other scenario data.

- `Graph\\v1\\Node\\CommitCustomResultNode`
  Interpreted as `Кастомный результат`. Treat it similarly to `CommitResultNode`, but keep an eye on custom payload.

- `Graph\\v1\\Node\\RandomNode`
  Interpreted as `Случайный выбор`. Twin24 docs describe it as randomly selecting one outgoing branch.

- `Graph\\v1\\Node\\IterativeNode`
  Interpreted as `Порядковый выбор`. This is the sequential routing block in the editor docs, but verify exact runtime semantics when behavior matters.

## Link types

- `Graph\\v1\\Link\\TwinAIQuestionLink`
  NLU-driven transition from a `Вопрос` block. It usually contains `expectedIntents`, optional entity assignments, and route metadata.

- `Graph\\v1\\Link\\KeywordsQuestionLink`
  Keyword-based routing from a `Вопрос` block. It usually contains phrases, keywords, and optional answer button metadata.

- `Graph\\v1\\Link\\DefaultQuestionLink`
  Fallback route from a `Вопрос` block.

- `Graph\\v1\\Link\\SimpleLink`
  Plain edge without extra routing logic.

- `Graph\\v1\\Link\\SuccessRequestLink`
  Request success path. Often carries response-to-variable assignments.

- `Graph\\v1\\Link\\DefaultRequestLink`
  Fallback request path when success conditions do not match.

## How to explain blocks

When the user asks "what does this block do", answer in three layers:

1. JSON role
   Example: `QuestionNode` with `TwinAIQuestionLink` edges.
2. Twin24 editor meaning
   Example: this is a `Question` block with NLU routing.
3. Local effect in the scenario
   Example: it asks a question, waits for the user's answer, and then routes to one of several branches.

## Known uncertainty

The analyzer can confidently identify structure from JSON, but a few semantics may still need documentation or more sample exports. For unknown types, prefer "observed role" language over guesswork:

- exact runtime behavior of `PortalNode` return flags
- exact semantics of `IterativeNode`
- exact differences between `CommitResultNode` and `CommitCustomResultNode`
- specialized nodes such as `HelpResultNode` and `BotSwitchingResultNode`
- any custom or vendor-specific node types that do not appear in the standard catalog
