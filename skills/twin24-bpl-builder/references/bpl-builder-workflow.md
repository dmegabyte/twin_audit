# Twin24 BPL Builder Workflow

## Goal

Turn a user request into valid, practical Twin24 BPL without overexplaining or inventing undocumented syntax.

## Generation Steps

1. Identify the target role:
   - `Выражение`
   - `Функция`
   - payload shaping
   - response parsing
   - data preparation before `Условие`
2. Identify the required inputs:
   - source variables
   - required output
   - formatting rules
   - target block context
3. If any of these are missing and they materially affect the code, ask first.
4. Route the request to the right BPL family.
5. Write final code, not pseudocode.
6. Explain the effect briefly and cite the docs family or page.

## Ask First When

Ask a follow-up if the user did not specify:

- which variables already exist
- which variable should receive the result
- whether the code belongs in `Выражение` or `Функция`
- the expected format of the output string, date, payload, or object

Do not ask if the missing context can be safely filled with an obvious local convention.

## Standard Answer Shape

Use this structure:

```text
<BPL code block>

Что делает:
<2-4 short lines>

Опора на документацию:
<official Twin docs page or section>
```

If documented functions are used, name them explicitly.

## Escalation Rules

- If the request is really about branch routing, direct the user to `Условие` logic or the workflow audit skill.
- If the request is really about intent recognition or entities, direct the user to NLU docs or the audit skill.
- If the syntax looks undocumented, say which documented family it most closely resembles and avoid pretending certainty.
