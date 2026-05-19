# Twin24 Workflow Audit

Инструменты для аудита, анализа и визуализации Twin24 workflow JSON-экспортов:
извлечение сценариев, BPL-генерация, построение draw.io диаграмм, интеграция с Google Sheets и Telegram.

## Быстрый старт

```bash
git clone https://github.com/dmegabyte/twin_audit.git
cd twin_audit

# зависимости
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# проверка
python3 scripts/preflight_check.py
python3 scripts/tw.py doctor
python3 scripts/tw.py smoke
```

## Основные возможности

| Команда | Описание |
|---------|----------|
| `tw summary <file.json>` | Структура workflow, корни, счётчики |
| `tw explain <file.json>` | Человеческий отчёт со схемой и таблицей веток |
| `tw audit <file.json>` | Полный аудит графа и логики |
| `tw diff <old.json> <new.json>` | Сравнение двух экспортов |
| `tw batch <folder>` | Пакетный анализ папки |
| `tw excel <file.json>` | Экспорт в Excel |
| `tw mermaid <file.json>` | Mermaid-схема потока |
| `tw trace <file.json> --query "..."` | Трассировка диалога по запросу |

Полный список команд: `tw help`

## Пайплайн сценариев

```bash
# Всё сразу: извлечение → классификация → генерация draw.io → открыть в браузере
python3 scripts/drawio_pipeline.py

# Без открытия браузера
python3 scripts/drawio_pipeline.py --no-open
```

Подробнее: `SETUP.md`, `HANDOFF.md`, `skills/twin24-workflow-audit/SKILL.md`
