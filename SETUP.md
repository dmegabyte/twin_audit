# Установка на новую машину

## 1. Системные требования

- Python 3.10+
- Node.js 18+
- (Опционально) draw.io Desktop CLI — для экспорта PNG/SVG/PDF

## 2. Клонирование

```bash
git clone https://github.com/dmegabyte/twin_audit.git
cd twin_audit
export REPO_DIR="$PWD"
```

## 3. Виртуальное окружение

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Или одной командой:

```bash
python3 scripts/tw.py setup
```

## 4. Проверка

```bash
python3 scripts/preflight_check.py
```

Должны гореть зелёным:
- Python, Venv Python, openpyxl
- Node.js, npx
- `tw doctor`

Если `tw doctor` падает — убедись, что `.venv` активирован или запусти `tw setup`.

## 5. Регистрация MCP серверов (для работы в Codex/opencode)

Добавь в `~/.config/opencode/opencode.jsonc` (или аналог для твоего MCP-клиента):

```json
{
  "mcpServers": {
    "twin24-security-scan": {
      "command": "python3",
      "args": ["/path/to/twin_audit/scripts/mcp_security_proxy.py"]
    },
    "drawio-mcp": {
      "command": "npx",
      "args": ["@drawio/mcp"]
    }
  }
}
```

Подставь реальный путь вместо `/path/to/twin_audit/`.

## 6. Shell-интеграция (опционально)

Добавить `tw` в PATH и автодополнение:

```bash
# в ~/.bashrc или ~/.zshrc
export PATH="/path/to/twin_audit/bin:$PATH"
source /path/to/twin_audit/scripts/tw-completion.sh
```

Или через сам `tw`:

```bash
tw install-shell
```

## 7. Smoke-тест

```bash
tw smoke
```

Если есть файл `json/SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json`, проверить напрямую:

```bash
tw summary "json/SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json"
tw explain "json/SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json"
```

## 8. Первый запуск пайплайна

```bash
# извлечение → классификация → draw.io → открыть в браузере
python3 scripts/drawio_pipeline.py
```

Если draw.io MCP не зарегистрирован, используй `--no-open` и открой `scenario_flow.drawio` вручную.

## Структура репозитория

```
twin_audit/
├── bin/tw                     # Shell-лаунчер
├── scripts/
│   ├── tw.py                  # CLI-точка входа
│   ├── extract_candidates.py  # Шаг 1: извлечение сценариев
│   ├── classify_branches.py   # Шаг 2: классификация веток
│   ├── draw_scenario.py       # Шаг 3: генерация draw.io
│   ├── drawio_pipeline.py     # Пайплайн (шаги 1-3 + открытие)
│   ├── preflight_check.py     # Диагностика окружения
│   └── mcp_security_*.py      # MCP сервер безопасности
├── skills/
│   ├── twin24-workflow-audit/ # Скилл аудита (SKILL.md + references)
│   ├── twin24-bpl-builder/    # Скилл BPL-генерации
│   ├── google-sheets/         # Интеграция с Google Sheets
│   └── telegram/              # Интеграция с Telegram
├── json/                      # Workflow JSON экспорты
├── scenario_flow.drawio       # Сгенерированная диаграмма
├── requirements.txt
├── HANDOFF.md                 # Handoff-документация
└── SETUP.md                   # Этот файл
```

## Переменные окружения (опционально)

| Переменная | Назначение |
|------------|-----------|
| `TELEGRAM_TOKEN` | Токен Telegram бота |
| `GOOGLE_SHEETS_CREDENTIALS` | Credentials для Google Sheets API |

Без них проект работает локально, функции отправки/записи будут недоступны.
