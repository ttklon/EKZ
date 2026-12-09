#!/usr/bin/env python3
"""Сборка новых ответов в DOCX в стиле согласованного образца.

Использование:
  python build_new_docx.py pilot
  python build_new_docx.py adp
"""
import importlib.util
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("legacy", ROOT / ".work/answer_tools/build_docx_legacy.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)

QUESTIONS = {
    "adp": ROOT / "Административная деятельность полиции/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt",
    "up": ROOT / "Уголовное право/1. Примерный перечень вопросов/Примерный перечень вопросов для подготовки к экзамену УП.txt",
    "upp": ROOT / "Уголовно-процессуальное право/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по уголовно-процессуальному праву.txt",
    "krim": ROOT / "Криминалистика/1. Примерный перечень вопросов/Примерный перечень вопросов для подготовки к промежуточной аттестации Криминалистическая тактика.txt",
}
ANSWERS = {
    "adp": ROOT / "Административная деятельность полиции/3. Новые ответы",
    "up": ROOT / "Уголовное право/3. Новые ответы",
    "upp": ROOT / "Уголовно-процессуальное право/3. Новые ответы",
    "krim": ROOT / "Криминалистика/3. Новые ответы",
}
TITLES = {
    "adp": "Административная деятельность полиции",
    "up": "Уголовное право",
    "upp": "Уголовно-процессуальное право",
    "krim": "Криминалистика",
}


def read_questions(path):
    text = path.read_text(encoding="utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    result = {}
    current = None
    for raw in text.split("\n"):
        line = raw.strip()
        m = re.match(r"^(\d+)\.\s*(.*)$", line)
        if m:
            current = int(m.group(1))
            result[current] = m.group(2).strip()
        elif current is not None and line:
            result[current] += " " + line
    return {n: re.sub(r"\s+", " ", t).strip() for n, t in result.items()}


def add_body(doc, text):
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = re.fullmatch(r"\*\*(.+?)\*\*", line)
        if m:
            p = doc.add_paragraph(style="Heading 2")
            legacy.add_runs(p, m.group(1))
        else:
            legacy.add_runs(doc.add_paragraph(), line)


def build(code, numbers=None, out=None):
    questions = read_questions(QUESTIONS[code])
    folder = ANSWERS[code]
    if numbers is None:
        numbers = sorted(int(p.stem) for p in folder.glob("*.txt") if p.stem.isdigit())
    assert numbers, "нет ответов"
    missing = [n for n in numbers if n not in questions or not (folder / f"{n}.txt").exists()]
    assert not missing, f"нет вопросов или ответов: {missing}"

    doc = Document()
    legacy.prepare(doc)
    doc.core_properties.title = f"{TITLES[code]}. Ответы на вопросы" + (" — редакция 2" if len(numbers) < 10 else "")
    doc.core_properties.language = "ru-RU"
    doc.core_properties.author = ""
    if len(numbers) < 10:
        doc.core_properties.comments = "Редакция 2 от 9 декабря 2026 г.: добавлены положения Федерального закона № 59-ФЗ и приказа МВД России № 444, расширены ответы 5, 29 и 100."
        doc.core_properties.modified = datetime(2026, 12, 9, 9, 40, 0)

    title = doc.add_paragraph(style="Title")
    legacy.add_runs(title, TITLES[code])
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    legacy.para_format(subtitle.paragraph_format, after=18, first=0)
    legacy.add_runs(subtitle, "//" + ("Пилотные ответы · редакция 2 · 9 декабря 2026 г." if len(numbers) < 10 else "Ответы на вопросы") + "//")
    toc_head = doc.add_paragraph(style="Heading 2")
    legacy.add_runs(toc_head, "Содержание")
    for n in numbers:
        par = doc.add_paragraph()
        legacy.para_format(par.paragraph_format, after=4, first=0)
        legacy.link_to_bookmark(par, f"{n}. {questions[n]}", f"q{n:03d}")
    doc.add_page_break()

    for i, n in enumerate(numbers):
        if i:
            doc.add_page_break()
        head = doc.add_paragraph(style="Heading 1")
        head.paragraph_format.page_break_before = False
        legacy.add_runs(head, f"Вопрос {n}. {questions[n]}")
        legacy.bookmark(head, f"q{n:03d}", n)
        add_body(doc, (folder / f"{n}.txt").read_text(encoding="utf-8"))

    out = Path(out) if out else folder / f"{TITLES[code]}. Ответы на вопросы.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    if mode in {"pilot", "pilot2"}:
        name = "Пилот АДП — редакция 2.docx" if mode == "pilot2" else "Пилот АДП.docx"
        print(build("adp", [100, 5, 56, 29], ROOT / "Административная деятельность полиции/3. Новые ответы" / name))
    else:
        print(build(mode))
