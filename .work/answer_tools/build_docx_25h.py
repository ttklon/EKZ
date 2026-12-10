#!/usr/bin/env python3
"""Сборка единого DOCX: 149 ответов, максимум 25 часов чтения.

Используются сокращённые Markdown-ответы из answers_25h. Полные тексты
и проверенные списки источников сохранены в answers/ и истории репозитория.
Порядок вопросов, нумерация, содержание и закладки совпадают с полным комплектом.
"""
from pathlib import Path
import importlib.util
import json
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '.work/answer_tools'
sys.path.insert(0, str(TOOLS))
import build_new_docx as style
legacy = style.legacy

spec = importlib.util.spec_from_file_location('builder121', TOOLS / 'build_docx_121.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

ANS = ROOT / 'answers_25h'
PLAN = TOOLS / 'shuffle_plan_149.json'
OUT = ROOT / 'Административная деятельность полиции/3. Ответы на вопросы/Административная деятельность полиции. Ответы на вопросы 1–149.docx'


def answer_files():
    result = {int(path.name[:3]): path for path in ANS.glob('[0-9][0-9][0-9]-answer.md')}
    assert set(result) == set(range(1, 150)), (len(result), sorted(set(range(1, 150)) - set(result)))
    return result


def parse_markdown(path, question_title, number):
    text = path.read_text(encoding='utf-8')
    title, body = text.split('\n', 1)
    expected = f'# Вопрос {number}. {question_title}'
    assert title.strip() == expected, (number, title, expected)
    assert not re.search(r'^##\s+Источники\s*$', body, re.M), number
    blocks = []
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith('### '):
            blocks.append(('heading', line[4:].strip()))
            i += 1
            continue
        if line.startswith('- '):
            blocks.append(('item', line[2:].strip()))
            i += 1
            continue
        buf = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith('### ') or nxt.startswith('- '):
                break
            buf.append(nxt)
            i += 1
        blocks.append(('text', ' '.join(buf)))
    assert blocks, number
    return blocks


def build():
    questions = base.read_questions()
    files = answer_files()
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    order = plan['order']
    assert sorted(order) == list(range(1, 150))
    assert len(order) == 149
    assert plan['metrics']['adjacent_same_block'] == 0

    doc = Document()
    legacy.prepare(doc)
    legacy.style_fonts(doc.styles['Title'], 18, bold=True)
    doc.core_properties.title = 'Административная деятельность полиции. Ответы на вопросы 1–149'
    doc.core_properties.subject = '149 ответов в перемешанном порядке; сокращённая редакция, до 25 часов чтения'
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
    run = note.add_run('Полный комплект · 149 ответов · до 25 часов чтения')
    run.italic = True
    run.font.size = Pt(12)
    style.set_color(run, style.GRAY)

    note2 = doc.add_paragraph()
    note2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(note2.paragraph_format, after=18, first=0)
    run = note2.add_run('Номера вопросов сохранены · сокращённая редакция без списков источников')
    run.italic = True
    run.font.size = Pt(11)
    style.set_color(run, style.GRAY)

    toc_head = style.add_section_heading(doc, 'Содержание')
    toc_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_head.paragraph_format.page_break_before = False
    for n in order:
        style.add_toc_entry(doc, n, questions[n])
    doc.add_page_break()

    for position, n in enumerate(order):
        if position:
            doc.add_page_break()
        style.add_question_heading(doc, n, questions[n])
        blocks = parse_markdown(files[n], questions[n], n)
        section_no = 0
        for kind, value in blocks:
            if kind == 'heading':
                section_no += 1
                style.add_section_heading(doc, value, number=section_no)
            elif kind == 'item':
                style.add_list_item(doc, value)
            else:
                style.add_text_block(doc, value)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


if __name__ == '__main__':
    print(build())
