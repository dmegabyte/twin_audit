#!/usr/bin/env python3
"""
classify_branches.py — классифицирует ветки scenario_candidates.json
как "scenario" или "technical" на основе стоп-листа.
Работает рекурсивно для вложенных follow_up подвопросов.

Usage:
    python3 scripts/classify_branches.py [candidates.json]
"""

import json
import sys
from pathlib import Path

TECHNICAL_CONDITIONS = {
    '', 'Нет (***)', 'Изображение ***', 'Изображение (***)',
    'Главное меню', 'Меню', 'главное меню',
    'Назад',
    'По умолчанию',
    'Продолжить',
    'Пропуск',
    'Отправить',
    'Отменить', 'Отмена',
    'Нет/Отказ', 'Нет/отказ',
    'Добавить изображение',
    'Дополнить информацию',
    'Передать заявку', 'Передать обращение',
    'Любое намерение/Не распознано',
}

TECHNICAL_ANSWER_PREFIXES = (
    'Любое намерение/Не распознано',
    'Что-то пошло не так',
    'Выберите',
    'Проверьте',
    'Блок',
    'Главное меню',
    'Меню',
    'Назад',
    'Отправить',
    'Отменить',
    'Отмена',
    'Пропуск',
    'Передать заявку',
    'Передать обращение',
)


def looks_technical_answer(answer):
    if not answer:
        return True
    text = ' '.join(str(answer).split()).strip()
    if any(text.startswith(prefix) for prefix in TECHNICAL_ANSWER_PREFIXES):
        return True

    if '/' in text:
        parts = [part.strip() for part in text.split('/') if part.strip()]
        if len(parts) >= 2 and all(len(part) <= 45 for part in parts):
            return True

    return False


def is_technical_hint(text):
    if not text:
        return True
    cleaned = ' '.join(str(text).split()).strip()
    return (
        cleaned == '***'
        or cleaned in TECHNICAL_CONDITIONS
        or looks_technical_answer(cleaned)
    )


def has_nontechnical_context(context_conditions):
    if not context_conditions:
        return False
    return any(not is_technical_hint(cond) for cond in context_conditions)


def classify_branch(branch):
    cond = branch.get('condition', '')
    answer = branch.get('answer')
    terminal_type = branch.get('terminal_type')
    source_context_conditions = branch.get('source_context_conditions') or []

    if cond in TECHNICAL_CONDITIONS or not cond:
        branch['type'] = 'technical'
    elif cond == '***':
        if has_nontechnical_context(source_context_conditions) and not looks_technical_answer(answer):
            branch['type'] = 'scenario'
        elif terminal_type == 'InformationNode' and not looks_technical_answer(answer):
            branch['type'] = 'scenario'
        else:
            branch['type'] = 'technical' if looks_technical_answer(answer) else 'scenario'
    else:
        branch['type'] = 'technical' if looks_technical_answer(answer) else 'scenario'

    fu = branch.get('follow_up')
    if fu and fu.get('branches'):
        for sb in fu['branches']:
            classify_branch(sb)


def classify(input_path):
    with open(input_path, encoding='utf-8') as f:
        data = json.load(f)

    sc, tc = 0, 0
    for entry in data:
        for b in entry['branches']:
            classify_branch(b)

    for entry in data:
        for b in entry['branches']:
            def count_types(br):
                sc = 1 if br.get('type') == 'scenario' else 0
                tc = 1 if br.get('type') == 'technical' else 0
                fu = br.get('follow_up')
                if fu and fu.get('branches'):
                    for sb in fu['branches']:
                        s, t = count_types(sb)
                        sc += s
                        tc += t
                return sc, tc
            s, t = count_types(b)
            sc += s
            tc += t

    with open(input_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f'Классифицировано: {sc} scenario, {tc} technical')
    print(f'Обновлён {input_path}')


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else str(
        Path(__file__).resolve().parent.parent / 'scenario_candidates.json'
    )
    classify(path)
