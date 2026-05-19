#!/usr/bin/env python3
"""
extract_candidates.py — обходит граф воркфлоу Twin24,
строит иерархическое дерево вопросов→веток→подвопросов.

Usage:
    python3 scripts/extract_candidates.py [workflow.json] [output.json]
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SCENARIO_TYPES = ('QuestionNode', 'InformationNode')
TECH_TYPES = (
    'PortalNode', 'CommitResultNode', 'ConditionNode', 'EmptyNode',
    'RequestNode', 'StatementNode', 'IterativeNode', 'RandomNode',
    'CommitCustomResultNode', 'HelpResultNode', 'BotSwitchingResultNode',
)


def get_type(n):
    return n['type'].rsplit('\\', 1)[-1]


def get_links(n):
    for link in (n.get('properties', {}).get('links') or []):
        lp = link.get('properties', {})
        yield {
            'target_id': lp.get('id', {}).get('properties', {}).get('value', ''),
            'comment': lp.get('comment', ''),
        }


def build_reverse_links(nodes):
    reverse = defaultdict(list)
    for src_id, node in nodes.items():
        for link in get_links(node):
            if link['target_id']:
                reverse[link['target_id']].append((src_id, clean(link['comment'])))
    return reverse


def get_intro(n, maxlen=500):
    msg = n.get('properties', {}).get('introductionMessage', [])
    if isinstance(msg, list) and msg:
        texts = []
        for part in msg:
            if isinstance(part, str):
                texts.append(part)
            elif isinstance(part, dict):
                texts.append(f'{{{part.get("properties", {}).get("name", "?")}}}')
        return ''.join(texts)[:maxlen]
    return ''


def get_prompter(n):
    msg = n.get('properties', {}).get('prompterMessage', '')
    if isinstance(msg, list):
        return ''.join(p for p in msg if isinstance(p, str))
    return str(msg) if msg else ''


EMOJI_PATTERN = re.compile(
    '['
    '\U0001F600-\U0001F64F'
    '\U0001F300-\U0001F5FF'
    '\U0001F680-\U0001F6FF'
    '\U0001F1E0-\U0001F1FF'
    '\U00002702-\U000027B0'
    '\U000024C2-\U0001F251'
    '\U0000200D'
    '\U0000FE0F'
    '\U00002060'
    '\U0000FFF0-\U0000FFFF'
    '\U00002139'
    '\U0000231A-\U000023F3'
    '\U00002500-\U000025FE'
    '\U00002934-\U00002935'
    '\U0000203C'
    ']'
)

BB_PATTERN = re.compile(r'\[\{/?[a-z_]+/?\}\]')
BRACKET_CHOICE = re.compile(r'^\[Выбор:\s*(.+)\]$')


def clean(text):
    if not text:
        return ''
    text = EMOJI_PATTERN.sub('', text)
    text = BB_PATTERN.sub('', text)
    text = text.replace('[]', '')
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    choices = BRACKET_CHOICE.findall(text)
    if choices:
        parts = [c.strip() for c in choices[0].split(',') if c.strip()]
        text = ' / '.join(parts)
    return text


def is_meaningful_comment(text):
    if not text:
        return False
    return text not in {'***', '[]'}


def collect_upstream_conditions(nodes, reverse_links, start_id, max_depth=8):
    conditions = []
    for _src_id, comment in reverse_links.get(start_id, []):
        if is_meaningful_comment(comment):
            conditions.append(comment)

    deduped = []
    seen = set()
    for cond in conditions:
        if cond and cond not in seen:
            seen.add(cond)
            deduped.append(cond)
    return deduped


VARIABLE_ONLY = re.compile(r'^\{[a-z_]+\}$')


def is_trivial(text):
    if not text:
        return True
    if VARIABLE_ONLY.match(text.strip()):
        return True
    t = text.strip().strip('.,!?… ')
    return len(t) <= 1


def walk_to_terminal(nodes, node_id, visited=None, depth=0, max_depth=15):
    if visited is None:
        visited = set()
    if node_id in visited or depth >= max_depth:
        return None
    visited.add(node_id)

    node = nodes.get(node_id)
    if not node:
        return None

    t = get_type(node)

    if t in SCENARIO_TYPES:
        return node_id, t

    if t in TECH_TYPES or t == 'EntryNode':
        for link in get_links(node):
            r = walk_to_terminal(nodes, link['target_id'], visited, depth + 1, max_depth)
            if r:
                return r

    return None


def extract_question_text(n, nodes):
    raw = get_intro(n, 300)
    text = clean(raw)
    if text and not is_trivial(text):
        return text

    prompter = get_prompter(n)
    text = clean(prompter)
    if text and not is_trivial(text):
        return text

    links = list(get_links(n))
    meaningful = [l['comment'] for l in links if l['comment'] and l['comment'] != '***']
    if meaningful:
        return ' / '.join(meaningful[:5])

    for link in links:
        target = link['target_id']
        tn = nodes.get(target)
        if tn:
            tt = tn.get('type', '').rsplit('\\', 1)[-1]
            if tt == 'InformationNode':
                msg = tn.get('properties', {}).get('introductionMessage', [])
                sample = ''.join(p for p in msg if isinstance(p, str))[:80]
                sample = clean(sample)
                if sample and not is_trivial(sample):
                    return sample[:50]

    return None


def extract_branches(nodes, reverse_links, node_id, depth=0, visited=None, max_depth=3):
    if visited is None:
        visited = set()
    if depth >= max_depth or node_id in visited:
        return []

    visited.add(node_id)
    node = nodes.get(node_id)
    if not node or get_type(node) != 'QuestionNode':
        return []

    source_context_conditions = collect_upstream_conditions(nodes, reverse_links, node_id)

    branches = []
    for link in get_links(node):
        result = walk_to_terminal(nodes, link['target_id'])
        if not result:
            branches.append({
                'condition': link['comment'],
                'answer': None,
                'follow_up': None,
                'type': None,
            })
            continue

        sc_id, sc_t = result
        sc_node = nodes[sc_id]

        if sc_t == 'InformationNode':
            branches.append({
                'condition': link['comment'],
                'answer': clean(get_intro(sc_node, 500)) or None,
                'follow_up': None,
                'terminal_id': sc_id,
                'terminal_type': sc_t,
                'source_context_conditions': source_context_conditions,
                'type': None,
            })

        elif sc_t == 'QuestionNode':
            follow_q = extract_question_text(sc_node, nodes)
            if not follow_q:
                branches.append({
                    'condition': link['comment'],
                    'answer': None,
                    'follow_up': None,
                    'type': None,
                })
                continue
            follow_up_branches = extract_branches(
                nodes, reverse_links, sc_id, depth + 1, visited, max_depth
            )
            branches.append({
                'condition': link['comment'],
                'answer': clean(get_intro(sc_node, 300)) or follow_q,
                'follow_up': {
                    'question': follow_q,
                    'branches': follow_up_branches,
                } if follow_up_branches else None,
                'terminal_id': sc_id,
                'terminal_type': sc_t,
                'source_context_conditions': source_context_conditions,
                'type': None,
            })

    return branches


def extract_candidates(workflow_path):
    with open(workflow_path, encoding='utf-8') as f:
        data = json.load(f)

    nodes = data.get('nodes', {})
    reverse_links = build_reverse_links(nodes)
    candidates = []

    for nid, n in nodes.items():
        if get_type(n) != 'QuestionNode':
            continue

        question = extract_question_text(n, nodes)
        if not question:
            continue

        branches = extract_branches(nodes, reverse_links, nid, depth=0, visited=set(), max_depth=3)
        if not branches:
            continue

        # Router node: нет intro/prompter, вопрос склеен из link.comment
        # Генерируем осмысленный вопрос вместо конкатенации лейблов
        if is_trivial(clean(get_intro(n, 300))) and is_trivial(clean(get_prompter(n))) and len(branches) >= 3:
            question = "Уточните:"

        candidates.append({
            'question_id': nid,
            'question': question,
            'branches': branches,
        })

    return candidates


if __name__ == '__main__':
    default_input = Path(__file__).resolve().parent.parent / 'json' / 'SAVE-МАКЕТ_ПОДРУЖКА 8 -1775146094646.json'
    default_output = Path(__file__).resolve().parent.parent / 'scenario_candidates.json'

    workflow_path = sys.argv[1] if len(sys.argv) > 1 else str(default_input)
    output_path = sys.argv[2] if len(sys.argv) > 2 else str(default_output)

    candidates = extract_candidates(workflow_path)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(candidates, f, ensure_ascii=False, indent=2)

    total_branches = sum(len(c['branches']) for c in candidates)
    total_followups = sum(
        1 for c in candidates
        for b in c['branches']
        if b.get('follow_up')
    )
    print(f'Извлечено {len(candidates)} вопросов, {total_branches} веток, {total_followups} подвопросов')
    print(f'Сохранено в {output_path}')
