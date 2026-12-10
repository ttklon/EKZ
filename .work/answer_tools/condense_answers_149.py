#!/usr/bin/env python3
"""Экстрактивное сокращение 149 ответов до 25 часов чтения.

Сохраняются только предложения исходных ответов, подготовленных по материалам
репозитория. Отбор выполняется отдельно внутри каждого смыслового раздела:
учитываются определения, нормативные ссылки, числа, новые факты, охват абзацев
и повторы. Порядок предложений и структура ответов не меняются.
"""
from pathlib import Path
from collections import Counter
import importlib.util
import json
import math
import re
import sys

from razdel import sentenize

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '.work/answer_tools'
ANS = ROOT / 'answers'
OUT = ROOT / 'answers_25h'
sys.path.insert(0, str(TOOLS))

spec = importlib.util.spec_from_file_location('builder121', TOOLS / 'build_docx_121.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

TARGET_TOTAL = 150_000
# Калиброванный коэффициент: итоговый DOCX занимает чуть меньше 25 часов.
RATIO = 0.5660
WORD_RE = re.compile(r'\b\w+[\w-]*\b', re.U)
NUMBER_RE = re.compile(r'\d+(?:[.,]\d+)*')
STOP = set('и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам ведь там потом себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы нее сейчас были куда зачем всех никогда можно при наконец два об другой хоть после над больше тот через эти нас про всего них какая много разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда конечно всю между это их'.split())


def words(text):
    return WORD_RE.findall(text)


def wc(text):
    return len(words(text))


def stems(text):
    result = set()
    for word in re.findall(r'[A-Za-zА-Яа-яЁё]{4,}', text.lower()):
        if word not in STOP:
            result.add(word[:7])
    return result


def fact_set(text):
    low = text.lower()
    facts = {f'num:{x}' for x in NUMBER_RE.findall(low)}
    for match in re.finditer(r'(?:ст\.|стать[яию]|ч\.|част[ьи]|п\.|пункт[а-я]*|гл\.|глав[аы]|раздел[а-я]*)\s*([0-9]+(?:[.,][0-9]+)*)', low):
        facts.add('ref:' + match.group(0).replace(' ', ''))
    for word in re.findall(r'\b[А-ЯЁ][а-яё]{3,}\b', text):
        if word.lower() not in STOP:
            facts.add('name:' + word.lower())
    return facts


ABBREVIATIONS = re.compile(
    r'\b(подп|пп|ст|ч|п|гл|абз|т|д|кв|корп|стр|рис|им|г|др|пр|см|утв|ред|изм|доп|прил)\.', re.I)


def sentences(text):
    # razdel не должен считать юридические сокращения концом предложения.
    dot = chr(0x2024)
    protected = ABBREVIATIONS.sub(lambda m: m.group(1) + dot, text)
    protected = re.sub(r'\b([А-ЯЁ])\.', lambda m: m.group(1) + dot, protected)
    result = [s.text.strip().replace(dot, '.') for s in sentenize(protected)]
    return [s for s in result if s]


def parse_answer(path, questions, n):
    blocks, _ = base.parse_markdown(path, questions[n], n)
    sections = []
    current = None
    for block_no, (kind, value) in enumerate(blocks):
        if kind == 'heading':
            current = {'heading': value, 'blocks': []}
            sections.append(current)
        else:
            if current is None:
                current = {'heading': '', 'blocks': []}
                sections.append(current)
            units = []
            if kind == 'item':
                for sent_no, sent in enumerate(sentences(value)):
                    units.append({'text': sent, 'kind': kind, 'block': block_no,
                                  'sent': sent_no, 'words': wc(sent)})
            else:
                for sent_no, sent in enumerate(sentences(value)):
                    units.append({'text': sent, 'kind': kind, 'block': block_no,
                                  'sent': sent_no, 'words': wc(sent)})
            # Фраза-подпись не должна оставаться без раскрытия: соединяем
            # её с первым содержательным предложением того же абзаца/пункта.
            if len(units) > 1 and units[0]['words'] <= 10:
                first, second = units[0], units[1]
                merged = dict(first)
                merged['text'] = first['text'] + ' ' + second['text']
                merged['words'] = first['words'] + second['words']
                units = [merged] + units[2:]
            current['blocks'].append({'kind': kind, 'block': block_no, 'units': units})
    for section in sections:
        merged_blocks = []
        i = 0
        while i < len(section['blocks']):
            block = section['blocks'][i]
            if (block['kind'] == 'text' and i + 1 < len(section['blocks'])
                    and section['blocks'][i + 1]['kind'] == 'item'
                    and len(block['units']) == 1
                    and block['units'][0]['text'].rstrip().endswith(':')):
                stem = block['units'][0]['text']
                following = section['blocks'][i + 1]
                if following['units']:
                    first = dict(following['units'][0])
                    first['text'] = stem + ' ' + first['text']
                    first['words'] = wc(first['text'])
                    following['units'] = [first] + following['units'][1:]
                i += 1
                continue
            merged_blocks.append(block)
            i += 1
        section['blocks'] = merged_blocks
    return sections


def select_section(units, target, global_freq):
    if not units:
        return []
    original_words = sum(u['words'] for u in units)
    if original_words <= max(18, target):
        return list(units)

    freq = global_freq
    for u in units:
        text = u['text']
        low = text.lower()
        stems_u = stems(text)
        tf = sum(freq[s] for s in stems_u) / max(1, len(stems_u))
        facts = fact_set(text)
        definition = bool(re.search(r'\b(это|является|представляет собой|следует понимать|называется|означает)\b', low))
        normative = bool(re.search(r'\b(вправе|обязан[а-я]*|запрещается|допускается|необходимо|должен|должна|должны|порядок|основани[ея]|условия|сроки?)\b', low))
        example = bool(re.search(r'\b(например|в частности|к примеру|так,|иллюстрацией)\b', low))
        discourse = bool(re.match(r'^(таким образом|следовательно|кроме того|вместе с тем|при этом|однако|также|итак)\b', low))
        length_penalty = 1.0
        if u['words'] > 60:
            length_penalty = 0.65
        elif u['words'] > 42:
            length_penalty = 0.82
        elif u['words'] < 5:
            length_penalty = 0.65
        position = 1.0 if u['sent'] == 0 else 0.35
        base = (0.55 * tf + 0.9 * definition + 0.65 * normative
                + 0.45 * position + 0.8)
        if example:
            base *= 0.82
        if discourse:
            base *= 0.9
        u.update(stems=stems_u, facts=facts, tf=tf,
                 definition=definition, normative=normative, example=example,
                 discourse=discourse, length_penalty=length_penalty,
                 position=position, base=base, selected=False)

    by_block = {}
    for u in units:
        by_block.setdefault(u['block'], []).append(u)
    for block_units in by_block.values():
        block_units.sort(key=lambda u: u['sent'])

    selected = []
    covered = set()
    covered_blocks = set()
    selected_stems = []
    used_words = 0

    def add_unit(u):
        nonlocal used_words
        if u['selected']:
            return
        u['selected'] = True
        selected.append(u)
        covered.update(u['facts'])
        selected_stems.append(u['stems'])
        used_words += u['words']

    # Первый проход: максимум разных абзацев и пунктов. Для каждого блока
    # выбираем наиболее информативное предложение; при необходимости вместе
    # с первой фразой, чтобы не было обрывов и местоименных ссылок в пустоту.
    representatives = []
    first_block_no = next(iter(by_block))
    for block_no, block_units in by_block.items():
        first = block_units[0]
        best_rep = None
        best_value = -1e9
        for u in block_units:
            extra = 0 if u is first else first['words']
            cost = u['words'] + extra
            value = ((u['base'] + 4.0 * len(u['facts']) + 0.12 * len(u['stems']))
                     * u['length_penalty'] / math.sqrt(max(4, cost)))
            if value > best_value:
                best_value = value
                best_rep = (u, first, cost, value)
        representatives.append((block_no, best_rep))
    # Сначала плотные по информации блоки: при жёстком лимите это сохраняет
    # больше самостоятельных положений, а не несколько длинных абзацев.
    representatives.sort(key=lambda item: item[1][3], reverse=True)
    # Начало явной нумерации признаков/этапов сохраняем, чтобы перечень
    # не начинался со второго или третьего пункта.
    first_rep = next((item for item in representatives if item[0] == first_block_no), None)
    if first_rep is not None and re.match(r'^(?:первый|первая|первое|во-первых|1[.)]|I[.])\b', first_rep[1][1]['text'], re.I):
        if first_rep[1][2] <= target:
            representatives.remove(first_rep)
            representatives.insert(0, first_rep)
    # В небольшом разделе нельзя жертвовать целым самостоятельным вопросом
    # только из-за пропорциональной нормы: сохраняем все его блоки, если
    # это требует умеренного превышения.
    force_budget = target
    if len(representatives) <= 3:
        all_cost = sum(item[1][2] for item in representatives)
        if all_cost <= target + 60:
            force_budget = max(force_budget, all_cost)
    deferred = []
    for block_no, (u, first, cost, value) in representatives:
        if used_words + cost <= force_budget:
            if u is not first:
                add_unit(first)
            add_unit(u)
            covered_blocks.add(block_no)
        else:
            deferred.append((block_no, u, first, cost, value))
    # Если даже самый информативный представитель не поместился, оставляем
    # хотя бы один блок раздела.
    if not selected and deferred:
        block_no, u, first, cost, value = min(deferred, key=lambda x: x[3])
        if u is not first:
            add_unit(first)
        add_unit(u)
        covered_blocks.add(block_no)

    remaining = [u for u in units if not u['selected']]
    while remaining and used_words < target:
        best = None
        best_score = -1e9
        for u in remaining:
            new_facts = len(u['facts'] - covered)
            new_stems = len(u['stems'] - covered)
            block_bonus = 8.0 if u['block'] not in covered_blocks else 0.0
            max_sim = 0.0
            if selected_stems:
                max_sim = max(len(u['stems'] & s) / max(1, len(u['stems'] | s)) for s in selected_stems)
            novelty = 1.0 - max_sim
            score = (u['base'] + block_bonus + 4.0 * new_facts + 0.12 * new_stems)
            score *= novelty * u['length_penalty']
            score /= math.sqrt(max(4, u['words']))
            extra = 0 if u['block'] in covered_blocks else by_block[u['block']][0]['words']
            if used_words + u['words'] + extra > target:
                score *= 0.35
            if score > best_score:
                best_score = score
                best = u
        if best is None:
            break
        first = by_block[best['block']][0]
        extra = 0 if best['block'] in covered_blocks else (0 if best is first else first['words'])
        if used_words + best['words'] + extra > target:
            fitting = []
            for u in remaining:
                first_u = by_block[u['block']][0]
                extra_u = 0 if u['block'] in covered_blocks else (0 if u is first_u else first_u['words'])
                if used_words + u['words'] + extra_u <= target:
                    fitting.append(u)
            if not fitting:
                break
            best = min(fitting, key=lambda u: (u['words'], -len(u['facts'])))
            first = by_block[best['block']][0]
            extra = 0 if best['block'] in covered_blocks else (0 if best is first else first['words'])
        if best['block'] not in covered_blocks and best is not first:
            add_unit(first)
        add_unit(best)
        covered_blocks.add(best['block'])
        remaining = [u for u in units if not u['selected']]

    if not selected:
        best = min(units, key=lambda u: (u['words'], -len(u['facts'])))
        add_unit(best)
    return sorted(selected, key=lambda u: (u['block'], u['sent']))

def condense(n, questions, ratio):
    path = next(p for p in ANS.glob(f'{n:03d}-*.md') if not p.name.endswith('-istochniki.md'))
    sections = parse_answer(path, questions, n)
    all_text = '\n'.join(u['text'] for s in sections for b in s['blocks'] for u in b['units'])
    freq = Counter()
    for st in stems(all_text):
        freq[st] += 1
    # Частотность терминов внутри ответа.
    term_freq = Counter()
    for word in re.findall(r'[A-Za-zА-Яа-яЁё]{4,}', all_text.lower()):
        if word not in STOP:
            term_freq[word[:7]] += 1
    for section in sections:
        section['original_words'] = sum(u['words'] for b in section['blocks'] for u in b['units'])
        section['fixed_words'] = wc(section['heading']) + (1 if section['heading'] else 0)
        section['target'] = max(0, round(section['original_words'] * ratio))
    selected_by_section = []
    for section in sections:
        units = [u for b in section['blocks'] for u in b['units']]
        selected = select_section(units, section['target'], term_freq)
        selected_set = {id(u) for u in selected}
        out_blocks = []
        for block in section['blocks']:
            chosen = [u for u in block['units'] if id(u) in selected_set]
            if not chosen:
                continue
            # Если сохраняется продолжение абзаца или перечня, возвращаем
            # его первую фразу: иначе возникают обрывы «Оно…», «При этом…»
            # и теряются подписи признаков и классификаций.
            first = block['units'][0]
            if all(u is not first for u in chosen):
                chosen = [first] + chosen
            text = ' '.join(u['text'] for u in chosen)
            out_blocks.append((block['kind'], text, block['block']))
        selected_by_section.append((section, out_blocks))
    lines = [f'# Вопрос {n}. {questions[n]}', '']
    for section, out_blocks in selected_by_section:
        if section['heading']:
            lines.extend([f"### {section['heading']}", ''])
        cleaned = []
        previous_block = None
        for kind, text, block_no in out_blocks:
            # Продолжение предыдущего абзаца/пункта без самого этого пункта
            # не несёт самостоятельного смысла.
            if kind == 'text' and re.match(r'^[а-яё(]', text) and (
                    previous_block is None or block_no != previous_block + 1):
                continue
            if kind == 'item' and text.endswith(';'):
                text = text[:-1] + '.'
            cleaned.append([kind, text, block_no])
            previous_block = block_no
        # Если из нумерованного порядка действий отобраны отдельные шаги,
        # сохраняем их последовательность под новыми порядковыми номерами.
        numbered = [item for item in cleaned if re.match(r'^\d{1,2}\.\s+', item[1])]
        if len(numbered) >= 2:
            original_numbers = [int(re.match(r'^(\d{1,2})\.', item[1]).group(1))
                                for item in numbered]
            if original_numbers != list(range(1, len(numbered) + 1)):
                for new_no, item in enumerate(numbered, 1):
                    item[1] = re.sub(r'^\d{1,2}\.\s+', f'{new_no}. ', item[1])
        for kind, text, block_no in cleaned:
            if kind == 'item':
                lines.extend([f'- {text}', ''])
            else:
                lines.extend([text, ''])
    return '\n'.join(lines).rstrip() + '\n', sections, selected_by_section


def main():
    questions = base.read_questions()
    parsed = {}
    fixed_total = 0
    text_total = 0
    for n in range(1, 150):
        path = next(p for p in ANS.glob(f'{n:03d}-*.md') if not p.name.endswith('-istochniki.md'))
        sections = parse_answer(path, questions, n)
        parsed[n] = sections
        fixed_total += wc(f'Вопрос {n}. {questions[n]}')
        for section in sections:
            fixed_total += wc(section['heading']) + (1 if section['heading'] else 0)
            text_total += sum(u['words'] for b in section['blocks'] for u in b['units'])
    available = TARGET_TOTAL - fixed_total
    ratio = RATIO
    print(json.dumps({'fixed_total': fixed_total, 'text_total': text_total,
                      'available_at_limit': available, 'ratio': ratio}, ensure_ascii=False))
    OUT.mkdir(parents=True, exist_ok=True)
    report = {'target_total': TARGET_TOTAL, 'fixed_total': fixed_total,
              'source_text_words': text_total, 'ratio': ratio, 'answers': {}}
    for n in range(1, 150):
        text, sections, selected = condense(n, questions, ratio)
        (OUT / f'{n:03d}-answer.md').write_text(text, encoding='utf-8')
        source_words = sum(s['original_words'] for s in sections)
        actual_words = wc(text)
        report['answers'][n] = {
            'source_words': source_words,
            'concise_words': actual_words,
            'sections': len(sections),
            'source_facts': len(set().union(*(fact_set(u['text']) for s in sections for b in s['blocks'] for u in b['units']))),
            'kept_facts': len(set().union(*(fact_set(text) for _ in [0]))),
        }
    report['concise_markdown_words'] = sum(v['concise_words'] for v in report['answers'].values())
    report['section_numbers'] = sum(1 for path in OUT.glob('[0-9][0-9][0-9]-answer.md')
                                    for line in path.read_text(encoding='utf-8').splitlines()
                                    if line.startswith('### '))
    report['estimated_docx_words'] = report['concise_markdown_words'] + report['section_numbers']
    (TOOLS / 'condense_report_149.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Markdown words:', report['concise_markdown_words'])
    print('Estimated DOCX words:', report['estimated_docx_words'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
