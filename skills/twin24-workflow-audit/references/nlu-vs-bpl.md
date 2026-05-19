# Twin24 NLU vs BPL

Use this as a short boundary note.

## NLU

NLU is the layer for understanding user utterances:

- intents
- phrases
- entities
- agent setup
- testing
- bot integration

Official reference:

- [NLU](https://wiki.twin24.ai/ru/nlu)

## BPL

BPL is the layer for computation and transformation:

- variable assignments
- string and date processing
- function calls
- HTTP-related payload shaping
- fact and queue operations
- NLU-related data processing

Official references:

- [BPL](https://wiki.twin24.ai/ru/bpl)
- [Функции BPL](https://wiki.twin24.ai/bpl/functions)

## Short distinction

- NLU decides how the bot understands a message.
- BPL decides how the scenario computes and transforms data.
- `Условие` branches.
- `Выражение` computes.

