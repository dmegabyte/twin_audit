# Twin24 Explainer Style

This note describes the human-first explanation style used by the `explain` helper.

## Goals

- Help a newcomer understand what is in the repo.
- Show where the launcher, analyzer, skill, and references live.
- Explain a workflow export as a readable report, not a raw graph dump.
- Put the main route and branch decisions in plain language first.
- Keep Twin editor names precise and distinct from JSON node types.

## Output Order

Prefer this order:

1. Workflow summary
2. Scenario overview
3. Scenario map
4. Focus path
5. Branch table
6. Query path, when a query or intent is provided
7. Workspace map and next commands

For `brief` mode, skip the workspace map and next commands, but keep the scenario map and route section compact.

## Modes

- `report` is the default fuller view.
- `brief` is the shorter presenter-friendly view.
- `cards` keeps the report structure but renders branch outcomes as cards.
- All modes include the scenario map so the reader always sees the branch shape first.
- `--map-depth` controls how many nested levels the scenario map shows.

## Presentation Rules

- Use short section headings.
- Put the scenario map before the numbered route so newcomers can orient themselves fast.
- Render the scenario map with clear branch connectors and short node summaries.
- Keep the scenario map shallow by default and let `--map-depth` expand it when the user needs more context.
- Use one numbered step per line for route steps.
- Use a markdown table for branch outcomes when there are several options.
- Keep branch labels on the same line as the branch.
- Use human-readable Russian node names such as `Вопрос`, `Условие`, `Запрос к серверу`, `Информация`, `Телепорт`, `Результат`, `Порядковый выбор`, `Случайный выбор`, `Функция`, and `Пауза`.
- Avoid technical abbreviations in the main text unless the user asks for them explicitly.
- Truncate long titles and URLs so the report stays readable.

## Explanation Rules

- Start with the workflow summary before the branch details.
- Always show the scenario map, even in `brief` mode.
- Explain the role of the node, not just the JSON type.
- Prefer "observed role" language when the exact semantics are not documented.
- Redact secret-like values and sensitive URL fragments unless the user explicitly asks for exact values.
- End with a short list of next commands the user can run.

## Audit Template

When explaining a risky node, use this structure:

```text
Блок: <название узла>

Пример вопроса пользователя:
"<реальный вопрос>"

Схема:
<мини-схема ветки>

Что делает:
<краткое описание поведения блока>

Где рвётся:
<конкретная точка отказа или потеря точности>

Что происходит на деле:
<пользовательский эффект>

Вывод:
<короткий итог: нормальный fallback, потеря точности или реальный баг>
```

- Do not end with vague recommendations like "check it" or "maybe".
- If the problem is upstream routing, say that explicitly.
- If `default` goes to `Главное меню`, state it as a fact and explain the user impact.

## Beginner Framing

Use plain language:

- "where the flow starts"
- "which branch is chosen"
- "where the request goes"
- "where values are computed"
- "where the user sees text"
