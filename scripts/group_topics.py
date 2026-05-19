#!/usr/bin/env python3
"""
group_topics.py — распределяет вопросы по семантическим темам
на основе ключевых слов и паттернов.

Usage:
    python3 scripts/group_topics.py [candidates.json]
"""

import json
import sys
from pathlib import Path

TOPIC_RULES = [
    ('orders', [
        'отмен', 'восстанов', 'eo{', 'eo ',
        'отметить/восстанов', 'изменить заказ', 'другой заказ',
        'заказ',
    ]),
    ('profile', [
        'телефон', 'почт', 'email', 'адрес', 'профил', 'удалить свой',
        'уведомлен', 'отключить', 'изменить номер', 'изменить почт',
        'изменить данн', 'изменить имя', 'контактн', 'рассылка',
        'привязан к аккаунт',
    ]),
    ('delivery', [
        'доставк', 'самовывоз', 'в пути',
        'мой заказ', 'где заказ',
    ]),
    ('returns', [
        'возврат', 'возвращ', 'деньг',
    ]),
    ('complaints', [
        'качеств', 'брак', 'срок годност', 'подделк', 'поврежд',
        'пересорт', 'не подошл', 'не понравил', 'претенз', 'жалоб',
        'некомплект', 'комплектаци', 'не соответств',
    ]),
    ('cards', [
        'карт', 'сертификат', 'дисконт',
    ]),
    ('promotions', [
        'акци', 'скидк', 'подарк', 'промокод', 'программа лояльн',
    ]),
    ('tech_support', [
        'авторизац', 'регистраци', 'технический сбо', 'сайт', 'приложени',
    ]),
    ('cooperation', [
        'сотрудничеств', 'коммерческ', 'предложени',
    ]),
]


def match_topic(text):
    text_lower = text.lower()
    for topic, keywords in TOPIC_RULES:
        for kw in keywords:
            if kw in text_lower:
                return topic
    return 'other'


def assign_topics(candidates):
    topics = {}
    for entry in candidates:
        q = entry.get('question', '')
        topic = match_topic(q)
        entry['topic'] = topic
        topics.setdefault(topic, []).append(entry['question'][:60])
    return topics


def main(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)

    topic_map = assign_topics(data)

    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print('Группировка по темам:')
    for topic, items in sorted(topic_map.items()):
        print(f'  [{topic}] {len(items)} вопросов:')
        for q in items[:3]:
            print(f'    • {q}')
        if len(items) > 3:
            print(f'    ... и ещё {len(items) - 3}')
    print(f'\nСохранено в {path}')


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else str(
        Path(__file__).resolve().parent.parent / 'scenario_candidates.json'
    )
    main(path)
