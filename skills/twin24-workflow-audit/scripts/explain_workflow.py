#!/usr/bin/env python3
"""Human-first workflow explainer for Twin24 workflow JSON exports."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from analyze_workflow import WorkflowAnalyzer, sanitize_payload, sanitize_string


ROLE_HINTS = {
    "EntryNode": "вход в сценарий и глобальные настройки",
    "QuestionNode": "ждёт ответ пользователя и маршрутизирует по intent, ключевым словам, кнопке или default",
    "ConditionNode": "проверяет значения и выбирает ветку",
    "RequestNode": "ходит во внешний сервис и переносит ответ в переменные",
    "InformationNode": "показывает текст пользователю",
    "StatementNode": "вычисляет или присваивает значения для следующих шагов",
    "PortalNode": "телепортирует в другую часть графа",
    "EmptyNode": "структурная заглушка",
    "CommitResultNode": "сохраняет результат или состояние",
    "CommitCustomResultNode": "сохраняет кастомный payload результата",
    "RandomNode": "выбирает одну ветку случайно",
    "IterativeNode": "проверяет ветки последовательно",
}

ROLE_NAMES = {
    "EntryNode": "Настройки",
    "QuestionNode": "Вопрос",
    "ConditionNode": "Условие",
    "RequestNode": "Запрос к серверу",
    "InformationNode": "Информация",
    "StatementNode": "Выражение",
    "PortalNode": "Телепорт",
    "EmptyNode": "Пустой",
    "CommitResultNode": "Результат",
    "CommitCustomResultNode": "Результат",
    "RandomNode": "Случайный выбор",
    "IterativeNode": "Порядковый выбор",
    "HelpResultNode": "Помощь",
    "BotSwitchingResultNode": "Переключение бота",
}

REPO_MAP = [
    ("HANDOFF.md", "инструкции по передаче и запуску"),
    ("README.md", "краткий обзор проекта"),
    ("scripts/tw.py", "лаунчер `tw`"),
    ("scripts/tw-path.sh", "добавляет `bin/` проекта в PATH"),
    ("scripts/tw-completion.sh", "автодополнение для `tw`"),
    ("skills/twin24-workflow-audit/SKILL.md", "инструкция навыка"),
    ("skills/twin24-workflow-audit/scripts/analyze_workflow.py", "структурный анализатор и аудит"),
    ("skills/twin24-workflow-audit/scripts/explain_workflow.py", "человекочитаемый разборщик сценария"),
    ("skills/twin24-workflow-audit/references/explain-style.md", "правила оформления вывода"),
    ("json/", "здесь лежат экспорты сценариев"),
]

NEXT_STEPS = [
    "tw summary <workflow.json> чтобы увидеть основные узлы и счётчики",
    "tw branches <workflow.json> чтобы посмотреть верхний уровень веток",
    "tw trace <workflow.json> --query \"...\" чтобы пройти запрос пользователя",
    "tw requests <workflow.json> чтобы посмотреть внешние интеграции",
    "tw vars <workflow.json> чтобы посмотреть поток переменных",
]

LEGEND = [
    "[ENTRY] Настройки",
    "[Q] Вопрос / маршрутизация ответа",
    "[COND] Условие",
    "[REQ] Запрос к серверу",
    "[INFO] Информация",
    "[BPL] Выражение / логика присваиваний",
    "[JUMP] Телепорт",
    "[EMPTY] Пустой",
    "[RESULT] Результат",
    "[CUSTOM] Результат (кастомный payload)",
    "[RAND] Случайный выбор",
    "[ITER] Порядковый выбор",
]

UNSAFE_OUTPUT = False


def clean(value: Any, limit: int = 88) -> str:
    text = " ".join(str(value or "").split())
    if not UNSAFE_OUTPUT:
        text = " ".join(sanitize_string(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def role_name_for(node_type: str) -> str:
    return ROLE_NAMES.get(node_type, "Блок сценария")


def hint_for(node_type: str) -> str:
    return ROLE_HINTS.get(node_type, "workflow node")


def node_note(node: dict[str, Any]) -> str:
    node_type = node["type_name"]
    if node_type == "RequestNode" and node.get("request"):
        request = node["request"]
        method = clean(request.get("method") or "REQUEST", limit=16).upper()
        url = clean(request.get("url") or "")
        if url:
            return f"request: {method} {url}"
        return f"request: {method}"
    if node_type in {"InformationNode", "QuestionNode"} and node.get("messages"):
        snippet = clean(node["messages"][0])
        if len(snippet) <= 2 or all(ch in ".!?-" for ch in snippet):
            return hint_for(node_type)
        verb = "asks" if node_type == "QuestionNode" else "says"
        return f"{verb}: {snippet}"
    if node_type == "StatementNode":
        count = len(node.get("assignments") or [])
        if count:
            return f"assignments: {count}"
        return hint_for(node_type)
    if node_type == "ConditionNode":
        return hint_for(node_type)
    if node_type in {"PortalNode", "EmptyNode", "CommitResultNode", "CommitCustomResultNode", "RandomNode", "IterativeNode", "EntryNode"}:
        return hint_for(node_type)
    if node.get("messages"):
        return f"text: {clean(node['messages'][0])}"
    return hint_for(node_type)


def display_title(analyzer: WorkflowAnalyzer, node_id: str) -> str:
    title = clean(analyzer.node_title(node_id))
    node_type = analyzer.nodes[node_id]["type_name"]
    if title == node_type:
        return role_name_for(node_type)
    return title


def branch_sort_key(analyzer: WorkflowAnalyzer, link: Any) -> tuple[int, int, str, str]:
    label = clean(analyzer.best_link_label(link), limit=64).casefold()
    is_default = 1 if "default" in link.link_type.casefold() or label == "default" else 0
    sort_value = link.sort if isinstance(link.sort, int) else 10_000
    target_title = clean(analyzer.node_title(link.target_id), limit=64).casefold() if link.target_id in analyzer.nodes else ""
    return (is_default, sort_value, label, target_title)


def format_node_ref(analyzer: WorkflowAnalyzer, node_id: str | None) -> str:
    if not node_id or node_id not in analyzer.nodes:
        return "-"
    node_type = analyzer.nodes[node_id]["type_name"]
    return f"{role_name_for(node_type)}: {display_title(analyzer, node_id)}"


def render_workspace_map() -> list[str]:
    return [
        "Карта рабочего пространства:",
        "- `scripts/tw.py` - лаунчер, который запускается как `tw`",
        "- `skills/twin24-workflow-audit/scripts/analyze_workflow.py` - анализатор и аудит логики",
        "- `skills/twin24-workflow-audit/scripts/explain_workflow.py` - человекочитаемый разборщик сценария",
        "- `skills/twin24-workflow-audit/references/` - заметки по блокам и маршрутам",
        "- `json/` - экспорты сценариев",
    ]


def render_notation() -> list[str]:
    return [
        "Обозначения:",
        "- `Вопрос` - вопрос и маршрутизация NLU",
        "- `Условие` - явная логика ветвления",
        "- `Запрос к серверу` - внешний запрос",
        "- `Информация` - текст для пользователя",
        "- `Выражение` - вычисления и присваивания",
        "- `Телепорт` - переход в другую часть графа",
        "- `Результат` - запись результата или состояния",
        "- `Порядковый выбор` - последовательное прохождение веток",
        "- `Случайный выбор` - выбор одной ветки случайно",
        "- `Функция` - отправка запроса в ChatGPT",
        "- `Пауза` - ожидание перебивающих слов",
    ]


def render_next_steps() -> list[str]:
    return [
        "Следующие команды:",
        "- `tw summary <workflow.json>`",
        "- `tw branches <workflow.json>`",
        "- `tw trace <workflow.json> --query \"...\"`",
        "- `tw requests <workflow.json>`",
        "- `tw vars <workflow.json>`",
    ]


def render_markdown_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return []
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = [
        "| " + " | ".join(headers[index].ljust(widths[index]) for index in range(len(headers))) + " |",
        "| " + " | ".join("-" * widths[index] for index in range(len(headers))) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row[index].ljust(widths[index]) for index in range(len(headers))) + " |")
    return lines


def node_line(analyzer: WorkflowAnalyzer, node_id: str, *, note_limit: int = 88) -> str:
    node = analyzer.nodes[node_id]
    line = f"{role_name_for(node['type_name'])}: {display_title(analyzer, node_id)}"
    note = clean(node_note(node), limit=note_limit)
    if note:
        line += f" — {note}"
    return line


def render_scenario_map(
    analyzer: WorkflowAnalyzer,
    node_id: str,
    *,
    depth: int = 2,
    max_rows: int | None = None,
) -> list[str]:
    lines = ["Схема сценария:"]
    rendered = 0

    def walk(current_id: str, prefix: str, edge_label: str | None, is_last: bool, level: int, stack: set[str]) -> None:
        nonlocal rendered
        if current_id not in analyzer.nodes:
            return
        if max_rows is not None and rendered >= max_rows:
            return

        node_text = node_line(analyzer, current_id, note_limit=64)
        if edge_label is None:
            lines.append(f"┌─ {node_text}")
        else:
            connector = "└─" if is_last else "├─"
            lines.append(f"{prefix}{connector} {clean(edge_label, limit=64)} -> {node_text}")
        rendered += 1

        if level >= depth:
            return
        if current_id in stack:
            lines.append(f"{prefix}   [обнаружен цикл]")
            return

        children = [link for link in analyzer.nodes[current_id]["outgoing"] if link.target_id and link.target_id in analyzer.nodes]
        children.sort(key=lambda link: branch_sort_key(analyzer, link))
        if not children:
            return

        next_prefix = prefix + ("   " if is_last else "│  ")
        next_stack = set(stack)
        next_stack.add(current_id)
        for index, link in enumerate(children):
            if max_rows is not None and rendered >= max_rows:
                lines.append(f"{next_prefix}... обрезано после {max_rows} узлов")
                return
            target_id = analyzer.branch_target(link.target_id)
            if target_id not in analyzer.nodes:
                continue
            child_last = index == len(children) - 1
            walk(target_id, next_prefix, clean(analyzer.best_link_label(link), limit=56), child_last, level + 1, next_stack)

    walk(node_id, "", None, True, 0, set())
    return lines


def scenario_summary(analyzer: WorkflowAnalyzer, focus_root: str, summary: dict[str, Any]) -> list[str]:
    node = analyzer.nodes[focus_root]
    root_type = node["type_name"]
    focus_title = clean(analyzer.node_title(focus_root))
    path = analyzer.linear_path(focus_root, max_steps=6)
    path_titles = [clean(analyzer.node_title(node_id)) for node_id in path]

    lines = ["Обзор сценария:"]
    if root_type == "QuestionNode":
        if len(node["outgoing"]) >= 5:
            lines.append("Это главный роутер: один вопрос разводит пользователя по тематическим веткам.")
        else:
            lines.append("Это вопрос, который ведёт пользователя к следующему шагу.")
    elif root_type == "PortalNode":
        lines.append(f'Это вход в ветку для "{focus_title}".')
    elif root_type == "ConditionNode":
        lines.append(f'Этот блок решает, что делать дальше, исходя из значений в "{focus_title}".')
    else:
        lines.append(f'Этот участок сценария сосредоточен вокруг "{focus_title}".')

    if root_type == "PortalNode" and len(path_titles) >= 3:
        lines.append(
            f"Сразу фиксирует тему и затем доходит до {path_titles[-1]!r} как до первой реальной точки решения."
        )
    elif root_type == "QuestionNode" and len(node["outgoing"]) >= 5:
        lines.append(f"Верхнеуровневые ветки покрывают {len(node['outgoing'])} тем поддержки.")
    elif len(path_titles) > 1:
        lines.append(f"Короткий путь здесь такой: {' -> '.join(path_titles)}.")

    lines.append(f"Сразу видно: {summary.get('nodeCount')} узлов, {summary.get('edgeCount')} связей, {len(summary.get('roots') or [])} корень(я).")
    return lines


def render_route(analyzer: WorkflowAnalyzer, root_id: str, *, max_steps: int = 8) -> list[str]:
    path = analyzer.linear_path(root_id, max_steps=max_steps)
    if not path:
        return []
    lines = ["Как разворачивается эта ветка:"]
    for index, node_id in enumerate(path, 1):
        lines.append(f"{index}. {node_line(analyzer, node_id)}")
    return lines


def render_branch_table(analyzer: WorkflowAnalyzer, node_id: str, *, title: str, max_rows: int | None = None) -> list[str]:
    node = analyzer.nodes[node_id]
    rows: list[list[str]] = []
    for link in sorted(node["outgoing"], key=lambda link: branch_sort_key(analyzer, link)):
        if not link.target_id:
            continue
        effective = analyzer.branch_target(link.target_id)
        if effective not in analyzer.nodes:
            continue
        label = clean(analyzer.best_link_label(link), limit=48)
        next_node = format_node_ref(analyzer, effective)
        if effective != link.target_id:
            next_node += f" (via {clean(analyzer.node_title(link.target_id), limit=48)})"
        rows.append([label, next_node, clean(node_note(analyzer.nodes[effective]), limit=72)])
    truncated = False
    if max_rows is not None and len(rows) > max_rows:
        rows = rows[:max_rows]
        truncated = True
    if not rows:
        return []
    lines = [title]
    lines.extend(render_markdown_table(["Ветка", "Следующий узел", "Смысл"], rows))
    if truncated:
        lines.append(f"... ещё {len(node['outgoing']) - len(rows)} веток скрыто в компактном режиме.")
    return lines


def render_branch_cards(analyzer: WorkflowAnalyzer, node_id: str, *, title: str, max_rows: int | None = None) -> list[str]:
    node = analyzer.nodes[node_id]
    rows: list[list[str]] = []
    for link in sorted(node["outgoing"], key=lambda link: branch_sort_key(analyzer, link)):
        if not link.target_id:
            continue
        effective = analyzer.branch_target(link.target_id)
        if effective not in analyzer.nodes:
            continue
        label = clean(analyzer.best_link_label(link), limit=48)
        next_node = format_node_ref(analyzer, effective)
        if effective != link.target_id:
            next_node += f" (via {clean(analyzer.node_title(link.target_id), limit=48)})"
        rows.append([label, next_node, clean(node_note(analyzer.nodes[effective]), limit=72)])
    truncated = False
    if max_rows is not None and len(rows) > max_rows:
        rows = rows[:max_rows]
        truncated = True
    if not rows:
        return []
    lines = [title]
    for index, (branch, next_node, meaning) in enumerate(rows, 1):
        lines.append(f"{index}. {branch}")
        lines.append(f"   Следующий узел: {next_node}")
        lines.append(f"   Смысл: {meaning}")
        if index != len(rows):
            lines.append("")
    if truncated:
        lines.append(f"... ещё {len(node['outgoing']) - len(rows)} веток скрыто в режиме карточек.")
    return lines


def render_trace(trace_payload: dict[str, Any]) -> list[str]:
    lines = ["Вероятный путь:"]
    lines.append(f"- Корень: {trace_payload.get('rootId')} {clean(trace_payload.get('rootTitle') or '')}")
    match = trace_payload.get("match")
    if not match:
        lines.append("- Не найдено уверенной ветки по запросу.")
        candidates = trace_payload.get("candidates") or []
        if candidates:
            lines.append("Альтернативные кандидаты:")
            for index, candidate in enumerate(candidates, 1):
                lines.append(
                    f"{index}. оценка {candidate['score']}: {clean(candidate.get('comment') or '-')} -> "
                    f"{candidate['targetId']} {clean(candidate.get('targetTitle') or '')}"
                )
        return lines

    matched = clean(match.get("comment") or match.get("answerButton") or ", ".join(match.get("expectedIntents") or []) or ", ".join(match.get("keywords") or []) or match.get("linkType") or "-")
    lines.append(f"- Совпавшая ветка: {matched}")
    lines.append(f"- Цель: {match['targetId']} {clean(match.get('targetTitle') or '')}")
    path = trace_payload.get("path") or []
    for index, item in enumerate(path, 1):
        item_title = clean(item["title"])
        if item_title == item["type"]:
            item_title = role_name_for(item["type"])
        lines.append(f"{index}. {role_name_for(item['type'])}: {item_title}")
    candidates = trace_payload.get("candidates") or []
    if candidates:
        lines.append("Альтернативные кандидаты:")
        for index, candidate in enumerate(candidates, 1):
            lines.append(
                f"{index}. оценка {candidate['score']}: {clean(candidate.get('comment') or '-')} -> "
                f"{candidate['targetId']} {clean(candidate.get('targetTitle') or '')}"
            )
    return lines


def render_tree(analyzer: WorkflowAnalyzer, root: str | None, depth: int, max_nodes: int) -> list[str]:
    start = analyzer.resolve_focus_node(root)
    lines: list[str] = ["Дерево сценария:"]
    seen: set[str] = set()
    rendered = 0

    def walk(node_id: str, prefix: str, edge_label: str | None, is_last: bool, level: int, stack: set[str]) -> None:
        nonlocal rendered
        if rendered >= max_nodes or node_id not in analyzer.nodes:
            return

        node = analyzer.nodes[node_id]
        node_line = f"{role_name_for(node['type_name'])}: {display_title(analyzer, node_id)} ({hint_for(node['type_name'])})"
        note = node_note(node)
        if note and note != hint_for(node["type_name"]):
            node_line += f" | {note}"
        if edge_label is None:
            lines.append(node_line)
        else:
            connector = "`--" if is_last else "|--"
            lines.append(f"{prefix}{connector} {clean(edge_label, limit=72)} -> {node_line}")
        rendered += 1

        if level >= depth:
            return

        if node_id in stack:
            lines.append(f"{prefix}    [обнаружен цикл]")
            return

        children = [link for link in node["outgoing"] if link.target_id and link.target_id in analyzer.nodes]
        children.sort(key=lambda link: branch_sort_key(analyzer, link))
        if not children:
            return

        next_prefix = prefix + ("    " if is_last else "|   ")
        next_stack = set(stack)
        next_stack.add(node_id)
        for index, link in enumerate(children):
            if rendered >= max_nodes:
                lines.append(f"{next_prefix}`-- ... обрезано после {max_nodes} узлов ...")
                return
            child_last = index == len(children) - 1
            label = clean(analyzer.best_link_label(link), limit=72)
            target_id = link.target_id
            if target_id in seen:
                target_title = clean(analyzer.node_title(target_id))
                connector = "`--" if child_last else "|--"
                target_type = analyzer.nodes[target_id]["type_name"]
                lines.append(
                    f"{next_prefix}{connector} {label} -> {role_name_for(target_type)}: {target_title} (см. выше)"
                )
                continue
            seen.add(target_id)
            walk(target_id, next_prefix, label, child_last, level + 1, next_stack)

    seen.add(start)
    walk(start, "", None, True, 0, set())
    return lines


def build_payload(
    workflow: Path,
    *,
    root: str | None,
    query: str | None,
    intent: str | None,
    depth: int,
    max_nodes: int,
    map_depth: int,
    compact: bool,
    style: str,
) -> dict[str, Any]:
    analyzer = WorkflowAnalyzer(workflow)
    summary = sanitize_payload(analyzer.summary())
    trace_payload = sanitize_payload(analyzer.trace(query=query, intent=intent, root=root)) if (query or intent) else None
    focus_root = trace_payload["rootId"] if trace_payload else analyzer.resolve_focus_node(root)
    focus_title = clean(analyzer.node_title(focus_root))
    focus_node = analyzer.nodes[focus_root]
    route_path = analyzer.linear_path(focus_root, max_steps=depth + 2)

    payload: dict[str, Any] = {
        "summary": summary,
        "focusRoot": focus_root,
        "focusTitle": focus_title,
        "focusRole": focus_node["type_name"],
        "routePath": route_path,
        "scenarioMap": None,
        "tree": render_tree(analyzer, focus_root, depth, max_nodes),
        "compact": compact,
        "style": style,
    }
    report: list[str] = []
    header = [
        "Объяснение сценария Twin24",
        f"Сценарий: {summary.get('name')}",
        f"Путь: {summary.get('path')}",
        f"Узлы: {summary.get('nodeCount')} | Связи: {summary.get('edgeCount')} | Корни: {', '.join(summary.get('roots') or []) or '-'}",
        f"Узел по умолчанию: {summary.get('defaultNodeId')}" if summary.get("defaultNodeId") else None,
        f"Фокус: {focus_root} {focus_title} ({role_name_for(focus_node['type_name'])})",
        "",
    ]
    report.extend([line for line in header if line is not None])
    report.extend(scenario_summary(analyzer, focus_root, summary))
    report.append("")
    brief_mode = style == "brief"
    route_limit = 4 if brief_mode else 8
    map_limit = 12 if brief_mode else (18 if compact else 28)
    branch_limit = 5 if brief_mode else (8 if compact else None)
    scenario_map = render_scenario_map(analyzer, focus_root, depth=map_depth, max_rows=map_limit)
    payload["scenarioMap"] = scenario_map
    report.extend(scenario_map)
    report.append("")
    report.extend(render_route(analyzer, focus_root, max_steps=route_limit))
    last_path_node = route_path[-1] if route_path else focus_root
    if analyzer.nodes[last_path_node]["outgoing"]:
        if style == "cards":
            branch_title = "Карточки основных тем:" if last_path_node == focus_root and focus_node["type_name"] == "QuestionNode" else "Карточки условий:" if analyzer.nodes[last_path_node]["type_name"] == "ConditionNode" else "Прямые карточки:"
        else:
            branch_title = "Основные темы:" if last_path_node == focus_root and focus_node["type_name"] == "QuestionNode" else "Ветки условий:" if analyzer.nodes[last_path_node]["type_name"] == "ConditionNode" else "Прямые ветки:"
        report.append("")
        if style == "cards":
            report.extend(render_branch_cards(analyzer, last_path_node, title=branch_title, max_rows=branch_limit))
        else:
            report.extend(render_branch_table(analyzer, last_path_node, title=branch_title, max_rows=branch_limit))
    if trace_payload:
        report.append("")
        report.extend(render_trace(trace_payload))
    if style == "report" and not compact:
        report.append("")
        report.extend(render_workspace_map())
        report.append("")
        report.extend(render_notation())
        report.append("")
        report.extend(render_next_steps())
    payload["report"] = report
    if style == "report" and not compact:
        payload["repoMap"] = REPO_MAP
        payload["legend"] = LEGEND
        payload["nextSteps"] = NEXT_STEPS

    if trace_payload:
        payload["trace"] = render_trace(trace_payload)

    return payload


def format_text(payload: dict[str, Any]) -> str:
    return "\n".join(payload["report"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Explain a Twin24 workflow JSON export in a newcomer-friendly report format with a visual scenario map.")
    parser.add_argument("workflow", help="Path to workflow JSON")
    parser.add_argument("--root", help="Node id, marker, or label to focus on")
    parser.add_argument("--query", help="User query text for path tracing")
    parser.add_argument("--intent", help="Intent id for direct matching")
    parser.add_argument("--depth", type=int, default=4, help="Tree depth from the selected root")
    parser.add_argument("--max-nodes", type=int, default=60, help="Maximum number of nodes to render")
    parser.add_argument("--map-depth", type=int, default=2, help="Depth of the visual scenario map")
    parser.add_argument("--style", choices=("report", "brief", "cards"), default="report", help="Choose between the full report, a shorter brief, or a card-style view")
    parser.add_argument("--compact", action="store_true", help="Legacy shortcut for --style brief")
    parser.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
    parser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()
    global UNSAFE_OUTPUT
    UNSAFE_OUTPUT = bool(args.unsafe_output)
    depth = args.depth
    max_nodes = args.max_nodes
    style = args.style
    compact = bool(args.compact) or style == "brief"
    if args.compact and style == "report":
        style = "brief"
    if compact:
        if depth == 4:
            depth = 3
        if max_nodes == 60:
            max_nodes = 30
    payload = build_payload(
        Path(args.workflow),
        root=args.root,
        query=args.query,
        intent=args.intent,
        depth=depth,
        max_nodes=max_nodes,
        map_depth=args.map_depth,
        compact=compact,
        style=style,
    )
    safe_payload = payload if args.unsafe_output else sanitize_payload(payload)

    if args.output == "json":
        print(json.dumps(safe_payload, ensure_ascii=False, indent=2))
    else:
        print(format_text(safe_payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
