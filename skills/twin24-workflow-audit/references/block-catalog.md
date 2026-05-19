# Twin24 Block Catalog

This file is the human reference layer for the analyzer. It is workflow-agnostic and answers three questions for each block: what Twin calls it, what it is for, and where the official docs live.

## EntryNode / Настройки

- Twin name: `Настройки`.
- Purpose: scenario entry and global settings.
- Use it for: startup routing, default question block, timeout, cycle limits, and scenario-wide behavior.
- Do not confuse with: `QuestionNode` or `StatementNode`.
- Docs: [Starting block](https://wiki.twin24.ai/scripts/blocks/starting-block)

## QuestionNode / Вопрос

- Twin name: `Вопрос`.
- Purpose: wait for user input and route the answer.
- Use it for: NLU routing, keyword routing, button routing, and fallback handling.
- Do not confuse with: `ConditionNode`.
- Docs: [Question](https://wiki.twin24.ai/scripts/blocks/question)

## ConditionNode / Условие

- Twin name: `Условие`.
- Purpose: branch the scenario based on evaluated conditions.
- Use it for: if/else-style routing, default branches, AND/OR logic, and decision trees.
- Do not confuse with: `StatementNode`, which computes values.
- Docs: [Condition](https://wiki.twin24.ai/scripts/blocks/condition)

## StatementNode / Выражение

- Twin name: `Выражение`.
- Purpose: compute values with BPL expressions.
- Use it for: assignments, string manipulation, value transformation, and procedural scenario logic.
- Do not confuse with: `ConditionNode`, which only routes after values are computed.
- Docs: [Expression](https://wiki.twin24.ai/scripts/blocks/statement)

## RequestNode / Запрос к серверу

- Twin name: `Запрос к серверу`.
- Purpose: call external or internal systems through API.
- Use it for: CRM lookups, data fetches, updates, AI calls through HTTP endpoints, and other integrations.
- Do not confuse with: `StatementNode`, which does not make network requests.
- Docs: [Request to server](https://wiki.twin24.ai/scripts/blocks/request-to-server)

## InformationNode / Информация

- Twin name: `Информация`.
- Purpose: send user-facing text without waiting for an answer.
- Use it for: explanatory messages, prompts, answer texts, and informational replies.
- Do not confuse with: `QuestionNode`, which expects input.
- Docs: [Information](https://wiki.twin24.ai/scripts/blocks/information)

## PortalNode / Телепорт

- Twin name: `Телепорт`.
- Purpose: jump between distant parts of the graph.
- Use it for: scenario organization, reuse of shared branches, and cross-branch transitions.
- Do not confuse with: `ConditionNode`, which makes a decision instead of teleporting.
- Docs: [Teleport](https://wiki.twin24.ai/scripts/blocks/portal)

## CommitResultNode / Результат

- Twin name: `Результат`.
- Purpose: store outcome or scenario state.
- Use it for: marking step names, saving final results, setting a status, or recording answer-related state.
- Do not confuse with: `RequestNode` or `StatementNode`.
- Docs: [Result](https://wiki.twin24.ai/ru/scripts/blocks/result)

## CommitCustomResultNode / Кастомный результат

- Twin name: `Кастомный результат`.
- Purpose: store custom outcome data.
- Use it for: scenario-specific reporting or custom payloads.
- Do not confuse with: regular `CommitResultNode` when the payload is special.
- Docs: [Custom result](https://wiki.twin24.ai/ru/scripts/blocks/result)

## RandomNode / Случайный выбор

- Twin name: `Случайный выбор`.
- Purpose: pick one outgoing branch randomly.
- Use it for: randomized replies or probabilistic branching.
- Do not confuse with: `ConditionNode`, which is deterministic.
- Docs: [Random choice](https://wiki.twin24.ai/scripts/blocks/random)

## IterativeNode / Порядковый выбор

- Twin name: `Порядковый выбор`.
- Purpose: step through a sequence of branches.
- Use it for: ordered routing or repeated progression.
- Do not confuse with: `RandomNode`, which is not ordered.
- Docs: verify in wiki before relying on exact runtime semantics.

## BPL vs branching

- `StatementNode` is the BPL/computation layer.
- `ConditionNode` is the branching layer that consumes values.
- When explaining a block, always say which layer it belongs to.
- If a snippet looks like an assignment or transformation, treat it as computation.
- If a snippet chooses a path, treat it as branching.

## HelpResultNode / Помощь

- Twin name: `Помощь`.
- Purpose: provide help or guidance inside the scenario.
- Use it for: hints, user assistance, and help responses.
- Do not confuse with: `InformationNode`; help blocks are usually more scenario-control oriented.
- Docs: verify in the wiki before relying on a specific page.

## BotSwitchingResultNode / Переключение бота

- Twin name: `Переключение бота`.
- Purpose: switch or hand off the conversation to another bot or flow.
- Use it for: escalation, transfer, or bot-to-bot routing.
- Do not confuse with: `PortalNode`; a bot switch changes runtime ownership, not just graph position.
- Docs: verify in the wiki before relying on a specific page.


## Unknown / custom blocks

- Purpose: capture anything not covered by the standard catalog.
- Use it for: vendor-specific blocks, custom extensions, or nodes that appear in a new export.
- How to describe it: read the JSON `type`, `marker`, `label`, `description`, `links`, `assignments`, and neighboring nodes first, then infer the likely role from behavior.
- Docs: use the closest matching Twin24 wiki page, or mark as "needs docs verification" if no exact page exists.
- Do not guess: if the node type is not documented yet, describe observed behavior only.
