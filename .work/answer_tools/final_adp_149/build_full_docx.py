#!/usr/bin/env python3
"""Полный итоговый комплект АДП 1–149 в папке «3. Новые ответы».

В основу взяты полные ответы из answers/. Правовое содержание не сокращается.
Из вопросов, которые прямо не посвящены действиям, порядку или организации,
удаляются только прикладные пошаговые алгоритмы. Списки источников остаются
в исходных Markdown для проверки, но в DOCX не выводятся.
"""
from pathlib import Path
from collections import Counter
import importlib.util
import json
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / '.work/answer_tools'
ANS = ROOT / 'answers'
OUT = (ROOT / 'Административная деятельность полиции' / '3. Новые ответы'
       / 'Административная деятельность полиции. Ответы на вопросы 1–149.docx')
REPORT = Path(__file__).with_name('build_report.json')
sys.path.insert(0, str(TOOLS))
import build_new_docx as style
legacy = style.legacy

spec = importlib.util.spec_from_file_location('builder121', TOOLS / 'build_docx_121.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

# Вопросы, в которых действия, порядок, организация или разграничение
# непосредственно составляют предмет ответа. Здесь прикладные схемы
# сохраняются; в остальных ответах удаляются только явные пошаговые разделы.
ACTION_QUESTIONS = {
    11, 20, 21, 23, 29, 30, 31, 32, 33, 36, 37, 38, 39, 40, 41, 42,
    43, 48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63,
    64, 65, 66, 67, 68, 69, 70, 71, 73, 74, 77, 78, 79, 80, 81, 82,
    83, 84, 85, 86, 87, 88, 89, 90, 91, 93, 94, 95, 96, 97, 98, 99,
    100, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113,
    114, 115, 119, 120, 121, 123, 126, 129, 130, 132, 133, 135, 141,
    143, 144, 146, 147, 149,
}
ALGORITHM_HEADING = re.compile(
    r'(?i)^(?:'
    r'алгоритм\b|'
    r'(?:краткий\s+|пошаговый\s+|общий\s+)?порядок\s+действий\b|'
    r'действия\s+(?:сотрудника|сотрудников|полиции|наряда|должностного\s+лица|'
    r'после\b|при\b|в\s+ходе\b|на\s+месте\b|по\s+другим\b)|'
    r'иные\s+действия\s+сотрудника\b|'
    r'последовательность\s+(?:действий|мер)\b|'
    r'тактика\b|'
    r'порядок\s+работы\s+за\s+сутки\b|'
    r'пресечение\s*:\s*(?:общий\s+алгоритм|действия\b)'
    r')'
)
WORD_RE = re.compile(r'\b\w+[\w-]*\b', re.U)


def answer_files():
    result = {}
    for path in ANS.glob('[0-9][0-9][0-9]-*.md'):
        if not path.name.endswith('-istochniki.md'):
            result[int(path.name[:3])] = path
    assert set(result) == set(range(1, 150))
    return result


def filtered_blocks(number, question, path):
    blocks, _groups = base.parse_markdown(path, question, number)
    if number in ACTION_QUESTIONS:
        return blocks, []
    result = []
    removed = []
    skipping = None
    for kind, value in blocks:
        if kind == 'heading':
            if skipping is not None:
                removed.append(skipping)
                skipping = None
            if ALGORITHM_HEADING.search(value):
                skipping = {'heading': value, 'blocks': 0, 'words': 0}
                continue
            result.append((kind, value))
        elif skipping is not None:
            skipping['blocks'] += 1
            skipping['words'] += len(WORD_RE.findall(value))
        else:
            result.append((kind, value))
    if skipping is not None:
        removed.append(skipping)
    return result, removed


def build():
    questions = base.read_questions()
    files = answer_files()
    plan = json.loads((TOOLS / 'shuffle_plan_149.json').read_text(encoding='utf-8'))
    order = plan['order']
    assert sorted(order) == list(range(1, 150)) and len(order) == 149
    assert plan['metrics']['adjacent_same_block'] == 0

    doc = Document()
    legacy.prepare(doc)
    legacy.style_fonts(doc.styles['Title'], 18, bold=True)
    doc.core_properties.title = 'Административная деятельность полиции. Ответы на вопросы 1–149'
    doc.core_properties.subject = '149 полных ответов; прикладные алгоритмы только по профильным вопросам'
    doc.core_properties.language = 'ru-RU'
    doc.core_properties.author = ''

    title = doc.add_paragraph(style='Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.add_runs(title, 'Административная деятельность полиции')
    for run in title.runs:
        style.set_color(run, style.NAVY)
    legacy.border(title, 'bottom', size=12, space=7, color=style.GOLD)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(subtitle.paragraph_format, after=8, first=0)
    legacy.add_runs(subtitle, 'Ответы на вопросы 1–149')
    for run in subtitle.runs:
        run.bold = True
        style.set_color(run, style.ACCENT)

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(note.paragraph_format, after=8, first=0)
    run = note.add_run('Полное юридическое содержание · 149 ответов · порядок изучения вразноброс')
    run.italic = True
    run.font.size = Pt(12)
    style.set_color(run, style.GRAY)

    note2 = doc.add_paragraph()
    note2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(note2.paragraph_format, after=18, first=0)
    run = note2.add_run('Алгоритмы действий — только по профильным вопросам · без списков источников')
    run.italic = True
    run.font.size = Pt(11)
    style.set_color(run, style.GRAY)

    toc_head = style.add_section_heading(doc, 'Содержание')
    toc_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_head.paragraph_format.page_break_before = False
    for n in order:
        style.add_toc_entry(doc, n, questions[n])
    doc.add_page_break()

    report = {
        'output': str(OUT.relative_to(ROOT)),
        'source': 'answers/ (полные ответы)',
        'action_questions': sorted(ACTION_QUESTIONS),
        'answers': {},
        'removed_algorithm_sections': [],
    }
    for position, n in enumerate(order):
        if position:
            doc.add_page_break()
        style.add_question_heading(doc, n, questions[n])
        blocks, removed = filtered_blocks(n, questions[n], files[n])
        section_no = 0
        counts = Counter()
        for kind, value in blocks:
            counts[kind] += 1
            if kind == 'heading':
                section_no += 1
                style.add_section_heading(doc, value, number=section_no)
            elif kind == 'item':
                style.add_list_item(doc, value)
            else:
                style.add_text_block(doc, value)
        report['answers'][n] = {
            'headings': counts['heading'],
            'paragraphs': counts['text'],
            'items': counts['item'],
            'removed_algorithm_sections': removed,
        }
        for item in removed:
            report['removed_algorithm_sections'].append({'question': n, **item})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return OUT


if __name__ == '__main__':
    print(build())
