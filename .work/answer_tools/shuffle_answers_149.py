#!/usr/bin/env python3
"""Тематическая классификация и оптимально разнесённый порядок 149 вопросов.

Нумерация вопросов сохраняется исходной: перемешиваются только позиции ответов.
Алгоритм не допускает соседства одного блока и максимизирует минимальный интервал
между его повторениями. Для самого крупного блока (12 вопросов) интервал 13
позиций является теоретически максимально возможным при 149 вопросах.
"""
from pathlib import Path
import json
import math
import random
import statistics

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / '.work/answer_tools/shuffle_plan_149.json'
N = 149
GREEDY_SEED = 25
ANNEAL_SEED = 42
IDS_SEED = 20261212
MIN_GAP = 13

BLOCK_TITLES = {
    'B01': 'Общие основы, общественный порядок и принципы деятельности полиции',
    'B02': 'Организация полиции, МВД России и служебная дисциплина',
    'B03': 'Формы, методы, убеждение и акты административной деятельности',
    'B04': 'Меры административного принуждения',
    'B05': 'Физическая сила, специальные средства и огнестрельное оружие',
    'B06': 'Контроль, надзор и административный надзор полиции',
    'B07': 'Рассмотрение обращений граждан',
    'B08': 'Производство по делам об административных правонарушениях',
    'B09': 'Контроль за полицией, обжалование и взаимодействие',
    'B10': 'Оборот оружия и полномочия полиции',
    'B11': 'Участие граждан в охране общественного порядка',
    'B12': 'Охрана общественного порядка, ППС и участковые уполномоченные',
    'B13': 'Профилактика и административная ответственность несовершеннолетних',
    'B14': 'ИВС и охранно-конвойная служба',
    'B15': 'Безопасность дорожного движения и деятельность ГИБДД',
    'B16': 'Миграционный и регистрационный учёт, ответственность иностранных граждан',
    'B17': 'Деятельность полиции на транспорте',
    'B18': 'Административные правонарушения против прав граждан, здоровья и семьи',
    'B19': 'Противодействие незаконному обороту наркотиков',
    'B20': 'Экологические административные правонарушения',
    'B21': 'Административные правонарушения против собственности',
    'B22': 'Административные правонарушения в предпринимательской деятельности',
    'B23': 'Административные правонарушения против порядка управления',
    'B24': 'Административные правонарушения против общественного порядка и безопасности',
    'B25': 'Обеспечение порядка при массовых мероприятиях',
    'B26': 'Особые административно-правовые режимы',
    'B27': 'Противодействие экстремизму и терроризму',
}
BLOCKS = {
    'B01': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 14],
    'B02': [11, 12, 13, 15, 16, 17, 18],
    'B03': [19, 20, 21, 22, 23, 24],
    'B04': list(range(25, 35)),
    'B05': list(range(35, 45)),
    'B06': list(range(45, 53)),
    'B07': list(range(53, 59)),
    'B08': list(range(59, 67)),
    'B09': [67, 68, 69, 70, 71],
    'B10': [72, 73, 74, 75],
    'B11': [76, 77, 78],
    'B12': list(range(79, 91)),
    'B13': list(range(91, 97)),
    'B14': [97, 98, 99],
    'B15': [100, 101, 102, 124, 126],
    'B16': [103, 104, 105, 106, 107, 108, 131, 132, 133],
    'B17': [109, 110, 111, 112, 113, 114, 115, 122, 123],
    'B18': [116, 117, 118],
    'B19': [119],
    'B20': [120, 121, 125],
    'B21': [127, 129],
    'B22': [128, 130],
    'B23': [134, 135],
    'B24': [136, 137, 138, 139, 140, 141],
    'B25': [142, 143, 144],
    'B26': [145, 146, 147],
    'B27': [148, 149],
}


def greedy_sequence():
    """Случайная допустимая последовательность с заданным минимальным интервалом."""
    rng = random.Random(GREEDY_SEED)
    remaining = {b: len(items) for b, items in BLOCKS.items()}
    last = {b: -MIN_GAP for b in BLOCKS}
    result = []
    for pos in range(N):
        slots = N - pos
        feasible = [
            b for b in BLOCKS
            if remaining[b] > 0
            and pos - last[b] >= MIN_GAP
            and slots - (remaining[b] - 1) * MIN_GAP >= 0
        ]
        if not feasible:
            raise RuntimeError(f'Не удалось построить порядок на позиции {pos + 1}')
        min_slack = min(slots - (remaining[b] - 1) * MIN_GAP for b in feasible)
        weights = []
        for b in feasible:
            slack = slots - (remaining[b] - 1) * MIN_GAP
            weight = (remaining[b] / len(BLOCKS[b])) ** 0.3
            weight *= 1.0 / (1 + max(0, slack - min_slack)) ** 0.4
            if slack <= MIN_GAP:
                weight *= 2.0
            weights.append(weight)
        block = rng.choices(feasible, weights=weights, k=1)[0]
        result.append(block)
        remaining[block] -= 1
        last[block] = pos
    return result


def positions_of(sequence):
    positions = {b: [] for b in BLOCKS}
    for i, block in enumerate(sequence):
        positions[block].append(i)
    return positions


def cost(sequence):
    """Относительное отклонение интервалов от идеального N/k для каждого блока."""
    positions = positions_of(sequence)
    total = 0.0
    min_gap = N
    for block, points in positions.items():
        ideal = N / len(points)
        for left, right in zip(points, points[1:]):
            gap = right - left
            min_gap = min(min_gap, gap)
            total += ((gap - ideal) / ideal) ** 2
    return total, min_gap


def optimize(sequence):
    """Перестановки без ухудшения минимального интервала выравнивают повторения."""
    rng = random.Random(ANNEAL_SEED)
    current = sequence[:]
    current_cost, _ = cost(current)
    best = current[:]
    best_cost = current_cost
    iterations = 300_000
    for iteration in range(iterations):
        i, j = rng.sample(range(N), 2)
        if current[i] == current[j]:
            continue
        current[i], current[j] = current[j], current[i]
        new_cost, min_gap = cost(current)
        if min_gap < MIN_GAP:
            current[i], current[j] = current[j], current[i]
            continue
        temperature = max(0.00001, 0.002 * (1 - iteration / iterations))
        if new_cost < current_cost or rng.random() < math.exp((current_cost - new_cost) / temperature):
            current_cost = new_cost
            if new_cost < best_cost:
                best = current[:]
                best_cost = new_cost
        else:
            current[i], current[j] = current[j], current[i]
    return best


def main():
    assert set(BLOCKS) == set(BLOCK_TITLES)
    all_questions = sorted(n for items in BLOCKS.values() for n in items)
    assert all_questions == list(range(1, N + 1))

    sequence = optimize(greedy_sequence())
    final_cost, min_gap = cost(sequence)
    assert min_gap == MIN_GAP, min_gap
    assert all(a != b for a, b in zip(sequence, sequence[1:]))

    rng = random.Random(IDS_SEED)
    shuffled_ids = {block: items[:] for block, items in BLOCKS.items()}
    for items in shuffled_ids.values():
        rng.shuffle(items)
    iterators = {block: iter(items) for block, items in shuffled_ids.items()}
    order = [next(iterators[block]) for block in sequence]
    assert sorted(order) == list(range(1, N + 1))
    # Дополнительно исключаем визуально «склеенные» пары 90–91, 91–92 и т. п.
    assert all(abs(a - b) != 1 for a, b in zip(order, order[1:]))

    positions = positions_of(sequence)
    by_block = {}
    all_gaps = []
    for block, points in positions.items():
        gaps = [b - a for a, b in zip(points, points[1:])]
        all_gaps.extend(gaps)
        by_block[block] = {
            'title': BLOCK_TITLES[block],
            'questions': BLOCKS[block],
            'positions': [p + 1 for p in points],
            'gaps': gaps,
        }
    plan = {
        'questions': N,
        'blocks_count': len(BLOCKS),
        'seeds': {'greedy': GREEDY_SEED, 'optimization': ANNEAL_SEED, 'question_order': IDS_SEED},
        'blocks': {b: {'title': BLOCK_TITLES[b], 'questions': BLOCKS[b]} for b in BLOCKS},
        'block_sequence': sequence,
        'order': order,
        'metrics': {
            'adjacent_same_block': sum(a == b for a, b in zip(sequence, sequence[1:])),
            'adjacent_consecutive_original_numbers': sum(abs(a - b) == 1 for a, b in zip(order, order[1:])),
            'min_position_gap': min_gap,
            'min_questions_between_same_block': min_gap - 1,
            'max_position_gap': max(all_gaps),
            'mean_position_gap': statistics.mean(all_gaps),
            'normalized_spacing_cost': final_cost,
            'theoretical_note': '12 вопросов блока B12 при 149 позициях дают 11 интервалов; '
                                'их минимальный размер не может превышать floor(148/11) = 13. '
                                'Достигнутый интервал 13 оптимален по минимаксному критерию.',
        },
        'by_block': by_block,
    }
    OUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    print(OUT)
    print(json.dumps(plan['metrics'], ensure_ascii=False, indent=2))
    print('Порядок:', order)


if __name__ == '__main__':
    main()
