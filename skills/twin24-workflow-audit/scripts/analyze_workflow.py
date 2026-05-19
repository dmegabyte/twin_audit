#!/usr/bin/env python3
"""Analyze Twin24 workflow JSON exports."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit, urlunsplit

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
except ImportError:  # pragma: no cover - optional dependency for Excel export only
    Workbook = None
    Font = None
    PatternFill = None


VAR_RE = re.compile(r"\{([^{}]+)\}")
TOKEN_SPLIT_RE = re.compile(r"[^a-zA-Z0-9а-яА-Я_]+")
SENSITIVE_RE = re.compile(r"(token|secret|password|passwd|key)", re.IGNORECASE)
SENSITIVE_PARAM_RE = re.compile(
    r"(token|secret|password|passwd|key|authorization|chat_?id|id_telegram|spreadsheet(?:_?url|id)?|gid)",
    re.IGNORECASE,
)
SIMPLE_VAR_RE = re.compile(r"^[a-zA-Zа-яА-Я_][a-zA-Z0-9а-яА-Я_]*$")
PATH_VAR_RE = re.compile(r"^[a-zA-Zа-яА-Я_][a-zA-Z0-9а-яА-Я_]*(?:\.[a-zA-Zа-яА-Я_][a-zA-Z0-9а-яА-Я_]*)+$")
URL_RE = re.compile(r"https?://[^\s\"'>]+")
BEARER_RE = re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]+")
TELEGRAM_BOT_PATH_RE = re.compile(r"(/bot)[^/?]+")
GOOGLE_SHEETS_PATH_RE = re.compile(r"(/spreadsheets/d/)[^/?#]+")
GOOGLE_SCRIPT_ID_RE = re.compile(r"(/macros/s/)[^/?#]+")
REDACTED = "[redacted]"
BUILTIN_VARIABLES = {
    "answer",
    "chat_id",
    "context",
    "entities",
    "entity",
    "error",
    "id_telegram",
    "input",
    "intent",
    "message",
    "meta",
    "output",
    "payload",
    "question",
    "response",
    "result",
    "session",
    "status",
    "text",
    "user",
}

AUDIT_KIND_LABELS = {
    "dangling-link": "ссылка на несуществующий узел",
    "unreachable-nodes": "недостижимые узлы",
    "dead-end": "тупик",
    "question-missing-default": "вопрос без запасного маршрута",
    "duplicate-intents": "дублирующиеся intents",
    "condition-missing-default": "условие без запасной ветки",
    "request-missing-fallback": "запрос без fallback",
    "large-hub": "крупная развилка",
    "unused-variables": "неиспользуемые переменные",
    "undefined-variables": "неопределённые переменные",
    "complex-variable-expressions": "сложные выражения переменных",
    "sensitive-data": "потенциально чувствительные данные",
}

SEVERITY_LABELS = {
    "error": "Критично",
    "warning": "Предупреждение",
    "info": "Инфо",
}


@dataclass
class LinkRecord:
    source_id: str
    source_type: str
    link_type: str
    target_id: str | None
    comment: str
    sort: int | None
    answer_button: str | None
    expected_intents: list[str]
    keywords: list[str]
    conditions: list[dict[str, Any]]
    assignments: list[dict[str, Any]]
    raw: dict[str, Any]


class WorkflowAnalyzer:
    def __init__(self, workflow_path: Path) -> None:
        self.workflow_path = workflow_path
        self.data = json.loads(workflow_path.read_text(encoding="utf-8"))
        self.view_nodes = (
            self.data.get("viewDetails", {}).get("nodes", {})
            if isinstance(self.data.get("viewDetails"), dict)
            else {}
        )
        self.nodes_raw = self._normalize_nodes(self.data.get("nodes", {}))
        self.nodes: dict[str, dict[str, Any]] = {}
        self.links: list[LinkRecord] = []
        self.incoming: dict[str, list[LinkRecord]] = defaultdict(list)
        self._build()

    def _normalize_nodes(self, nodes: Any) -> dict[str, dict[str, Any]]:
        if isinstance(nodes, dict):
            return nodes
        if isinstance(nodes, list):
            normalized = {}
            for node in nodes:
                node_id = self._extract_id(node.get("properties", {}).get("id"))
                if node_id:
                    normalized[node_id] = node
            return normalized
        raise ValueError("Unsupported nodes structure in workflow JSON")

    def _build(self) -> None:
        for node_id, node in self.nodes_raw.items():
            props = node.get("properties", {})
            view = self.view_nodes.get(node_id, {})
            self.nodes[node_id] = {
                "id": node_id,
                "type": node.get("type", ""),
                "type_name": node.get("type", "").split("\\")[-1],
                "marker": props.get("marker"),
                "description": props.get("description"),
                "label": view.get("label"),
                "x": view.get("x"),
                "y": view.get("y"),
                "messages": self._extract_messages(props),
                "assignments": self._extract_assignments(props),
                "request": self._extract_request(props),
                "raw": node,
            }

        for node_id, node in self.nodes_raw.items():
            props = node.get("properties", {})
            for link in props.get("links", []) or []:
                record = self._normalize_link(node_id, self.nodes[node_id]["type_name"], link)
                self.links.append(record)
                if record.target_id:
                    self.incoming[record.target_id].append(record)

            error_link = props.get("errorLink")
            if isinstance(error_link, dict):
                record = self._normalize_link(node_id, self.nodes[node_id]["type_name"], error_link)
                self.links.append(record)
                if record.target_id:
                    self.incoming[record.target_id].append(record)

        outgoing_map: dict[str, list[LinkRecord]] = defaultdict(list)
        for link in self.links:
            outgoing_map[link.source_id].append(link)
        for node_id, record in self.nodes.items():
            record["outgoing"] = outgoing_map.get(node_id, [])
            record["incoming"] = self.incoming.get(node_id, [])

    def _normalize_link(self, source_id: str, source_type: str, link: dict[str, Any]) -> LinkRecord:
        props = link.get("properties", {})
        keywords = []
        for key in ("phrases", "rawKeywords", "keywords"):
            for item in props.get(key, []) or []:
                keyword = self._extract_keyword(item)
                if keyword:
                    keywords.append(keyword)
        return LinkRecord(
            source_id=source_id,
            source_type=source_type,
            link_type=link.get("type", ""),
            target_id=self._extract_id(props.get("id")),
            comment=str(props.get("comment") or ""),
            sort=props.get("sort"),
            answer_button=self._extract_answer_button(props),
            expected_intents=list((props.get("expectedIntents") or {}).keys()),
            keywords=keywords,
            conditions=self._extract_conditions(props),
            assignments=self._extract_assignments(props),
            raw=link,
        )

    def _extract_id(self, nested: Any) -> str | None:
        if isinstance(nested, dict):
            props = nested.get("properties", {})
            value = props.get("value")
            if isinstance(value, str):
                return value
        return None

    def _extract_answer_button(self, props: dict[str, Any]) -> str | None:
        button = props.get("answerButton")
        if isinstance(button, dict):
            return button.get("properties", {}).get("title")
        return None

    def _extract_keyword(self, item: Any) -> str | None:
        if isinstance(item, dict):
            return item.get("properties", {}).get("keyword")
        if isinstance(item, str):
            return item
        return None

    def node_role(self, node_type: str) -> str:
        if node_type == "QuestionNode":
            return "Вопрос"
        if node_type == "ConditionNode":
            return "Условие"
        if node_type == "StatementNode":
            return "Выражение"
        if node_type == "RequestNode":
            return "Запрос к серверу"
        if node_type == "InformationNode":
            return "Информация"
        if node_type in {"CommitResultNode", "CommitCustomResultNode"}:
            return "Результат"
        if node_type == "PortalNode":
            return "Телепорт"
        if node_type == "EmptyNode":
            return "Пустой"
        if node_type == "RandomNode":
            return "Случайный выбор"
        if node_type == "IterativeNode":
            return "Порядковый выбор"
        if node_type == "EntryNode":
            return "Настройки"
        if node_type == "HelpResultNode":
            return "Помощь"
        if node_type == "BotSwitchingResultNode":
            return "Переключение бота"
        return "Блок сценария"

    def node_summary_label(self, node_id: str) -> str:
        node = self.nodes[node_id]
        role = self.node_role(node["type_name"])
        return f"{self.node_title(node_id)} [{role}]"

    def _extract_messages(self, props: dict[str, Any]) -> list[str]:
        messages = []
        for key in (
            "introductionMessage",
            "prompterMessage",
            "repeatMessages",
            "continueInputMessages",
            "redirectMessage",
        ):
            messages.extend(self._flatten_strings(props.get(key)))
        return [message for message in messages if message.strip()]

    def _extract_request(self, props: dict[str, Any]) -> dict[str, Any] | None:
        if "url" not in props:
            return None
        method_value = props.get("method")
        if isinstance(method_value, dict):
            method_value = method_value.get("properties", {}).get("value")
        return {
            "url": props.get("url"),
            "method": method_value,
            "async": props.get("async"),
            "useProxy": props.get("useProxy"),
            "headers": props.get("headers") or [],
            "params": props.get("params") or [],
        }

    def _extract_assignments(self, data: Any) -> list[dict[str, Any]]:
        assignments: list[dict[str, Any]] = []

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                type_value = value.get("type", "")
                if isinstance(type_value, str) and type_value.endswith("Assignment"):
                    props = value.get("properties", {})
                    assignments.append(
                        {
                            "field": props.get("field"),
                            "value": self._stringify(props.get("value")),
                            "priority": props.get("priority"),
                        }
                    )
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(data)
        return assignments

    def _extract_conditions(self, props: dict[str, Any]) -> list[dict[str, Any]]:
        items = []
        for item in props.get("conditions", []) or []:
            if isinstance(item, dict):
                condition_props = item.get("properties", {})
                items.append(
                    {
                        "field": condition_props.get("field")
                        or condition_props.get("name")
                        or condition_props.get("parameter"),
                        "operator": condition_props.get("operator"),
                        "value": self._stringify(
                            condition_props.get("value")
                            or condition_props.get("expected")
                            or condition_props.get("parameterValue")
                        ),
                    }
                )
        return items

    def _flatten_strings(self, value: Any) -> list[str]:
        output: list[str] = []
        if isinstance(value, str):
            output.append(value)
        elif isinstance(value, list):
            for item in value:
                output.extend(self._flatten_strings(item))
        elif isinstance(value, dict):
            for child in value.values():
                output.extend(self._flatten_strings(child))
        return output

    def _walk_strings(self, value: Any) -> list[str]:
        strings: list[str] = []
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, list):
            for item in value:
                strings.extend(self._walk_strings(item))
        elif isinstance(value, dict):
            for child in value.values():
                strings.extend(self._walk_strings(child))
        return strings

    def _extract_variable_tokens(self, text: str) -> tuple[list[str], list[str]]:
        simple: list[str] = []
        complex_exprs: list[str] = []
        for raw in VAR_RE.findall(text):
            candidate = raw.strip()
            if not candidate:
                continue
            if SIMPLE_VAR_RE.match(candidate):
                simple.append(candidate)
            elif PATH_VAR_RE.match(candidate):
                simple.append(candidate.split('.', 1)[0])
            else:
                complex_exprs.append(candidate)
        return simple, complex_exprs

    def _collect_references(
        self,
        value: Any,
        *,
        node_id: str,
        source_kind: str,
        link: LinkRecord | None = None,
    ) -> list[dict[str, Any]]:
        refs: list[dict[str, Any]] = []
        for text in self._walk_strings(value):
            simple_names, complex_exprs = self._extract_variable_tokens(text)
            for name in simple_names:
                refs.append(
                    {
                        "name": name,
                        "kind": "simple",
                        "sourceKind": source_kind,
                        "nodeId": node_id,
                        "nodeType": self.nodes[node_id]["type_name"],
                        "nodeTitle": self.node_title(node_id),
                        "linkType": link.link_type.split("\\")[-1] if link else None,
                    }
                )
            for expr in complex_exprs:
                refs.append(
                    {
                        "name": expr,
                        "kind": "complex",
                        "sourceKind": source_kind,
                        "nodeId": node_id,
                        "nodeType": self.nodes[node_id]["type_name"],
                        "nodeTitle": self.node_title(node_id),
                        "linkType": link.link_type.split("\\")[-1] if link else None,
                    }
                )
        return refs

    def _stringify(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if isinstance(value, (int, float, bool)):
            return str(value)
        if isinstance(value, list):
            return ", ".join(self._stringify(item) for item in value if self._stringify(item))
        if isinstance(value, dict):
            if "properties" in value and "value" in value["properties"]:
                return self._stringify(value["properties"]["value"])
            return json.dumps(value, ensure_ascii=False, sort_keys=True)
        return str(value)

    def roots(self) -> list[str]:
        roots = []
        for node_id, record in self.nodes.items():
            if record["type_name"] == "EntryNode":
                roots.append(node_id)
        for key in ("defaultNodeId", "timoutHelpNodeId"):
            maybe = self.data.get(key)
            if isinstance(maybe, str) and maybe in self.nodes and maybe not in roots:
                roots.append(maybe)
        return roots

    def reachable_ids(self) -> set[str]:
        seen: set[str] = set()
        queue = deque(self.roots())
        while queue:
            node_id = queue.popleft()
            if node_id in seen or node_id not in self.nodes:
                continue
            seen.add(node_id)
            for link in self.nodes[node_id]["outgoing"]:
                if link.target_id and link.target_id not in seen:
                    queue.append(link.target_id)
        return seen

    def count_by_type(self) -> dict[str, int]:
        return dict(Counter(node["type_name"] for node in self.nodes.values()))

    def find_node(self, key: str | None) -> str | None:
        if not key:
            return None
        if key in self.nodes:
            return key
        lowered = key.casefold()
        matches = []
        for node_id, node in self.nodes.items():
            for candidate in (node["marker"], node["label"], node["description"]):
                if isinstance(candidate, str) and candidate.casefold() == lowered:
                    matches.append(node_id)
        if len(matches) == 1:
            return matches[0]
        fuzzy_matches = []
        for node_id, node in self.nodes.items():
            candidates = [self.node_title(node_id), node["marker"], node["label"], node["description"]]
            for candidate in candidates:
                if isinstance(candidate, str) and lowered in candidate.casefold():
                    fuzzy_matches.append(node_id)
                    break
        if len(fuzzy_matches) == 1:
            return fuzzy_matches[0]
        return None

    def resolve_focus_node(self, root: str | None) -> str:
        found = self.find_node(root)
        if found:
            return found
        default = self.data.get("defaultNodeId")
        if isinstance(default, str) and default in self.nodes:
            return default
        roots = self.roots()
        if roots:
            return roots[0]
        raise ValueError("Could not determine root node")

    def node_title(self, node_id: str) -> str:
        node = self.nodes[node_id]
        parts = []
        if node.get("label"):
            parts.append(str(node["label"]).strip())
        marker = str(node.get("marker") or "").strip()
        if marker and marker not in parts:
            parts.append(marker)
        if not parts:
            parts.append(node["type_name"])
        return " / ".join(parts)

    def branch_target(self, node_id: str) -> str:
        current = node_id
        visited: set[str] = set()
        while current in self.nodes and current not in visited:
            visited.add(current)
            node = self.nodes[current]
            if node["type_name"] not in {"PortalNode", "EmptyNode"}:
                return current
            if len(node["outgoing"]) != 1:
                return current
            next_id = node["outgoing"][0].target_id
            if not next_id:
                return current
            current = next_id
        return current

    def linear_path(self, start_id: str, max_steps: int = 12) -> list[str]:
        path = []
        current = start_id
        visited: set[str] = set()
        while current in self.nodes and current not in visited and len(path) < max_steps:
            path.append(current)
            visited.add(current)
            outgoing = self.nodes[current]["outgoing"]
            if len(outgoing) != 1:
                break
            next_id = outgoing[0].target_id
            if not next_id:
                break
            current = next_id
        return path

    def summary(self) -> dict[str, Any]:
        question_nodes = [node for node in self.nodes.values() if node["type_name"] == "QuestionNode"]
        request_nodes = [node for node in self.nodes.values() if node["type_name"] == "RequestNode"]
        role_counts = Counter(self.node_role(node["type_name"]) for node in self.nodes.values())
        return {
            "path": str(self.workflow_path),
            "name": self.data.get("name"),
            "solverType": self.data.get("solverType"),
            "nlpType": self.data.get("nlpType"),
            "language": self.data.get("language"),
            "nodeCount": len(self.nodes),
            "edgeCount": len(self.links),
            "roots": self.roots(),
            "defaultNodeId": self.data.get("defaultNodeId"),
            "typeCounts": self.count_by_type(),
            "roleCounts": dict(role_counts),
            "questionNodeCount": len(question_nodes),
            "requestNodeCount": len(request_nodes),
            "requestUrls": sorted({node["request"]["url"] for node in request_nodes if node.get("request") and node["request"].get("url")}),
            "reachableNodeCount": len(self.reachable_ids()),
        }

    def graph_export(self) -> dict[str, Any]:
        nodes = []
        for node in self.nodes.values():
            nodes.append(
                {
                    "id": node["id"],
                    "type": node["type_name"],
                    "role": self.node_role(node["type_name"]),
                    "marker": node["marker"],
                    "label": node["label"],
                    "description": node["description"],
                    "messages": node["messages"],
                    "assignmentCount": len(node["assignments"]),
                    "request": node["request"],
                    "outgoingCount": len(node["outgoing"]),
                    "incomingCount": len(node["incoming"]),
                }
            )
        edges = []
        for link in self.links:
            edges.append(
                {
                    "source": link.source_id,
                    "sourceType": link.source_type,
                    "target": link.target_id,
                    "linkType": link.link_type.split("\\")[-1],
                    "comment": link.comment,
                    "answerButton": link.answer_button,
                    "expectedIntents": link.expected_intents,
                    "keywords": link.keywords,
                    "conditions": link.conditions,
                }
            )
        return {"nodes": nodes, "edges": edges}

    def variables(self) -> dict[str, Any]:
        definitions: list[dict[str, Any]] = []
        defined_names: set[str] = set()
        for node in self.nodes.values():
            for assignment in node["assignments"]:
                field = assignment.get("field")
                if field:
                    defined_names.add(str(field))
                    definitions.append(
                        {
                            "nodeId": node["id"],
                            "nodeType": node["type_name"],
                            "nodeTitle": self.node_title(node["id"]),
                            "field": field,
                            "value": assignment.get("value"),
                        }
                    )
            for link in node["outgoing"]:
                for assignment in link.assignments:
                    field = assignment.get("field")
                    if field:
                        defined_names.add(str(field))
                        definitions.append(
                            {
                                "nodeId": node["id"],
                                "nodeType": node["type_name"],
                                "nodeTitle": self.node_title(node["id"]),
                                "field": field,
                                "value": assignment.get("value"),
                            }
                        )

        references = self.referenced_variables()
        simple_references = [item for item in references if item["kind"] == "simple"]
        complex_references = [item for item in references if item["kind"] == "complex"]
        referenced_names = {item["name"] for item in simple_references}
        builtin_references = sorted(name for name in referenced_names if name in BUILTIN_VARIABLES)
        undefined = sorted(referenced_names - defined_names - BUILTIN_VARIABLES)
        return {
            "definitions": definitions,
            "definedNames": sorted(defined_names),
            "referencedNames": sorted(referenced_names),
            "referenceCount": len(simple_references),
            "complexReferenceCount": len(complex_references),
            "complexReferenceExpressions": sorted({item["name"] for item in complex_references})[:100],
            "builtinReferences": builtin_references,
            "unusedDefinitions": sorted(defined_names - referenced_names),
            "undefinedReferences": undefined,
            "referenceLocations": simple_references[:200],
        }

    def referenced_variables(self) -> list[dict[str, Any]]:
        refs: list[dict[str, Any]] = []
        for node in self.nodes.values():
            if node.get("request"):
                refs.extend(self._collect_references(node["request"], node_id=node["id"], source_kind="request"))
            if node["messages"]:
                refs.extend(self._collect_references(node["messages"], node_id=node["id"], source_kind="message"))
            for assignment in node["assignments"]:
                refs.extend(self._collect_references(assignment.get("value"), node_id=node["id"], source_kind="assignment"))
            for link in node["outgoing"]:
                if link.conditions:
                    refs.extend(self._collect_references(link.conditions, node_id=node["id"], source_kind="condition", link=link))
                for assignment in link.assignments:
                    refs.extend(self._collect_references(assignment.get("value"), node_id=node["id"], source_kind="link-assignment", link=link))
        return refs

    def information_blocks(self) -> list[dict[str, Any]]:
        items = []
        for node in self.nodes.values():
            if node["type_name"] in {"InformationNode", "QuestionNode", "StatementNode"} and node["messages"]:
                items.append({"id": node["id"], "type": node["type_name"], "title": self.node_title(node["id"]), "messages": node["messages"]})
        return items

    def conditions(self) -> list[dict[str, Any]]:
        items = []
        for node in self.nodes.values():
            if node["type_name"] != "ConditionNode":
                continue
            branches = []
            for link in node["outgoing"]:
                branches.append(
                    {
                        "targetId": link.target_id,
                        "targetTitle": self.node_title(link.target_id) if link.target_id in self.nodes else None,
                        "comment": link.comment,
                        "conditions": link.conditions,
                        "isDefault": "Default" in link.link_type or "Po umolchaniyu" in link.comment,
                    }
                )
            items.append({"id": node["id"], "title": self.node_title(node["id"]), "role": self.node_role(node["type_name"]), "branches": branches})
        return items

    def branches(self, root: str | None = None) -> dict[str, Any]:
        root_id = self.resolve_focus_node(root)
        node = self.nodes[root_id]
        branches = []
        for link in node["outgoing"]:
            if not link.target_id:
                continue
            effective = self.branch_target(link.target_id)
            branches.append(
                {
                    "fromNodeId": root_id,
                    "fromTitle": self.node_title(root_id),
                    "linkType": link.link_type.split("\\")[-1],
                    "comment": link.comment,
                    "answerButton": link.answer_button,
                    "expectedIntents": link.expected_intents,
                    "keywords": link.keywords,
                    "rawTargetId": link.target_id,
                    "effectiveTargetId": effective,
                    "effectiveTargetTitle": self.node_title(effective) if effective in self.nodes else None,
                }
            )
        return {"rootId": root_id, "rootTitle": self.node_title(root_id), "branches": branches}

    def nlu_map(self) -> list[dict[str, Any]]:
        result = []
        for node in self.nodes.values():
            if node["type_name"] != "QuestionNode":
                continue
            routes = []
            for link in node["outgoing"]:
                kind = "other"
                if "TwinAIQuestionLink" in link.link_type:
                    kind = "nlu"
                elif "KeywordsQuestionLink" in link.link_type:
                    kind = "keywords"
                elif "DefaultQuestionLink" in link.link_type:
                    kind = "default"
                routes.append({"kind": kind, "targetId": link.target_id, "targetTitle": self.node_title(link.target_id) if link.target_id in self.nodes else None, "comment": link.comment, "answerButton": link.answer_button, "expectedIntents": link.expected_intents, "keywords": link.keywords})
            result.append({"id": node["id"], "title": self.node_title(node["id"]), "routes": routes})
        return result

    def requests(self) -> list[dict[str, Any]]:
        items = []
        for node in self.nodes.values():
            if node["type_name"] != "RequestNode" or not node.get("request"):
                continue
            items.append(
                {
                    "id": node["id"],
                    "title": self.node_title(node["id"]),
                    "method": node["request"].get("method"),
                    "url": node["request"].get("url"),
                    "outgoing": [{"linkType": link.link_type.split("\\")[-1], "comment": link.comment, "targetId": link.target_id, "targetTitle": self.node_title(link.target_id) if link.target_id in self.nodes else None, "assignments": link.assignments} for link in node["outgoing"]],
                }
            )
        return items

    def audit(self) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []
        reachable = self.reachable_ids()
        for link in self.links:
            if link.target_id and link.target_id not in self.nodes:
                findings.append({"severity": "error", "kind": "dangling-link", "message": f"{link.source_id} ссылается на отсутствующий узел {link.target_id}"})

        unreachable = sorted(set(self.nodes) - reachable)
        if unreachable:
            findings.append({"severity": "warning", "kind": "unreachable-nodes", "message": f"{len(unreachable)} nodes are unreachable from the discovered roots", "nodeIds": unreachable[:50]})

        for node in self.nodes.values():
            title = self.node_title(node["id"])
            if title == node["type_name"]:
                title = self.node_role(node["type_name"])
            if len(node["outgoing"]) == 0 and node["type_name"] in {"QuestionNode", "ConditionNode", "RequestNode", "PortalNode", "EmptyNode"}:
                findings.append({"severity": "warning", "kind": "dead-end", "message": f"{node['id']} ({title}) - это конечный {self.node_role(node['type_name'])}"})

            if node["type_name"] == "QuestionNode":
                if node["outgoing"] and not any("DefaultQuestionLink" in link.link_type for link in node["outgoing"]):
                    findings.append({"severity": "warning", "kind": "question-missing-default", "message": f"{node['id']} ({title}) - нет запасного маршрута по умолчанию"})
                seen_intents: dict[str, list[str]] = defaultdict(list)
                for link in node["outgoing"]:
                    for intent in link.expected_intents:
                        seen_intents[intent].append(link.target_id or "<missing>")
                duplicates = {intent: targets for intent, targets in seen_intents.items() if len(targets) > 1}
                if duplicates:
                    findings.append({"severity": "warning", "kind": "duplicate-intents", "message": f"{node['id']} ({title}) повторно использует intents в нескольких ветках", "details": duplicates})

            if node["type_name"] == "ConditionNode":
                has_default = any("Default" in link.link_type or "Po umolchaniyu" in link.comment for link in node["outgoing"])
                if node["outgoing"] and not has_default:
                    findings.append({"severity": "warning", "kind": "condition-missing-default", "message": f"{node['id']} ({title}) - нет ветки по умолчанию"})

            if node["type_name"] == "RequestNode":
                outgoing_types = {link.link_type.split("\\")[-1] for link in node["outgoing"]}
                if "DefaultRequestLink" not in outgoing_types and node["outgoing"]:
                    findings.append({"severity": "warning", "kind": "request-missing-fallback", "message": f"{node['id']} ({title}) - нет явной fallback-ветки для запроса"})

            if len(node["outgoing"]) >= 8:
                findings.append({"severity": "info", "kind": "large-hub", "message": f"{node['id']} ({title}) разветвляется на {len(node['outgoing'])} веток"})

        variables = self.variables()
        if variables["unusedDefinitions"]:
            findings.append({"severity": "info", "kind": "unused-variables", "message": f"{len(variables['unusedDefinitions'])} переменных присвоены, но не используются через синтаксис {{var}}", "variables": variables["unusedDefinitions"][:50]})
        if variables["undefinedReferences"]:
            findings.append({"severity": "warning", "kind": "undefined-variables", "message": f"{len(variables['undefinedReferences'])} простых шаблонных переменных используются без видимого присваивания", "variables": variables["undefinedReferences"][:50]})
        if variables["complexReferenceCount"]:
            findings.append({"severity": "info", "kind": "complex-variable-expressions", "message": f"{variables['complexReferenceCount']} шаблонных выражений пропущены в проверке undefined-переменных, потому что это не простые ссылки {{var}}", "examples": variables["complexReferenceExpressions"][:20]})

        sensitive = self.find_sensitive_items()
        if sensitive:
            findings.append({"severity": "warning", "kind": "sensitive-data", "message": "Обнаружены потенциальные секреты, токены или внутренние endpoints", "examples": sensitive[:20]})

        severity_order = {"error": 0, "warning": 1, "info": 2}
        findings.sort(key=lambda item: (severity_order[item["severity"]], item["kind"]))
        return findings

    def find_sensitive_items(self) -> list[str]:
        hits = []
        for node in self.nodes.values():
            for assignment in node["assignments"]:
                field = str(assignment.get("field") or "")
                value = str(assignment.get("value") or "")
                if SENSITIVE_RE.search(field) or SENSITIVE_RE.search(value):
                    hits.append(f"{node['id']}: assignment {field}")
            request = node.get("request")
            if request and request.get("url"):
                url = str(request["url"])
                if url.startswith("http://") or "token" in url.casefold():
                    hits.append(f"{node['id']}: request {url}")
        return hits

    def mermaid(self, root: str | None = None, depth: int = 4, max_nodes: int = 60) -> str:
        start = self.resolve_focus_node(root)
        queue = deque([(start, 0)])
        seen: set[str] = set()
        order: list[str] = []
        edges: list[LinkRecord] = []
        while queue and len(order) < max_nodes:
            node_id, level = queue.popleft()
            if node_id in seen or node_id not in self.nodes:
                continue
            seen.add(node_id)
            order.append(node_id)
            if level >= depth:
                continue
            for link in self.nodes[node_id]["outgoing"]:
                if link.target_id and link.target_id in self.nodes:
                    edges.append(link)
                    queue.append((link.target_id, level + 1))
        aliases = {node_id: f"N{index}" for index, node_id in enumerate(order)}
        lines = ["graph TD"]
        for node_id in order:
            title = self.node_title(node_id).replace('"', "'")
            label = f"{title}\\n{self.nodes[node_id]['type_name']}"
            lines.append(f'    {aliases[node_id]}["{label}"]')
        for link in edges:
            if link.source_id not in aliases or link.target_id not in aliases:
                continue
            edge_label = self.best_link_label(link).replace('"', "'")
            if edge_label:
                lines.append(f'    {aliases[link.source_id]} -->|"{edge_label}"| {aliases[link.target_id]}')
            else:
                lines.append(f"    {aliases[link.source_id]} --> {aliases[link.target_id]}")
        return "\n".join(lines)

    def best_link_label(self, link: LinkRecord) -> str:
        if link.comment:
            return link.comment
        if link.answer_button:
            return link.answer_button
        if link.expected_intents:
            return ", ".join(link.expected_intents[:2])
        if link.keywords:
            return ", ".join(link.keywords[:2])
        return link.link_type.split("\\")[-1]

    def trace(self, query: str | None = None, intent: str | None = None, root: str | None = None) -> dict[str, Any]:
        root_id = self.resolve_focus_node(root)
        root_node = self.nodes[root_id]
        candidates = []
        for link in root_node["outgoing"]:
            score = self.score_link(link, query=query, intent=intent)
            if score > 0:
                candidates.append((score, link))
        candidates.sort(key=lambda item: item[0], reverse=True)
        if not candidates or not candidates[0][1].target_id:
            return {"rootId": root_id, "rootTitle": self.node_title(root_id), "match": None, "path": [], "candidates": []}
        best_score, best_link = candidates[0]
        path = [root_id] + self.linear_path(best_link.target_id)
        return {
            "rootId": root_id,
            "rootTitle": self.node_title(root_id),
            "match": {
                "score": best_score,
                "linkType": best_link.link_type.split("\\")[-1],
                "comment": best_link.comment,
                "answerButton": best_link.answer_button,
                "expectedIntents": best_link.expected_intents,
                "keywords": best_link.keywords,
                "targetId": best_link.target_id,
                "targetTitle": self.node_title(best_link.target_id),
            },
            "path": [{"id": node_id, "type": self.nodes[node_id]["type_name"], "title": self.node_title(node_id)} for node_id in path],
            "candidates": [{"score": score, "targetId": link.target_id, "targetTitle": self.node_title(link.target_id) if link.target_id in self.nodes else None, "comment": link.comment} for score, link in candidates[:5]],
        }

    def score_link(self, link: LinkRecord, query: str | None, intent: str | None) -> int:
        score = 0
        haystack_parts = [link.comment, link.answer_button or "", " ".join(link.expected_intents), " ".join(link.keywords)]
        if link.target_id in self.nodes:
            haystack_parts.append(self.node_title(link.target_id))
        haystack = " ".join(haystack_parts).casefold()
        if intent:
            intent_lower = intent.casefold()
            for expected in link.expected_intents:
                if intent_lower == expected.casefold():
                    score += 10
                elif intent_lower in expected.casefold():
                    score += 6
        if query:
            for token in [token for token in TOKEN_SPLIT_RE.split(query.casefold()) if token]:
                if token in haystack:
                    score += 1
        return score


def sanitize_url(url: str, *, nested: bool = False) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not parts.scheme or not parts.netloc:
        return url

    path = TELEGRAM_BOT_PATH_RE.sub(r"\1[redacted]", parts.path)
    path = GOOGLE_SHEETS_PATH_RE.sub(r"\1[redacted]", path)
    path = GOOGLE_SCRIPT_ID_RE.sub(r"\1[redacted]", path)

    sanitized_query: list[tuple[str, str]] = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if SENSITIVE_PARAM_RE.search(key):
            sanitized_query.append((key, REDACTED))
        elif value.startswith("http://") or value.startswith("https://"):
            sanitized_query.append((key, sanitize_url(value, nested=True)))
        else:
            sanitized_query.append((key, value))

    if nested:
        query = ""
    else:
        query = "&".join(
            f"{quote(key, safe='_-')}"
            f"={quote(value, safe=':/[]{}_-.,')}"
            for key, value in sanitized_query
        )
    return urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))


def sanitize_string(value: str) -> str:
    sanitized = BEARER_RE.sub(r"\1 [redacted]", value)
    sanitized = URL_RE.sub(lambda match: sanitize_url(match.group(0)), sanitized)
    return sanitized


def sanitize_payload(value: Any, *, key: str | None = None) -> Any:
    if isinstance(value, dict):
        field_name = str(value.get("field") or "")
        sanitized: dict[str, Any] = {}
        for child_key, child_value in value.items():
            if child_key == "url" and isinstance(child_value, str):
                sanitized[child_key] = sanitize_url(child_value)
                continue
            if child_key == "value" and field_name and SENSITIVE_PARAM_RE.search(field_name):
                sanitized[child_key] = REDACTED
                continue
            sanitized[child_key] = sanitize_payload(child_value, key=child_key)
        return sanitized
    if isinstance(value, list):
        return [sanitize_payload(item, key=key) for item in value]
    if isinstance(value, str):
        if key and SENSITIVE_PARAM_RE.search(key):
            return REDACTED
        return sanitize_string(value)
    if key and SENSITIVE_PARAM_RE.search(key) and value is not None:
        return REDACTED
    return value


def format_audit_message(finding: dict[str, Any]) -> str:
    kind = finding.get("kind", "")
    label = AUDIT_KIND_LABELS.get(kind, kind)
    message = finding.get("message") or ""
    if kind == "dangling-link":
        return f"Ссылка ведёт в несуществующий узел: {message}"
    if kind == "unreachable-nodes":
        return f"{message}. Обычно это оторванная логика или мёртвые ветки."
    if kind == "dead-end":
        return f"{message}. Пользователь может упереться в тупик."
    if kind == "question-missing-default":
        return f"{message}. Неожиданный ответ пользователя может оборвать ветку."
    if kind == "condition-missing-default":
        return f"{message}. Если ни одно условие не сработает, сценарий останется без следующего шага."
    if kind == "request-missing-fallback":
        return f"{message}. При ошибке внешнего запроса может не быть безопасного продолжения."
    if kind == "duplicate-intents":
        return f"{message}. Один и тот же intent используется в нескольких ветках."
    if kind == "large-hub":
        return f"{message}. Это крупный узел-развилка, его стоит проверять отдельно."
    if kind == "unused-variables":
        return f"{message}. Обычно это мусор, старые поля или недоделанная логика."
    if kind == "undefined-variables":
        return f"{message}. Если эти переменные реально используются, в тексте или условиях будет пусто."
    if kind == "complex-variable-expressions":
        return f"{message}. Эти выражения не проверялись как простые шаблонные переменные."
    if kind == "sensitive-data":
        return f"{message}. Их лучше не показывать без необходимости."
    return f"{label}: {message}" if message else label


BRANCH_VARIABLES = {
    'Статус заказа': {'body', 'client_id', 'client_name', 'client_phone', 'comment', 'cost', 'delivery_date', 'email_status', 'gift_present', 'gift_sert_date', 'meta', 'order_cancel_reason', 'order_datetime', 'order_delivery', 'order_number', 'order_status', 'payment', 'shop_type', 'step', 'userAnswer', 'userAnswer0', 'x', 'date_of_born'},
    'Условия доставки': {'body', 'client_name', 'client_phone', 'comment', 'date_time', 'delivery_date', 'line', 'meta', 'order_datetime', 'order_delivery', 'order_number', 'order_status', 'payment', 'step', 'telephone'},
    'Изменить данные покупателя': {'client_email', 'client_name', 'client_phone', 'comment', 'meta', 'prompt', 'result', 'step', 'userAnswer', 'userAnswer0'},
    'Дисконтная карта': {'GPT_VERS', 'prompt', 'result', 'step', 'userAnswer'},
    'Ассортимент': {'comment', 'model', 'prompt', 'result', 'step', 'userAnswer'},
    'технический сбой': {'GPT_VERS', 'body', 'client_id', 'client_email', 'client_name', 'client_phone', 'comment', 'cost', 'diag', 'lastError', 'model', 'prompt', 'result', 'screenshot', 'step', 'step_0', 'userAnswer', 'userAnswer0'},
    'Подарочный сертификат': {'count', 'gift_sert_date', 'meta', 'step'},
    'отменить/восстановить': {'order_number', 'reason', 'step', 'userAnswer'},
    'меню / центральный вопрос': {'karta', 'korzina', 'magazin', 'offera', 'pochta', 'telephone', 'userAnswer0'},
    'Служебные и общие': {'assistId', 'authorization', 'auto_ans', 'answer1', 'datetime', 'lenght_mes', 'sentence_id', 'TOKEN', 'body', 'meta', 'result'},
}


def branch_for(name: str) -> str:
    for branch, variables in BRANCH_VARIABLES.items():
        if name in variables:
            return branch
    return 'Прочее'


def workflow_branch_labels(analyzer: WorkflowAnalyzer) -> set[str]:
    labels = set()
    for branch in analyzer.branches()["branches"]:
        label = branch["comment"] or branch["answerButton"] or ", ".join(branch["expectedIntents"]) or ", ".join(branch["keywords"]) or branch["effectiveTargetTitle"] or branch["linkType"]
        if label:
            labels.add(str(label))
    return labels


def node_signature(node: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": node["type_name"],
        "marker": node.get("marker"),
        "label": node.get("label"),
        "description": node.get("description"),
        "messages": node.get("messages", [])[:3],
        "request": node.get("request"),
        "outgoingCount": len(node.get("outgoing", [])),
    }


def diff_workflows(left_path: Path, right_path: Path) -> dict[str, Any]:
    left = WorkflowAnalyzer(left_path)
    right = WorkflowAnalyzer(right_path)
    left_summary = left.summary()
    right_summary = right.summary()
    left_types = Counter(left_summary["typeCounts"])
    right_types = Counter(right_summary["typeCounts"])
    type_delta = {node_type: right_types.get(node_type, 0) - left_types.get(node_type, 0) for node_type in sorted(set(left_types) | set(right_types)) if right_types.get(node_type, 0) != left_types.get(node_type, 0)}
    left_vars = left.variables()
    right_vars = right.variables()
    left_urls = set(left_summary["requestUrls"])
    right_urls = set(right_summary["requestUrls"])
    shared_ids = sorted(set(left.nodes) & set(right.nodes))
    changed_nodes = []
    for node_id in shared_ids:
        left_sig = node_signature(left.nodes[node_id])
        right_sig = node_signature(right.nodes[node_id])
        if left_sig != right_sig:
            changed_nodes.append({"id": node_id, "leftTitle": left.node_title(node_id), "rightTitle": right.node_title(node_id), "left": left_sig, "right": right_sig})
    left_branch_labels = workflow_branch_labels(left)
    right_branch_labels = workflow_branch_labels(right)
    return {
        "left": {"path": str(left_path), "name": left_summary["name"], "nodeCount": left_summary["nodeCount"], "edgeCount": left_summary["edgeCount"]},
        "right": {"path": str(right_path), "name": right_summary["name"], "nodeCount": right_summary["nodeCount"], "edgeCount": right_summary["edgeCount"]},
        "summaryDelta": {
            "nodeCount": right_summary["nodeCount"] - left_summary["nodeCount"],
            "edgeCount": right_summary["edgeCount"] - left_summary["edgeCount"],
            "reachableNodeCount": right_summary["reachableNodeCount"] - left_summary["reachableNodeCount"],
            "questionNodeCount": right_summary["questionNodeCount"] - left_summary["questionNodeCount"],
            "requestNodeCount": right_summary["requestNodeCount"] - left_summary["requestNodeCount"],
        },
        "typeCountDelta": type_delta,
        "roots": {"leftOnly": sorted(set(left_summary["roots"]) - set(right_summary["roots"])), "rightOnly": sorted(set(right_summary["roots"]) - set(left_summary["roots"]))},
        "variables": {
            "addedDefinitions": sorted(set(right_vars["definedNames"]) - set(left_vars["definedNames"])),
            "removedDefinitions": sorted(set(left_vars["definedNames"]) - set(right_vars["definedNames"])),
            "addedUndefinedReferences": sorted(set(right_vars["undefinedReferences"]) - set(left_vars["undefinedReferences"])),
            "removedUndefinedReferences": sorted(set(left_vars["undefinedReferences"]) - set(right_vars["undefinedReferences"])),
        },
        "requestUrls": {"added": sorted(right_urls - left_urls), "removed": sorted(left_urls - right_urls)},
        "branches": {"added": sorted(right_branch_labels - left_branch_labels), "removed": sorted(left_branch_labels - right_branch_labels)},
        "nodes": {"sharedIdCount": len(shared_ids), "addedIds": sorted(set(right.nodes) - set(left.nodes)), "removedIds": sorted(set(left.nodes) - set(right.nodes)), "changed": changed_nodes[:100]},
    }


def batch_analyze(folder: Path, pattern: str, recursive: bool, max_files: int) -> dict[str, Any]:
    iterator = folder.rglob(pattern) if recursive else folder.glob(pattern)
    workflow_paths = sorted(path for path in iterator if path.is_file())[:max_files]
    results = []
    failures = []
    kind_counter: Counter[str] = Counter()
    severity_counter: Counter[str] = Counter()
    for workflow_path in workflow_paths:
        try:
            analyzer = WorkflowAnalyzer(workflow_path)
            summary = analyzer.summary()
            findings = analyzer.audit()
            for finding in findings:
                kind_counter[finding["kind"]] += 1
                severity_counter[finding["severity"]] += 1
            results.append({"path": str(workflow_path), "name": summary["name"], "nodeCount": summary["nodeCount"], "edgeCount": summary["edgeCount"], "reachableNodeCount": summary["reachableNodeCount"], "questionNodeCount": summary["questionNodeCount"], "requestNodeCount": summary["requestNodeCount"], "findingCounts": {"error": sum(1 for item in findings if item["severity"] == "error"), "warning": sum(1 for item in findings if item["severity"] == "warning"), "info": sum(1 for item in findings if item["severity"] == "info")}, "topFindingKinds": [kind for kind, _ in Counter(item["kind"] for item in findings).most_common(5)]})
        except Exception as exc:  # noqa: BLE001
            failures.append({"path": str(workflow_path), "error": str(exc)})
    return {"folder": str(folder), "pattern": pattern, "recursive": recursive, "maxFiles": max_files, "discoveredFiles": len(workflow_paths), "analyzedFiles": len(results), "failedFiles": len(failures), "severityCounts": dict(severity_counter), "findingKindCounts": dict(kind_counter.most_common()), "workflows": results, "failures": failures}


def export_table(workflow_path: Path, output_path: Path | None = None, *, unsafe_output: bool = False) -> dict[str, Any]:
    if Workbook is None or Font is None or PatternFill is None:
        raise RuntimeError(
            "openpyxl is required for the export-table command. Install dependencies with `python3 -m pip install -r requirements.txt`."
        )

    analyzer = WorkflowAnalyzer(workflow_path)
    variables = analyzer.variables()
    summary = analyzer.summary()
    if not unsafe_output:
        variables = sanitize_payload(variables)
        summary = sanitize_payload(summary)
    output_path = output_path or workflow_path.with_suffix('.xlsx')

    wb = Workbook()
    ws = wb.active
    ws.title = 'Summary'
    summary_rows = [
        ('Metric', 'Value'),
        ('Workflow', summary.get('name')),
        ('Path', summary.get('path')),
        ('Solver', summary.get('solverType')),
        ('NLP', summary.get('nlpType')),
        ('Language', summary.get('language')),
        ('Nodes', summary.get('nodeCount')),
        ('Edges', summary.get('edgeCount')),
        ('Reachable nodes', summary.get('reachableNodeCount')),
        ('Defined variables', len(variables.get('definedNames', []))),
        ('Referenced variables', len(variables.get('referencedNames', []))),
        ('Undefined references', len(variables.get('undefinedReferences', []))),
        ('Unused definitions', len(variables.get('unusedDefinitions', []))),
    ]
    for row in summary_rows:
        ws.append(row)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill('solid', fgColor='D9EAF7')
    ws.freeze_panes = 'A2'
    ws.column_dimensions['A'].width = 28
    ws.column_dimensions['B'].width = 90

    def add_sheet(title: str, headers: list[str], rows: list[list[Any]]) -> None:
        sheet = wb.create_sheet(title)
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill('solid', fgColor='D9EAF7')
        for col in sheet.columns:
            max_len = 0
            for cell in col:
                if cell.value is not None:
                    max_len = max(max_len, len(str(cell.value)))
            sheet.column_dimensions[col[0].column_letter].width = min(max_len + 2, 60)

    add_sheet(
        'Definitions',
        ['branch', 'field', 'node_id', 'node_type', 'node_title', 'value'],
        [
            [
                branch_for(item.get('field', '')),
                item.get('field', ''),
                item.get('nodeId', ''),
                item.get('nodeType', ''),
                item.get('nodeTitle', ''),
                item.get('value', ''),
            ]
            for item in variables.get('definitions', [])
        ],
    )
    add_sheet(
        'References',
        ['branch', 'name', 'kind', 'source_kind', 'node_id', 'node_type', 'node_title', 'link_type'],
        [
            [
                branch_for(item.get('name', '')),
                item.get('name', ''),
                item.get('kind', ''),
                item.get('sourceKind', ''),
                item.get('nodeId', ''),
                item.get('nodeType', ''),
                item.get('nodeTitle', ''),
                item.get('linkType') or '',
            ]
            for item in variables.get('referenceLocations', [])
        ],
    )
    add_sheet(
        'Issues',
        ['kind', 'item'],
        ([['unused_definition', item] for item in variables.get('unusedDefinitions', [])]
         + [['undefined_reference', item] for item in variables.get('undefinedReferences', [])]
         + [['complex_expression', item] for item in variables.get('complexReferenceExpressions', [])]
         + [['builtin_reference', item] for item in variables.get('builtinReferences', [])]),
    )

    wb.save(output_path)
    return {
        'outputPath': str(output_path),
        'sheets': wb.sheetnames,
        'definitionCount': len(variables.get('definitions', [])),
        'referenceCount': len(variables.get('referenceLocations', [])),
    }

def format_text(command: str, payload: Any) -> str:
    if command == "summary":
        lines = [
            f"Workflow: {payload.get('name')}",
            f"Path: {payload.get('path')}",
            f"Solver: {payload.get('solverType')}",
            f"NLP: {payload.get('nlpType')}",
            f"Language: {payload.get('language')}",
            f"Nodes: {payload.get('nodeCount')}",
            f"Edges: {payload.get('edgeCount')}",
            f"Reachable nodes: {payload.get('reachableNodeCount')}",
            f"Roots: {', '.join(payload.get('roots', [])) or '-'}",
            "Type counts:",
        ]
        for node_type, count in sorted(payload.get("typeCounts", {}).items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"- {node_type}: {count}")
        if payload.get("roleCounts"):
            lines.append("Role counts:")
            for role, count in sorted(payload.get("roleCounts", {}).items(), key=lambda item: (-item[1], item[0])):
                lines.append(f"- {role}: {count}")
        if payload.get("requestUrls"):
            lines.append("Request URLs:")
            for url in payload["requestUrls"]:
                lines.append(f"- {url}")
        return "\n".join(lines)

    if command == "graph":
        return json.dumps(payload, ensure_ascii=False, indent=2)

    if command == "variables":
        lines = [
            f"Defined variables: {len(payload['definedNames'])}",
            f"Referenced variables: {len(payload['referencedNames'])}",
            f"Simple reference hits: {payload['referenceCount']}",
        ]
        if payload["builtinReferences"]:
            lines.append(f"Builtin references ignored: {', '.join(payload['builtinReferences'][:20])}")
        if payload["unusedDefinitions"]:
            lines.append("Unused definitions:")
            for item in payload["unusedDefinitions"]:
                lines.append(f"- {item}")
        if payload["undefinedReferences"]:
            lines.append("Undefined references:")
            for item in payload["undefinedReferences"]:
                lines.append(f"- {item}")
        if payload["complexReferenceExpressions"]:
            lines.append("Complex expressions skipped from undefined checks:")
            for item in payload["complexReferenceExpressions"][:20]:
                lines.append(f"- {item}")
        lines.append("Assignments:")
        for item in payload["definitions"][:200]:
            lines.append(f"- {item['field']} <= {item['value']} ({item['nodeType']} {item['nodeId']})")
        return "\n".join(lines)

    if command == "information-blocks":
        lines = [f"Information-bearing nodes: {len(payload)}"]
        for item in payload:
            lines.append(f"- {item['id']} [{item['type']}] {item['role']} :: {item['title']}")
            for message in item["messages"]:
                lines.append(f"  text: {message}")
        return "\n".join(lines)

    if command == "conditions":
        lines = [f"Condition nodes: {len(payload)}"]
        for item in payload:
            lines.append(f"- {item['id']} {item['title']} [{item.get('role', '')}]")
            for branch in item["branches"]:
                suffix = " default" if branch["isDefault"] else ""
                lines.append(f"  -> {branch['targetId']} {branch['targetTitle']} | {branch['comment'] or '-'}{suffix}")
                for condition in branch.get("conditions") or []:
                    lines.append(f"     condition: {condition.get('field')} {condition.get('operator')} {condition.get('value')}")
        return "\n".join(lines)

    if command == "branches":
        lines = [f"Root: {payload['rootId']} {payload['rootTitle']}"]
        for branch in payload["branches"]:
            label = branch["comment"] or branch["answerButton"] or ", ".join(branch["expectedIntents"]) or ", ".join(branch["keywords"]) or branch["linkType"]
            lines.append(f"- {label} -> {branch['effectiveTargetId']} {branch['effectiveTargetTitle']}")
        return "\n".join(lines)

    if command == "nlu-map":
        lines = [f"Question nodes with routing: {len(payload)}"]
        for item in payload:
            lines.append(f"- {item['id']} {item['title']} [{item.get('role', '')}]")
            for route in item["routes"]:
                lines.append(f"  [{route['kind']}] {route['comment'] or route['answerButton'] or '-'} -> {route['targetId']} {route['targetTitle']}")
                if route["expectedIntents"]:
                    lines.append(f"     intents: {', '.join(route['expectedIntents'])}")
                if route["keywords"]:
                    lines.append(f"     keywords: {', '.join(route['keywords'])}")
        return "\n".join(lines)

    if command == "requests":
        lines = [f"Request nodes: {len(payload)}"]
        for item in payload:
            lines.append(f"- {item['id']} {item['title']} [{item.get('role', '')}]")
            lines.append(f"  {item['method']} {item['url']}")
            for edge in item["outgoing"]:
                lines.append(f"  -> {edge['targetId']} {edge['targetTitle']} [{edge['linkType']}] {edge['comment'] or '-'}")
                for assignment in edge["assignments"]:
                    lines.append(f"     assign: {assignment.get('field')} <= {assignment.get('value')}")
        return "\n".join(lines)

    if command == "audit":
        grouped: dict[str, list[dict[str, Any]]] = {"error": [], "warning": [], "info": []}
        for finding in payload:
            grouped.setdefault(finding["severity"], []).append(finding)
        total = len(payload)
        lines = [f"Проверок: {total}"]
        for severity in ("error", "warning", "info"):
            items = grouped.get(severity) or []
            if not items:
                continue
            lines.append(f"{SEVERITY_LABELS.get(severity, severity)}: {len(items)}")
            for finding in items:
                prefix = f"- [{finding['kind']}]"
                message = format_audit_message(finding)
                lines.append(f"{prefix} {message}")
                if finding.get("nodeIds"):
                    lines.append(f"  Узлы: {', '.join(finding['nodeIds'][:10])}")
                if finding.get("variables"):
                    lines.append(f"  Переменные: {', '.join(finding['variables'][:10])}")
                if finding.get("examples"):
                    lines.append(f"  Примеры: {', '.join(str(item) for item in finding['examples'][:5])}")
        return "\n".join(lines)

    if command == "mermaid":
        return payload

    if command == "trace":
        lines = [f"Root: {payload['rootId']} {payload['rootTitle']}"]
        if not payload["match"]:
            lines.append("No matching branch found.")
            return "\n".join(lines)
        match = payload["match"]
        lines.append(f"Selected branch: {match['comment'] or match['answerButton'] or ', '.join(match['expectedIntents']) or ', '.join(match['keywords']) or match['linkType']}")
        lines.append(f"Target: {match['targetId']} {match['targetTitle']}")
        lines.append("Path:")
        for item in payload["path"]:
            lines.append(f"- {item['id']} [{item['type']}] {item['role']} :: {item['title']}")
        if payload["candidates"]:
            lines.append("Top candidates:")
            for candidate in payload["candidates"]:
                lines.append(f"- score {candidate['score']}: {candidate['comment'] or '-'} -> {candidate['targetId']} {candidate['targetTitle']}")
        return "\n".join(lines)

    if command == "diff":
        lines = [f"Left: {payload['left']['name']} ({payload['left']['path']})", f"Right: {payload['right']['name']} ({payload['right']['path']})", "Summary delta:"]
        for key, value in payload["summaryDelta"].items():
            lines.append(f"- {key}: {value:+d}")
        if payload["typeCountDelta"]:
            lines.append("Type count delta:")
            for key, value in payload["typeCountDelta"].items():
                lines.append(f"- {key}: {value:+d}")
        if payload["variables"]["addedDefinitions"] or payload["variables"]["removedDefinitions"]:
            lines.append("Variable definition changes:")
            for item in payload["variables"]["addedDefinitions"][:20]:
                lines.append(f"- added definition: {item}")
            for item in payload["variables"]["removedDefinitions"][:20]:
                lines.append(f"- removed definition: {item}")
        if payload["requestUrls"]["added"] or payload["requestUrls"]["removed"]:
            lines.append("Request URL changes:")
            for item in payload["requestUrls"]["added"][:20]:
                lines.append(f"- added URL: {item}")
            for item in payload["requestUrls"]["removed"][:20]:
                lines.append(f"- removed URL: {item}")
        if payload["branches"]["added"] or payload["branches"]["removed"]:
            lines.append("Branch label changes:")
            for item in payload["branches"]["added"][:20]:
                lines.append(f"- added branch: {item}")
            for item in payload["branches"]["removed"][:20]:
                lines.append(f"- removed branch: {item}")
        lines.append(f"Node id changes: +{len(payload['nodes']['addedIds'])} / -{len(payload['nodes']['removedIds'])} / ~{len(payload['nodes']['changed'])}")
        return "\n".join(lines)

    if command == "batch":
        lines = [f"Folder: {payload['folder']}", f"Pattern: {payload['pattern']}", f"Discovered files: {payload['discoveredFiles']}", f"Analyzed files: {payload['analyzedFiles']}", f"Failed files: {payload['failedFiles']}"]
        if payload["severityCounts"]:
            lines.append("Severity totals:")
            for key, value in payload["severityCounts"].items():
                lines.append(f"- {key}: {value}")
        if payload["findingKindCounts"]:
            lines.append("Top finding kinds:")
            for key, value in list(payload["findingKindCounts"].items())[:10]:
                lines.append(f"- {key}: {value}")
        lines.append("Workflows:")
        for item in payload["workflows"]:
            lines.append(f"- {item['name']} | nodes={item['nodeCount']} edges={item['edgeCount']} warnings={item['findingCounts']['warning']} infos={item['findingCounts']['info']}")
        return "\n".join(lines)

    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze Twin24 workflow JSON exports.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument("workflow", help="Path to workflow JSON")
        subparser.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
        subparser.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")

    summary = subparsers.add_parser("summary", help="Show workflow summary")
    add_common(summary)
    graph = subparsers.add_parser("graph", help="Export normalized graph")
    add_common(graph)
    variables = subparsers.add_parser("variables", help="List variables and assignments")
    add_common(variables)
    info_blocks = subparsers.add_parser("information-blocks", help="List information-bearing nodes")
    add_common(info_blocks)
    conditions = subparsers.add_parser("conditions", help="List condition nodes")
    add_common(conditions)
    branches = subparsers.add_parser("branches", help="List main branches from a root")
    add_common(branches)
    branches.add_argument("--root", help="Node id, marker, or label to use as branch root")
    nlu = subparsers.add_parser("nlu-map", help="List NLU routing points")
    add_common(nlu)
    requests = subparsers.add_parser("requests", help="List request nodes")
    add_common(requests)
    audit = subparsers.add_parser("audit", help="Run static audit checks")
    add_common(audit)
    mermaid = subparsers.add_parser("mermaid", help="Render Mermaid graph")
    add_common(mermaid)
    mermaid.add_argument("--root", help="Node id, marker, or label to use as graph root")
    mermaid.add_argument("--depth", type=int, default=4, help="Graph depth from root")
    mermaid.add_argument("--max-nodes", type=int, default=60, help="Node limit in rendered graph")
    trace = subparsers.add_parser("trace", help="Trace likely path for query or intent")
    add_common(trace)
    trace.add_argument("--root", help="Question node id, marker, or label to trace from")
    trace.add_argument("--query", help="User query text for heuristic matching")
    trace.add_argument("--intent", help="Intent id for direct matching")

    diff = subparsers.add_parser("diff", help="Compare two workflow JSON exports")
    diff.add_argument("left_workflow", help="Path to the baseline workflow JSON")
    diff.add_argument("right_workflow", help="Path to the changed workflow JSON")
    diff.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
    diff.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")

    batch = subparsers.add_parser("batch", help="Analyze a folder of workflow JSON exports")
    batch.add_argument("folder", help="Folder with workflow JSON files")
    batch.add_argument("--pattern", default="*.json", help="Glob pattern for workflow files")
    batch.add_argument("--recursive", action="store_true", help="Search subfolders recursively")
    batch.add_argument("--max-files", type=int, default=50, help="Maximum number of workflow files to analyze")
    batch.add_argument("--output", choices=("text", "json"), default="text", help="Output format")
    batch.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking output")

    export_table = subparsers.add_parser("export-table", help="Export workflow data to a filterable Excel workbook")
    export_table.add_argument("workflow", help="Path to workflow JSON")
    export_table.add_argument("--output", dest="output_path", help="Path to the .xlsx file to create")
    export_table.add_argument("--output-format", choices=("text", "json"), default="text", help="Output format")
    export_table.add_argument("--unsafe-output", action="store_true", help="Disable redaction of sensitive-looking workbook values")

    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "diff":
        payload = diff_workflows(Path(args.left_workflow), Path(args.right_workflow))
    elif args.command == "batch":
        payload = batch_analyze(Path(args.folder), args.pattern, args.recursive, args.max_files)
    elif args.command == "export-table":
        payload = export_table(Path(args.workflow), Path(args.output_path) if args.output_path else None, unsafe_output=getattr(args, "unsafe_output", False))
    else:
        analyzer = WorkflowAnalyzer(Path(args.workflow))
        if args.command == "summary":
            payload = analyzer.summary()
        elif args.command == "graph":
            payload = analyzer.graph_export()
        elif args.command == "variables":
            payload = analyzer.variables()
        elif args.command == "information-blocks":
            payload = analyzer.information_blocks()
        elif args.command == "conditions":
            payload = analyzer.conditions()
        elif args.command == "branches":
            payload = analyzer.branches(root=args.root)
        elif args.command == "nlu-map":
            payload = analyzer.nlu_map()
        elif args.command == "requests":
            payload = analyzer.requests()
        elif args.command == "audit":
            payload = analyzer.audit()
        elif args.command == "mermaid":
            payload = analyzer.mermaid(root=args.root, depth=args.depth, max_nodes=args.max_nodes)
        elif args.command == "trace":
            payload = analyzer.trace(query=args.query, intent=args.intent, root=args.root)
        else:
            parser.error(f"Unknown command {args.command}")
            return 2

    unsafe_output = getattr(args, "unsafe_output", False)
    safe_payload = payload if unsafe_output else sanitize_payload(payload)

    if args.command == "export-table":
        if getattr(args, 'output_format', 'text') == 'json':
            print(json.dumps(safe_payload, ensure_ascii=False, indent=2))
        else:
            print(format_text(args.command, safe_payload))
    elif args.output == "json":
        if isinstance(safe_payload, str):
            print(json.dumps({"content": safe_payload}, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(safe_payload, ensure_ascii=False, indent=2))
    else:
        print(format_text(args.command, safe_payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
