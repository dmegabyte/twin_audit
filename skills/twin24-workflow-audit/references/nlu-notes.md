# Twin24 NLU Notes

This file explains how to talk about NLU when auditing a Twin24 workflow JSON export.

## What NLU is

Twin24 NLU is the layer for understanding user utterances through agents, intents, phrases, and entities.

The official entry point is:

- [NLU](https://wiki.twin24.ai/ru/nlu)

The wiki highlights:

- `Начало работы с NLU`
- `Концепции`
- `Пошаговые инструкции`
- `Практические руководства`

## How NLU appears in workflows

In scenario exports, NLU usually shows up on `QuestionNode` outgoing edges:

- `TwinAIQuestionLink`
  Use this when routing is based on intents and sometimes entities.

- `KeywordsQuestionLink`
  Use this when routing is based on keyword or phrase matching.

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

## Practical interpretation for audit

When the user asks "where is NLU", split the answer into:

- NLU routing
  Question links with intents, entities, keywords, and fallbacks.
- Graph logic
  `Условие`, `Телепорт`, `Случайный выбор`, or `Порядковый выбор`, and branch topology.
- External execution
  Request nodes and AI endpoints.

