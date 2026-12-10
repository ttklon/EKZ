#!/usr/bin/env python3
"""Проверка полного итогового DOCX АДП 1–149.

Главный критерий — полнота: весь текст полных исходных ответов, кроме явно
перечисленных прикладных алгоритмов вне профильных вопросов, должен дословно
присутствовать в DOCX. Лимит времени чтения не применяется.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import importlib.util
import json
import re
import sys

from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / '.work/answer_tools'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

spec = importlib.util.spec_from_file_location('final_builder', HERE / 'build_full_docx.py')
builder = importlib.util.module_from_spec(spec)
sys.modules['final_builder'] = builder
spec.loader.exec_module(builder)
base = builder.base

DOCX = builder.OUT
PLAN = TOOLS / 'shuffle_plan_149.json'
REPORT = HERE / 'audit_report.json'
WORD_RE = re.compile(r'\b\w+[\w-]*\b', re.U)
LETTER_RE = re.compile(r'[A-Za-zА-Яа-яЁё]+(?:[-–][A-Za-zА-Яа-яЁё]+)*')


def words(text):
    return WORD_RE.findall(text)


def match_words(text):
    # Номера разделов создаются при сборке и не входят в Markdown-исходник.
    return LETTER_RE.findall(text)


def main():
    errors = []
    questions = base.read_questions()
    files = builder.answer_files()
    order = json.loads(PLAN.read_text(encoding='utf-8'))['order']
    doc = Document(DOCX)
    paragraphs = doc.paragraphs

    heads = [p for p in paragraphs if p.style.name == 'Heading 1'
             and re.match(r'^Вопрос \d+\.', p.text.strip())]
    found = []
    for p in heads:
        match = re.match(r'^Вопрос (\d+)\.\s*(.+)$', p.text.strip())
        if not match:
            errors.append(('docx', 'bad question heading', p.text[:100]))
            continue
        n = int(match.group(1))
        found.append(n)
        if match.group(2) != questions[n]:
            errors.append((n, 'question title mismatch'))
    if found != order:
        errors.append(('docx', 'question order'))
    if len(heads) != 149:
        errors.append(('docx', 'question count', len(heads)))

    bookmarks = [x.get(qn('w:name')) for x in doc.element.body.iter(qn('w:bookmarkStart'))]
    qbookmarks = [b for b in bookmarks if b and re.fullmatch(r'q\d{3}', b)]
    if qbookmarks != [f'q{n:03d}' for n in order]:
        errors.append(('docx', 'bookmarks', len(qbookmarks)))
    anchors = [x.get(qn('w:anchor')) for x in doc.element.body.iter(qn('w:hyperlink'))]
    if [a for a in anchors if a] != [f'q{n:03d}' for n in order]:
        errors.append(('docx', 'toc links'))
    if any(p.text.strip() in {'Источники', 'Использованные источники'} for p in paragraphs):
        errors.append(('docx', 'source sections present'))
    if any('Файл репозитория:' in p.text for p in paragraphs):
        errors.append(('docx', 'source repository listings present'))

    groups = {}
    current = None
    for p in paragraphs:
        text = p.text.strip()
        match = re.match(r'^Вопрос (\d+)\.', text)
        if p.style.name == 'Heading 1' and match:
            current = int(match.group(1))
            groups[current] = []
        elif current is not None and text:
            groups[current].append(text)

    expected_by_question = {}
    source_full_words = 0
    retained_source_words = 0
    removed_source_words = 0
    source_sections = 0
    final_sections = 0
    for n in range(1, 150):
        full_blocks, _ = base.parse_markdown(files[n], questions[n], n)
        filtered, removed = builder.filtered_blocks(n, questions[n], files[n])
        expected_by_question[n] = match_words('\n'.join(value for _kind, value in filtered))
        actual = match_words('\n'.join(groups.get(n, [])))
        if actual != expected_by_question[n]:
            i = next((i for i, (a, b) in enumerate(zip(actual, expected_by_question[n]))
                      if a != b), min(len(actual), len(expected_by_question[n])))
            errors.append((n, 'docx text mismatch', {
                'index': i,
                'docx': actual[max(0, i - 5):i + 8],
                'expected': expected_by_question[n][max(0, i - 5):i + 8],
            }))
        source_full_words += sum(len(words(v)) for _k, v in full_blocks)
        retained_source_words += sum(len(words(v)) for _k, v in filtered)
        removed_source_words += sum(x['words'] for x in removed)
        source_sections += sum(1 for k, _v in full_blocks if k == 'heading')
        final_sections += sum(1 for k, _v in filtered if k == 'heading')

    answer_reading_words = sum(len(words('\n'.join(groups.get(n, [])))) for n in range(1, 150))
    question_heading_words = sum(len(words(p.text)) for p in heads)
    reading_words = answer_reading_words + question_heading_words
    minutes = reading_words / 100
    hours = int(minutes // 60)
    rem = minutes - hours * 60
    whole_minutes = int(rem)
    seconds = round((rem - whole_minutes) * 60)

    with ZipFile(DOCX) as archive:
        bad = archive.testzip()
        if bad:
            errors.append(('docx', 'zip corrupt', bad))
        xml = archive.read('word/document.xml')
        if xml.count(b'<w:bookmarkStart') < 149:
            errors.append(('docx', 'bookmarks xml'))
        footer_xml = b''.join(archive.read(name) for name in archive.namelist()
                              if name.startswith('word/footer') and name.endswith('.xml'))
        if b'w:instrText' not in footer_xml:
            errors.append(('docx', 'page-number field'))

    removed = builder.build_report if False else json.loads(
        (HERE / 'build_report.json').read_text(encoding='utf-8'))['removed_algorithm_sections']
    report = {
        'status': 'PASS' if not errors else 'FAIL',
        'errors': errors,
        'criterion': 'полнота юридического содержания; ограничение 25 часов не применяется',
        'questions': len(heads),
        'source_answers': len(files),
        'source_sections': source_sections,
        'final_sections': final_sections,
        'source_full_words_without_question_headings': source_full_words,
        'retained_source_words_without_question_headings': retained_source_words,
        'removed_algorithm_words': removed_source_words,
        'removed_algorithm_sections': removed,
        'reading': {
            'words': reading_words,
            'answer_words': answer_reading_words,
            'question_heading_words': question_heading_words,
            'words_per_minute': 100,
            'minutes': minutes,
            'hours': minutes / 60,
            'duration': f'{hours} ч {whole_minutes:02d} мин {seconds:02d} с',
            'scope': 'заголовки 149 вопросов, полные ответы, подзаголовки и их нумерация; без содержания и колонтитулов',
            'token_rule': 'числа считаются словами, дефисные слова — одним словом; Markdown-разметка не учитывается',
        },
        'docx': {
            'path': str(DOCX.relative_to(ROOT)),
            'bytes': DOCX.stat().st_size,
            'sha256': hashlib.sha256(DOCX.read_bytes()).hexdigest(),
            'paragraphs': len(paragraphs),
            'questions': len(heads),
            'toc_links': len([a for a in anchors if a]),
            'bookmarks': len(qbookmarks),
            'source_sections': 0,
        },
        'shuffle': {
            'blocks': len(json.loads(PLAN.read_text(encoding='utf-8'))['blocks']),
            'adjacent_same_block': json.loads(PLAN.read_text(encoding='utf-8'))['metrics']['adjacent_same_block'],
        },
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
