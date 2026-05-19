#!/usr/bin/env python3
import xml.etree.ElementTree as ET

def mxcell(prnt, tag="mxCell", **attrs):
    """Create element avoiding Python keyword conflicts."""
    el = ET.SubElement(prnt, tag)
    for k, v in attrs.items():
        el.set(k, str(v))
    return el

def geometry(parent, **attrs):
    el = ET.SubElement(parent, "mxGeometry")
    for k, v in attrs.items():
        el.set(k, str(v))
    return el

node_types = [
    ("EntryNode", "Вход", "#d4e6f1", "#2980b9"),
    ("InformationNode", "Информация", "#d5f5e3", "#27ae60"),
    ("QuestionNode", "Вопрос", "#fdebd0", "#e67e22"),
    ("ConditionNode", "Условие", "#fadbd8", "#c0392b"),
    ("StatementNode", "Выражение", "#ebdef0", "#8e44ad"),
    ("RequestNode", "Запрос к серверу", "#d6eaf8", "#3498db"),
    ("CommitResultNode", "Результат", "#f9e79f", "#f1c40f"),
    ("CommitCustomResultNode", "Кастомный результат", "#f5cba7", "#e67e22"),
    ("PortalNode", "Телепорт", "#d5dbdb", "#7f8c8d"),
    ("EmptyNode", "Пустой", "#f2f3f4", "#bdc3c7"),
    ("IterativeNode", "Итерация", "#e8daef", "#9b59b6"),
    ("RandomNode", "Случайный выбор", "#fae5d3", "#d35400"),
    ("HelpResultNode", "Помощь", "#aed6f1", "#2e86c1"),
    ("BotSwitchingResultNode", "Смена бота", "#abebc6", "#1e8449"),
]

counts = {
    "EntryNode": 1, "InformationNode": 180, "QuestionNode": 86,
    "ConditionNode": 78, "StatementNode": 18, "RequestNode": 17,
    "CommitResultNode": 98, "CommitCustomResultNode": 17, "PortalNode": 225,
    "EmptyNode": 59, "IterativeNode": 7, "RandomNode": 1,
    "HelpResultNode": 1, "BotSwitchingResultNode": 1,
}

mxfile = ET.Element("mxfile", host="app.diagrams.net", agent="TWIN_AUDIT")
diagram = ET.SubElement(mxfile, "diagram", name="Workflow Architecture")

graph = ET.SubElement(diagram, "mxGraphModel",
    dx="1422", dy="794", grid="1", gridSize="10",
    guides="1", tooltips="1", connect="1",
    arrows="1", fold="1", page="1", pageScale="1",
    pageWidth="1169", pageHeight="827", math="0", shadow="0")

root = ET.SubElement(graph, "root")
mxcell(root, id="0")
mxcell(root, id="1", parent="0")

cid = [2]  # mutable counter

def nid():
    v = str(cid[0])
    cid[0] += 1
    return v

# Title
c = mxcell(root, id=nid(),
    value="<b>МАКЕТ ПОДРУЖКА 8</b><br>Архитектура workflow<br>789 узлов, 1133 связи",
    style="text;html=1;strokeColor=none;fillColor=none;align=center;fontSize=20;fontStyle=1;",
    vertex="1", parent="1")
geometry(c, x="40", y="20", width="500", height="60")

# Legend - 2 columns x 7 rows
x_start = 40
y_start = 120
col_w = 300
row_h = 40

for i, (ttype, label, fill, stroke) in enumerate(node_types):
    col = i // 7
    row = i % 7
    x = x_start + col * col_w
    y = y_start + row * row_h
    c = mxcell(root, id=nid(),
        value=f"<b>{label}</b>  <i>({ttype})</i>  \u2014  {counts[ttype]} узлов",
        style=f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};fontSize=11;",
        vertex="1", parent="1")
    geometry(c, x=str(x), y=str(y), width="280", height="30")

# Flow diagram
flow_y = y_start + 7 * row_h + 40
flow_items = [
    ("start", "Старт\n(EntryNode)", "#d4e6f1", "#2980b9"),
    ("info", "Информация\n(InformationNode)", "#d5f5e3", "#27ae60"),
    ("question", "Вопрос\n(QuestionNode)", "#fdebd0", "#e67e22"),
    ("condition", "Условие\n(ConditionNode)", "#fadbd8", "#c0392b"),
    ("request", "Запрос\n(RequestNode)", "#d6eaf8", "#3498db"),
    ("statement", "Выражение\n(StatementNode)", "#ebdef0", "#8e44ad"),
    ("portal", "Телепорт\n(PortalNode)", "#d5dbdb", "#7f8c8d"),
    ("result", "Результат\n(CommitResultNode)", "#f9e79f", "#f1c40f"),
    ("empty", "Пустой\n(EmptyNode)", "#f2f3f4", "#bdc3c7"),
    ("iterate", "Итерация\n(IterativeNode)", "#e8daef", "#9b59b6"),
]

center_x = 650
box_w = 130
box_h = 60
gap_x = 20
total_w = len(flow_items) * box_w + (len(flow_items) - 1) * gap_x
start_x = center_x - total_w // 2

flow_ids = []
for fid, label, fill, stroke in flow_items:
    n = nid()
    flow_ids.append(n)
    x = start_x + len(flow_ids) * (box_w + gap_x) - (box_w + gap_x)
    style = (f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};"
             f"strokeColor={stroke};fontSize=10;align=center;verticalAlign=middle;")
    c = mxcell(root, id=n, value=label, style=style, vertex="1", parent="1")
    geometry(c, x=str(x), y=str(flow_y), width=str(box_w), height=str(box_h))

# Arrows
for i in range(len(flow_ids) - 1):
    style = ("edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;"
             "jettySize=auto;html=1;endArrow=blockThin;endFill=1;strokeWidth=1;")
    c = mxcell(root, id=nid(), value="", style=style,
               edge="1", parent="1", source=flow_ids[i], target=flow_ids[i + 1])
    geometry(c, relative="1")

# Description
desc_y = flow_y + box_h + 40
c = mxcell(root, id=nid(),
    value=("Workflow pipeline (МАКЕТ ПОДРУЖКА 8):\n"
           "Старт \u2192 последовательность узлов с ветвлениями (Условия), телепортами, "
           "запросами к серверу,\n"
           "диалоговыми узлами (Вопросы и Информация), выражениями для BPL-логики, "
           "итерациями по массивам,\n"
           "и фиксацией результатов (CommitResultNode).\n\n"
           "789 узлов: 225 PortalNode, 180 InformationNode, 98 CommitResultNode, "
           "86 QuestionNode, 78 ConditionNode,\n"
           "59 EmptyNode, 18 StatementNode, 17 RequestNode, 17 CommitCustomResultNode, "
           "7 IterativeNode, 1 RandomNode"),
    style="text;html=1;strokeColor=none;fillColor=none;align=center;fontSize=12;whiteSpace=wrap;",
    vertex="1", parent="1")
geometry(c, x="40", y=str(desc_y), width="900", height="120")

# Write file
output_path = "/tmp/opencode-run-twin_audit/project/workflow_architecture.drawio"
tree = ET.ElementTree(mxfile)
tree.write(output_path, xml_declaration=True, encoding="UTF-8")

with open(output_path, "r") as f:
    content = f.read()
content = content.replace("<?xml version='1.0' encoding='UTF-8'?>",
                         '<?xml version="1.0" encoding="UTF-8"?>')
with open(output_path, "w") as f:
    f.write(content)
print(f"Written: {output_path}")
print(f"Size: {len(content)} bytes")
