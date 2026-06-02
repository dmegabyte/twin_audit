# Project Instructions

## Session start

Прочитай `.codex/mempalace.md` — там протокол сессии (запрос к NotebookLM для контекста предыдущих сессий).



Use this repository as a handoff workspace for Twin24 workflow auditing and the local integrations it depends on.

## First actions on open

1. **Run pre-flight check** — verify all systems are available:
   ```bash
   python3 scripts/preflight_check.py
   ```
   Если какие-то проверки упали (MCP, Python пакеты, Node.js) — установи недостающее перед началом работы.

2. Read `HANDOFF.md`.
3. Read `skills/twin24-workflow-audit/SKILL.md`.
4. If the task involves exporting a workflow, read `js.txt` and use it as the browser-console capture script.
5. Identify the active goal for this session.
6. Ask clarifying questions before making changes if any of these are unclear:
   - which workflow export is the target
   - whether the task is analysis, skill packaging, or runtime setup
   - whether changes should stay local to this repo or be prepared for transfer
7. Create or update any needed planning files before doing larger work.

## Startup checklist

- [ ] Run `python3 scripts/preflight_check.py` — проверка Python, Node.js, MCP, окружения
- [ ] Если preflight показал FAIL — установи недостающее (см. ниже).
- [ ] Read `AGENTS.md`
- [ ] Read `HANDOFF.md`
- [ ] Read the relevant skill file
- [ ] If exporting a workflow, load `js.txt` in the browser console and save the result as JSON
- [ ] Put workflow JSON exports in `json/`
- [ ] Confirm the target workflow or task
- [ ] Ask clarifying questions if the goal is ambiguous
- [ ] Decide whether the work is immediate or can be deferred
- [ ] Create or update planning files if the task is multi-step
- [ ] Run a smoke check before wider changes
- [ ] Keep secrets out of repo-tracked files
- [ ] Keep the repo self-contained for handoff

## System dependencies

Эти компоненты должны быть доступны для полноценной работы:

| Компонент | Проверка | Установка |
|-----------|----------|-----------|
| Python 3 | `python3 --version` | system package |
| Node.js | `node --version` | `nvm install 20` |
| npx / @drawio/mcp | `npx @drawio/mcp --help` | `npx` идёт с Node.js |
| openpyxl | `python3 -c "import openpyxl"` | `pip install openpyxl` |
| tw (launcher) | `python3 scripts/tw.py doctor` | входит в репозиторий |
| draw.io Desktop CLI | `which drawio` | опционально (для экспорта PNG/SVG/PDF) |

**MCP сервера** (зарегистрированы в `~/.config/opencode/opencode.jsonc`):
- `twin24-security-scan` — сканирование безопасности
- `drawio-mcp` — создание draw.io диаграмм (npx @drawio/mcp)
- `notebooklm-mcp` — заметки и источники

Если MCP сервер недоступен — проверь конфиг или установи пакет.

## Pipeline: экстракция сценария из воркфлоу

```
Шаг 1.  python3 scripts/extract_candidates.py
        → парсит json/SAVE-МАКЕТ..., обходит граф, 
          собирает QuestionNode→link→Answer
        → создаёт scenario_candidates.json

Шаг 2.  python3 scripts/classify_branches.py
        → проставляет type="scenario" / "technical" 
          на основе стоп-листа
        → обновляет scenario_candidates.json
        (LLM может доработать классификацию вручную)

Шаг 3.  python3 scripts/draw_scenario.py
        → из scenario_candidates.json (только scenario)
        → создаёт scenario_flow.drawio
```

**Быстрый запуск (всё сразу + загрузка в drawio):**
```bash
python3 scripts/drawio_pipeline.py
# без открытия браузера:
python3 scripts/drawio_pipeline.py --no-open
```

**Формат scenario_candidates.json:**
```json
{
  "question_id": "7a70691c...",
  "question": "Уточните категорию:",
  "branches": [
    {"condition": "Не тот товар",       "answer": "При предоплате...", "type": "scenario"},
    {"condition": "Нет подарка",        "answer": "Нам очень жаль...",  "type": "scenario"},
    {"condition": "Главное меню",       "answer": "Выберите...",       "type": "technical"},
    {"condition": "Назад",              "answer": "...",               "type": "technical"}
  ]
}
```

**Технические ветки** (не попадают в блок-схему):
`***`, `Главное меню`, `Меню`, `Назад`, `По умолчанию`, `Продолжить`,
`Пропуск`, `Отправить`, `Отмена`, `Отменить`, `Нет/Отказ`, `Нет/отказ`,
`Нет (***)`, `Добавить изображение`, `Изображение ***`, `Изображение (***)`,
`Дополнить информацию`, `Передать заявку`, `Передать обращение`,
`Любое намерение/Не распознано`, `(пусто)`

## Working checklist

- Keep local skills inside `skills/`.
- Keep workflow JSON exports inside `json/`.
- Do not place workflow JSON exports in the repository root.
- Keep this repository self-contained for handoff.
- Prefer short setup steps and smoke checks over long setup guides.
- Use `requirements.txt` for the Python dependency baseline.
- Keep secrets out of the repository.

## What can be deferred

- Full documentation polish can wait if the handoff path is already clear.
- Extra examples for skills can wait if the core workflow and request handling are covered.
- Excel export support can wait unless the current task explicitly needs `.xlsx` output.
- Broader refactors of the analyzer can wait if the smoke check already passes.

## Current priority

1. Make sure the local skills are available in this repository.
2. Make sure the audit tool runs for the workflow JSON export.
3. Keep onboarding short and explicit.
