# Audit Rules

These are the default read-only checks for Twin24 workflow JSON exports.

## Graph integrity

- Dangling link
  An edge points to a node id that does not exist.

- Unreachable node
  A node cannot be reached from the main start roots.

- Dead end
  A node has no outgoing edges even though its role usually expects continuation.

- Dangerous cycle
  A cycle appears without a clear limiter, exit, or default escape.

## Question quality

- Missing default route
  A `Question block` has intent or keyword routes but no default fallback.

- Duplicate intent routing
  The same intent appears on multiple outgoing routes from the same question.

- Overgrown question hub
  A single question routes to too many branches, making maintenance and explainability poor.

## Condition quality

- Missing default condition path
  A `Condition block` has explicit conditions but no default branch.

- Overlapping or ambiguous ranges
  Different condition branches can be true for the same input.

- Hidden condition complexity
  Too many outgoing condition branches or too many nested conditions make the scenario hard to reason about.

## Variable hygiene

- Defined but unused variable
  A variable is assigned but never referenced later.

- Referenced before definition
  A simple `{var}` template appears in messages, URLs, or assignments without a visible prior assignment in reachable logic.

- Complex template expression
  A placeholder contains logic or path syntax, so the analyzer reports it separately instead of treating it as a definite missing variable.

- Sensitive variable
  Variable names or values suggest credentials, tokens, or secrets.

## Request safety

- Request without fallback
  A `Request to server` block lacks a non-success handling path.

- Request as terminal node
  A request finishes without obvious success or failure continuation.

- Hardcoded internal endpoint
  The workflow points at internal URLs, tokens, or infrastructure-specific paths that should be handled carefully.

## Interpretation notes

- Treat findings as static analysis, not proof of runtime failure.
- Prefer risk language for uncertain cases.
- When a finding depends on documentation gaps or export ambiguity, say so explicitly.
- Explain nodes with the Twin editor term first, then the JSON type if needed.

## Canonical audit template

Use this format for one problematic node:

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

- Do not use `может быть`, `возможно`, or `нужно проверить` as the final conclusion.
- If the issue is upstream routing, say that explicitly instead of blaming the block.
- If `default` leads to `Главное меню`, state that as a fact and explain the effect on the user.
