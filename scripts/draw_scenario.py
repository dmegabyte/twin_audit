#!/usr/bin/env python3
"""Draw a readable draw.io tree from scenario_candidates.json.

Usage:
    python3 scripts/draw_scenario.py [candidates.json] [output.drawio]
"""

import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

CLUSTER_W = 1100
CLUSTER_GAP_X = 160
CLUSTER_GAP_Y = 120
MARGIN_X = 60
MARGIN_Y = 80
COLUMNS = 2

ENTRY_PAD_X = 20
ENTRY_PAD_Y = 20
ENTRY_GAP_Y = 110

QUESTION_GAP_Y = 42
ROW_GAP_Y = 60
BRANCH_GAP_X = 40
FOLLOW_UP_GAP_Y = 60

QUESTION_MIN_W = 180
QUESTION_MAX_W = 260
ANSWER_MIN_W = 150
ANSWER_MAX_W = 240

QUESTION_STYLE = (
    'shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;'
    'fillColor=#E8F5E9;strokeColor=#388E3C;fontColor=#1B5E20;'
    'fontSize=11;spacing=2;arcSize=6;'
)
SUBQUESTION_STYLE = (
    'shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;'
    'fillColor=#FFF3E0;strokeColor=#E65100;fontColor=#BF360C;'
    'fontSize=10;spacing=2;arcSize=6;'
)
ANSWER_STYLE = (
    'rounded=1;whiteSpace=wrap;html=1;fillColor=#E3F2FD;'
    'strokeColor=#1565C0;fontColor=#0D47A1;fontSize=9;spacing=2;arcSize=6;'
)
SUBANSWER_STYLE = (
    'rounded=1;whiteSpace=wrap;html=1;fillColor=#F3E5F5;'
    'strokeColor=#7B1FA2;fontColor=#4A148C;fontSize=8;spacing=2;arcSize=6;'
)
PRIMARY_EDGE_STYLE = (
    'fontSize=8;spacing=2;strokeColor=#388E3C;'
    'edgeStyle=orthogonalEdgeStyle;orthogonalLoop=1;jettySize=20;rounded=0;'
    'exitPerimeter=1;entryPerimeter=1;exitX=0.5;exitY=1;entryX=0.5;entryY=0;'
)
SECONDARY_EDGE_STYLE = (
    'fontSize=8;spacing=2;strokeColor=#E65100;'
    'edgeStyle=orthogonalEdgeStyle;orthogonalLoop=1;jettySize=20;rounded=0;'
    'exitPerimeter=1;entryPerimeter=1;exitX=0.5;exitY=1;entryX=0.5;entryY=0;'
)

Q_STYLE = (
    'shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;'
    'fillColor=#E8F5E9;strokeColor=#388E3C;fontColor=#1B5E20;'
    'fontSize=11;spacing=2;arcSize=6;'
)
Q2_STYLE = (
    'shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;'
    'fillColor=#FFF3E0;strokeColor=#E65100;fontColor=#BF360C;'
    'fontSize=10;spacing=2;arcSize=6;'
)
A_STYLE = (
    'rounded=1;whiteSpace=wrap;html=1;fillColor=#E3F2FD;'
    'strokeColor=#1565C0;fontColor=#0D47A1;fontSize=9;spacing=2;arcSize=6;'
)
A2_STYLE = (
    'rounded=1;whiteSpace=wrap;html=1;fillColor=#F3E5F5;'
    'strokeColor=#7B1FA2;fontColor=#4A148C;fontSize=8;spacing=2;arcSize=6;'
)
E1_STYLE = 'fontSize=8;spacing=2;strokeColor=#388E3C;'
E2_STYLE = 'fontSize=8;spacing=2;strokeColor=#E65100;'


class Counter:
    def __init__(self, prefix='x'):
        self.i = 0
        self.prefix = prefix

    def next(self, suffix=''):
        self.i += 1
        return f'{self.prefix}{self.i}{suffix}'


def clean_text(text):
    if not text:
        return ''
    text = text.replace('{block_id}', '')
    text = re.sub(r'\[(?:/?(?:i|u|b|em|strong|s))\]', '', text)
    text = re.sub(r'\[(?:Выбор|Уточнение):[^\]]*\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def auto_width(text, min_w, max_w):
    text = clean_text(text)
    if not text:
        return min_w
    guess = 120 + len(text) // 2
    return max(min_w, min(max_w, guess))


def auto_height(text, base_w, line_h=14, pad=12):
    text = clean_text(text)
    if not text:
        return 46
    cpl = max(1, base_w // 7)
    lines = max(1, (len(text) + cpl - 1) // cpl)
    return max(46, pad + lines * line_h)


def question_width(text, available_w):
    return min(available_w, auto_width(text, QUESTION_MIN_W, QUESTION_MAX_W))


def answer_width(text, available_w):
    return min(available_w, auto_width(text, ANSWER_MIN_W, ANSWER_MAX_W))


def question_style(depth):
    return QUESTION_STYLE if depth == 0 else SUBQUESTION_STYLE


def answer_style(depth):
    return ANSWER_STYLE if depth == 0 else SUBANSWER_STYLE


def edge_style(depth):
    return PRIMARY_EDGE_STYLE if depth == 0 else SECONDARY_EDGE_STYLE


def branch_text(branch):
    text = branch.get('answer') or branch.get('condition') or ''
    return clean_text(text) or '(пусто)'


def measure_branch(branch, available_w):
    ans_text = branch_text(branch)
    ans_w = answer_width(ans_text, available_w)
    ans_h = auto_height(ans_text, ans_w, line_h=13, pad=10)

    follow_up = branch.get('follow_up')
    follow_measure = None
    if follow_up and follow_up.get('branches'):
        follow_measure = measure_question(follow_up, available_w)

    branch_w = ans_w
    branch_h = ans_h
    if follow_measure:
        branch_w = max(branch_w, follow_measure['width'])
        branch_h += FOLLOW_UP_GAP_Y + follow_measure['height']

    return {
        'condition': clean_text(branch.get('condition', '')),
        'answer': ans_text,
        'answer_w': ans_w,
        'answer_h': ans_h,
        'follow_up': follow_measure,
        'width': branch_w,
        'height': branch_h,
    }


def pack_rows(branches, available_w):
    rows = []
    current = []
    current_w = 0
    current_h = 0

    for branch in branches:
        bw = branch['width']
        bh = branch['height']

        if current and current_w + BRANCH_GAP_X + bw > available_w:
            rows.append({'branches': current, 'width': current_w, 'height': current_h})
            current = []
            current_w = 0
            current_h = 0

        if current:
            current_w += BRANCH_GAP_X + bw
        else:
            current_w = bw
        current.append(branch)
        current_h = max(current_h, bh)

    if current:
        rows.append({'branches': current, 'width': current_w, 'height': current_h})

    return rows


def measure_question(node, available_w):
    q_text = clean_text(node.get('question', '')) or '(выбор)'
    q_w = question_width(q_text, available_w)
    q_h = auto_height(q_text, q_w, line_h=14, pad=12)

    branches = [
        measure_branch(branch, available_w)
        for branch in node.get('branches', [])
        if branch.get('type') == 'scenario'
    ]
    rows = pack_rows(branches, available_w) if branches else []
    content_w = max([q_w] + [row['width'] for row in rows]) if rows else q_w
    content_h = q_h
    if rows:
        content_h += QUESTION_GAP_Y
        content_h += sum(row['height'] for row in rows)
        content_h += ROW_GAP_Y * (len(rows) - 1)

    return {
        'question': q_text,
        'q_w': q_w,
        'q_h': q_h,
        'branches': branches,
        'rows': rows,
        'width': content_w,
        'height': content_h,
    }


def add_cell(cells, cell_id, value, style, x, y, w, h):
    cells.append({
        'id': cell_id,
        'val': escape(value),
        'style': style,
        'x': x,
        'y': y,
        'w': w,
        'h': h,
    })


def layout_question(cnt, measure, left, top, width, cells, edges, depth=0):
    block_left = left + max(0, (width - measure['width']) / 2)
    q_x = block_left + (measure['width'] - measure['q_w']) / 2
    q_y = top

    q_cell = cnt.next('_q')
    add_cell(
        cells,
        q_cell,
        measure['question'],
        question_style(depth),
        q_x,
        q_y,
        measure['q_w'],
        measure['q_h'],
    )

    cursor_y = q_y + measure['q_h'] + (QUESTION_GAP_Y if measure['rows'] else 0)
    for row in measure['rows']:
        row_x = block_left + (measure['width'] - row['width']) / 2
        branch_x = row_x
        row_bottom = cursor_y + row['height']
        follow_route_y = row_bottom + 20

        for branch in row['branches']:
            ans_x = branch_x + (branch['width'] - branch['answer_w']) / 2
            ans_y = cursor_y
            ans_center_x = ans_x + branch['answer_w'] / 2

            a_cell = cnt.next('_a')
            add_cell(
                cells,
                a_cell,
                branch['answer'],
                answer_style(depth),
                ans_x,
                ans_y,
                branch['answer_w'],
                branch['answer_h'],
            )
            edges.append({
                'id': cnt.next('_e'),
                'val': branch['condition'],
                'style': edge_style(depth),
                'src': q_cell,
                'tgt': a_cell,
            })

            if branch['follow_up']:
                follow = branch['follow_up']
                follow_left = branch_x + (branch['width'] - follow['width']) / 2
                follow_top = ans_y + branch['answer_h'] + FOLLOW_UP_GAP_Y
                follow_center_x = follow_left + follow['width'] / 2
                follow_edge = {
                    'id': cnt.next('_e'),
                    'val': '',
                    'style': SECONDARY_EDGE_STYLE,
                    'src': a_cell,
                    'tgt': None,
                    'points': [
                        {'x': ans_center_x, 'y': follow_route_y},
                        {'x': follow_center_x, 'y': follow_route_y},
                    ],
                }
                edges.append(follow_edge)
                follow_edge_idx = len(edges) - 1
                nested_q_cell = layout_question(
                    cnt,
                    follow,
                    follow_left,
                    follow_top,
                    follow['width'],
                    cells,
                    edges,
                    depth + 1,
                )
                edges[follow_edge_idx]['tgt'] = nested_q_cell

            branch_x += branch['width'] + BRANCH_GAP_X

        cursor_y += row['height'] + ROW_GAP_Y

    return q_cell


TOPIC_LABELS = {
    'orders': 'Заказы',
    'delivery': 'Доставка и статус',
    'returns': 'Возврат денег',
    'complaints': 'Претензии и качество',
    'profile': 'Профиль и контакты',
    'cards': 'Карты и сертификаты',
    'promotions': 'Акции и скидки',
    'tech_support': 'Техподдержка',
    'cooperation': 'Сотрудничество',
    'other': 'Прочее',
}


def page_id_for(topic):
    return f'page_{topic.replace("-", "_")}'


def build_diagram(candidates, filename):
    topics = {}
    for entry in candidates:
        t = entry.get('topic', 'other')
        topics.setdefault(t, []).append(entry)

    sorted_topics = sorted(
        topics.items(),
        key=lambda x: ('other' if x[0] == 'other' else '', x[0]),
    )

    mxfile = ET.Element('mxfile', {
        'host': 'Electron',
        'modified': '2026-05-19T15:00:00.000Z',
        'agent': 'TWIN_AUDIT Scenario Tree',
    })

    for topic, entries in sorted_topics:
        cells = []
        edges = []
        cnt = Counter(topic[:4])

        entry_w = CLUSTER_W - 2 * ENTRY_PAD_X
        measured = []
        for entry in entries:
            measure = measure_question(entry, entry_w)
            measured.append({
                'entry': entry,
                'measure': measure,
                'height': measure['height'] + 2 * ENTRY_PAD_Y,
            })

        page_w = MARGIN_X * 2 + COLUMNS * CLUSTER_W + (COLUMNS - 1) * CLUSTER_GAP_X

        row_heights = []
        row_items = []
        for i in range(0, len(measured), COLUMNS):
            row = measured[i:i + COLUMNS]
            row_items.append(row)
            row_heights.append(max(item['height'] for item in row))

        cursor_y = MARGIN_Y
        for row_index, row in enumerate(row_items):
            row_h = row_heights[row_index]
            for col, item in enumerate(row):
                slot_x = MARGIN_X + col * (CLUSTER_W + CLUSTER_GAP_X)
                slot_y = cursor_y
                layout_question(
                    cnt,
                    item['measure'],
                    slot_x + ENTRY_PAD_X,
                    slot_y + ENTRY_PAD_Y,
                    entry_w,
                    cells,
                    edges,
                    0,
                )
            cursor_y += row_h + ENTRY_GAP_Y

        page_h = cursor_y - ENTRY_GAP_Y + MARGIN_Y if row_items else MARGIN_Y * 2 + 120

        diag = ET.SubElement(mxfile, 'diagram', {
            'name': TOPIC_LABELS.get(topic, topic),
            'id': page_id_for(topic),
        })
        graph = ET.SubElement(diag, 'mxGraphModel', {
            'dx': '0', 'dy': '0', 'grid': '1', 'gridSize': '10',
            'pageWidth': str(page_w),
            'pageHeight': str(page_h),
        })
        root = ET.SubElement(graph, 'root')
        ET.SubElement(root, 'mxCell', {'id': '0'})
        ET.SubElement(root, 'mxCell', {'id': '1', 'parent': '0'})

        for c in cells:
            el = ET.SubElement(root, 'mxCell', {
                'id': c['id'], 'value': c['val'], 'style': c['style'],
                'vertex': '1', 'parent': '1',
            })
            el.append(ET.Element('mxGeometry', {
                'x': str(c['x']), 'y': str(c['y']),
                'width': str(c['w']), 'height': str(c['h']),
                'as': 'geometry',
            }))

        for e in edges:
            el = ET.SubElement(root, 'mxCell', {
                'id': e['id'], 'value': e['val'], 'style': e['style'],
                'edge': '1', 'parent': '1', 'source': e['src'],
            })
            if e.get('tgt'):
                el.set('target', e['tgt'])
            geom = ET.Element('mxGeometry', {'relative': '1', 'as': 'geometry'})
            if e.get('points'):
                pts = ET.SubElement(geom, 'Array', {'as': 'points'})
                for pt in e['points']:
                    ET.SubElement(pts, 'mxPoint', {'x': str(pt['x']), 'y': str(pt['y'])})
            el.append(geom)

        print(f'  [{TOPIC_LABELS.get(topic, topic)}] '
              f'{len(entries)} вопросов, {len(cells)} блоков, {len(edges)} связей')

    ET.indent(mxfile, space='  ')
    tree = ET.tostring(mxfile, encoding='unicode', short_empty_elements=True)
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(tree)

    print(f'\nСохранено в {filename}')


if __name__ == '__main__':
    default_input = Path(__file__).resolve().parent.parent / 'scenario_candidates.json'
    default_output = Path(__file__).resolve().parent.parent / 'scenario_flow.drawio'
    input_path = sys.argv[1] if len(sys.argv) > 1 else str(default_input)
    output_path = sys.argv[2] if len(sys.argv) > 2 else str(default_output)

    with open(input_path, encoding='utf-8') as f:
        build_diagram(json.load(f), output_path)
