# Twin24 Block Examples

This file shows short, practical examples for the block catalog. It is intentionally compact, workflow-agnostic, and safe to reuse across any Twin24 export.

## EntryNode / Настройки

Example:

```text
Scenario starts here
- default question: "main question"
- timeout: 30s
- cycle limit: 3
```

What it means:
- the workflow begins here
- global settings are loaded first
- the next step is usually a question or a portal jump

## QuestionNode / Вопрос

Example:

```text
User: "where is my order"
Bot: routes by intent or keyword
```

What it means:
- the block waits for user input
- NLU or keyword matching selects the branch
- if nothing matches, the default route is used

## ConditionNode / Условие

Example:

```text
if order_status != "" -> go to status branch
else -> ask for order number
```

What it means:
- the block evaluates a condition
- it chooses the next branch
- it does not itself compute values

## StatementNode / Выражение

Example:

```text
$order_number = str.sub($order_number, 2)
$has_phone = $client_phone != ""
```

What it means:
- the block computes or transforms data
- it prepares values for later routing
- this is the BPL/computation layer

## RequestNode / Запрос к серверу

Example:

```text
GET /get_data?filter_values={order_number}
```

What it means:
- the block asks an external system for data
- response values are assigned to variables
- the scenario continues based on the reply

## InformationNode / Информация

Example:

```text
"Your order status is: shipped"
```

What it means:
- the block sends text to the user
- it does not wait for an answer
- it is used for explanations and replies

## PortalNode / Телепорт

Example:

```text
jump to: status check block
```

What it means:
- the block connects distant branches
- it helps reuse shared parts of the graph
- it is structural, not conversational

## CommitResultNode / Результат

Example:

```text
step = "status order"
result = "ok"
```

What it means:
- the block stores a result or state
- it marks progress in the flow
- it is often used for reporting and routing memory

## CommitCustomResultNode / Кастомный результат

Example:

```text
custom_result = {"source": "manual", "reason": "refund"}
```

What it means:
- the block stores a custom payload
- it is used when the standard result fields are not enough
- keep an eye on shape and downstream consumers

## RandomNode / Случайный выбор

Example:

```text
choose one of 3 replies at random
```

What it means:
- the block picks one outgoing branch randomly
- it is useful for variation
- it is not a rule-based decision

## IterativeNode / Порядковый выбор

Example:

```text
check branch 1, then branch 2, then branch 3
```

What it means:
- the block walks through branches in order
- it is useful for ordered fallback or repeated checks
- verify exact semantics in the docs when needed

## HelpResultNode / Помощь

Example:

```text
show helper message and guidance
```

What it means:
- the block gives assistance or guidance
- it is not a generic reply block
- usually supports the user or operator with next-step hints

## BotSwitchingResultNode / Переключение бота

Example:

```text
handoff to another bot or scenario
```

What it means:
- the block transfers control to another bot or flow
- it is used for escalation or ownership change
- it is not just a graph teleport

## BPL vs branching

Mini rule:

- if it changes values, it is computation
- if it chooses a path, it is branching
- if it asks the user, it is NLU/question routing
- if it talks to another service, it is a request

## Unknown / custom blocks

Example:

```text
inspect node type + marker + neighbors
```

What it means:
- the node is not documented in the current catalog
- explain only what is visible in JSON
- use neighboring links and assignments to infer the role
