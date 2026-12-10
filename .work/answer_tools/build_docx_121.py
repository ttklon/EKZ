#!/usr/bin/env python3
"""Сборка одного проверяемого DOCX из Markdown-ответов 1–121.

Содержание, заголовки, внутренние ссылки, нумерация страниц и списки
источников формируются из тех же файлов, которые проходят аудит.
"""
from pathlib import Path
import importlib.util
import json
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.work/answer_tools'))
import build_new_docx as style
legacy = style.legacy

ANS = ROOT / 'answers'
OUT = ROOT / 'Административная деятельность полиции/3. Ответы на вопросы/Административная деятельность полиции. Ответы на вопросы 1–121.docx'
QFILE = ROOT / 'Административная деятельность полиции/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt'


def read_questions():
    text = QFILE.read_text(encoding='utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
    result, current = {}, None
    for raw in text.split('\n'):
        line = raw.strip()
        m = re.match(r'^(\d+)\.\s*(.*)$', line)
        if m:
            current = int(m.group(1))
            result[current] = m.group(2).strip()
        elif current is not None and line:
            result[current] += ' ' + line
    clean = {}
    for n, title in result.items():
        title = re.sub(r'\s+', ' ', title).strip()
        title = re.sub(r'\s+\d{2,3}$', '', title)
        clean[n] = title
    return clean


def answer_files():
    result = {}
    for p in ANS.glob('[0-9][0-9][0-9]-*.md'):
        if p.name.endswith('-istochniki.md'):
            continue
        result[int(p.name[:3])] = p
    assert set(result) == set(range(1, 122)), (len(result), sorted(set(range(1, 122)) - set(result)))
    return result


def parse_markdown(path, question_title, number):
    text = path.read_text(encoding='utf-8')
    title, rest = text.split('\n', 1)
    expected = f'# Вопрос {number}. {question_title}'
    assert title.strip() == expected, (number, title, expected)
    assert '\n## Источники\n' in rest, number
    body, sources = re.split(r'\n##\s+Источники\s*\n', rest, maxsplit=1, flags=re.I)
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
    groups = []
    current = None
    for raw in sources.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.fullmatch(r'\*\*(.+):\*\*', line)
        if m:
            current = {'title': m.group(1), 'entries': []}
            groups.append(current)
            continue
        assert current is not None and re.match(r'^\d+\.\s+', line), (number, line[:100])
        current['entries'].append(line)
    assert blocks and groups, number
    return blocks, groups


def add_sources(doc, groups):
    head = style.add_section_heading(doc, 'Источники')
    head.paragraph_format.space_before = Pt(12)
    for group in groups:
        p = doc.add_paragraph()
        legacy.para_format(p.paragraph_format, before=8, after=4, first=0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(group['title'] + ':')
        r.bold = True
        r.font.size = Pt(12)
        style.set_color(r, style.NAVY)
        for entry in group['entries']:
            p = doc.add_paragraph()
            legacy.para_format(p.paragraph_format, before=0, after=4, left=0.55, first=-0.55)
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(legacy.typo(entry.replace('`', '')))
            r.font.size = Pt(11)


def build():
    questions = read_questions()
    files = answer_files()
    doc = Document()
    legacy.prepare(doc)
    style.legacy.style_fonts(doc.styles['Title'], 18, bold=True)
    doc.core_properties.title = 'Административная деятельность полиции. Ответы на вопросы 1–121'
    doc.core_properties.subject = '121 ответ по примерному перечню; источники — материалы репозитория'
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
    legacy.add_runs(subtitle, 'Ответы на вопросы 1–121')
    for run in subtitle.runs:
        run.bold = True
        style.set_color(run, style.ACCENT)

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(note.paragraph_format, after=18, first=0)
    r = note.add_run('Полный комплект · 121 ответ · источники указаны после каждого ответа')
    r.italic = True
    r.font.size = Pt(12)
    style.set_color(r, style.GRAY)

    toc_head = style.add_section_heading(doc, 'Содержание')
    toc_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_head.paragraph_format.page_break_before = False
    for n in range(1, 122):
        style.add_toc_entry(doc, n, questions[n])
    doc.add_page_break()

    for n in range(1, 122):
        if n > 1:
            doc.add_page_break()
        style.add_question_heading(doc, n, questions[n])
        blocks, groups = parse_markdown(files[n], questions[n], n)
        section_no = 0
        for kind, value in blocks:
            if kind == 'heading':
                section_no += 1
                style.add_section_heading(doc, value, number=section_no)
            elif kind == 'item':
                style.add_list_item(doc, value)
            else:
                style.add_text_block(doc, value)
        add_sources(doc, groups)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


if __name__ == '__main__':
    print(build())
