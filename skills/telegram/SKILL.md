---
name: telegram
description: Use when tasks in this project involve Telegram bot notifications, chat IDs, message formatting, or validating bot request payloads used by Twin24 workflow exports.
---

# Telegram

## Overview

This local skill covers Telegram bot usage in this project, especially the request nodes that send notifications from the workflow.

Use it for:

- `bot token` handling
- `chat_id` routing
- message text and Markdown formatting
- send-message request validation
- safe test-message preparation

## When To Use

Use this skill when the user asks to:

- explain how a Telegram notification is sent from the workflow
- validate the bot token or `chat_id` inputs at a high level
- prepare a safe test message payload
- check whether message formatting uses Markdown or plain text
- map workflow variables into a Telegram send request

## Project Conventions

- Prefer describing Telegram requests by intent: alert, notification, or status update.
- Treat the bot token as secret material; never print it in full.
- Treat `chat_id` as a routing parameter that determines the recipient.
- Preserve Markdown behavior if the workflow explicitly requests `parse_mode=Markdown`.

## Quick Checks

1. Confirm which workflow event triggers the Telegram message.
2. Confirm the recipient `chat_id`.
3. Confirm the bot token source is injected externally.
4. Confirm whether the message is raw text or Markdown.
5. Confirm the request is an outbound notification, not a conversational bot handler.

## Typical Questions

- "What does this Telegram request send?"
- "Which variable is used as the recipient?"
- "How do I test the notification without leaking secrets?"
- "Does the flow require Markdown formatting?"

## Guardrails

- Never echo a full bot token in outputs.
- Be careful with Markdown special characters in generated message text.
- Do not assume a request is safe to execute in production.
- Keep this skill focused on the project's notification patterns rather than generic Telegram bot development.

