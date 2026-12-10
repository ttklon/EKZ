#!/usr/bin/env python3
"""Аудит сокращённого комплекта: 149 ответов, не более 25 часов чтения.

Проверяются сохранность состава и перемешанного порядка, отсутствие списков
источников в DOCX, полное соответствие DOCX сокращённым Markdown-ответам,
отсутствие новых чисел и нормативных ссылок относительно исходных ответов,
а также лимит 150 000 слов при скорости 100 слов в минуту.
"""
from pathlib import Path
from zipfile import ZipFile
import collections
import hashlib
import importlib.util
import json
import re
import sys

from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '.work/answer_tools'
ORIG = ROOT / 'answers'
CONCISE = ROOT / 'answers_25h'
DOCX = ROOT / 'Административная деятельность полиции/3. Ответы на вопросы/Административная деятельность полиции. Ответы на вопросы 1–149.docx'
PLAN = TOOLS / 'shuffle_plan_149.json'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


base = load('audit25_builder121', TOOLS / 'build_docx_121.py')
builder = load('audit25_builder', TOOLS / 'build_docx_25h.py')
condenser = load('audit25_condenser', TOOLS / 'condense_answers_149.py')
WORD_RE = re.compile(r'\b\w+[\w-]*\b', re.U)
LETTER_RE = re.compile(r'[A-Za-zА-Яа-яЁё]+(?:[-–][A-Za-zА-Яа-яЁё]+)*')
NUMBER_RE = re.compile(r'\d+(?:[.,]\d+)*')
REF_RE = re.compile(r'\b(?:ст\.|ч\.|п\.|гл\.)\s*\d+[\d.,–-]*', re.I)


def words(text):
    return LETTER_RE.findall(text)


def units(text):
    return WORD_RE.findall(text)


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\xa0', ' ')).strip()


def main():
    errors = []
    questions = base.read_questions()
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    order = plan['order']
    if len(questions) != 149 or set(questions) != set(range(1, 150)):
        errors.append(('question-list', len(questions)))
    if sorted(order) != list(range(1, 150)) or len(order) != 149:
        errors.append(('shuffle-coverage', len(order)))

    original_files = {int(p.name[:3]): p for p in ORIG.glob('[0-9][0-9][0-9]-*.md')
                      if not p.name.endswith('-istochniki.md')}
    concise_files = {int(p.name[:3]): p for p in CONCISE.glob('[0-9][0-9][0-9]-answer.md')}
    if set(original_files) != set(range(1, 150)):
        errors.append(('original-answer-files', len(original_files)))
    if set(concise_files) != set(range(1, 150)):
        errors.append(('concise-answer-files', len(concise_files)))

    stats = {}
    total_original_numbers = total_original_refs = 0
    missing_numbers = missing_refs = 0
    source_md_count = 0
    for n in range(1, 150):
        original_path = original_files[n]
        concise_path = concise_files[n]
        original = original_path.read_text(encoding='utf-8')
        concise = concise_path.read_text(encoding='utf-8')
        original_title, original_rest = original.split('\n', 1)
        concise_title, concise_body = concise.split('\n', 1)
        expected_title = f'# Вопрос {n}. {questions[n]}'
        if original_title.strip() != expected_title:
            errors.append((n, 'original-title'))
        if concise_title.strip() != expected_title:
            errors.append((n, 'concise-title'))
        if not re.search(r'^## Источники$', original_rest, re.M):
            errors.append((n, 'original-sources-missing'))
        if re.search(r'^##\s+Источники\s*$', concise_body, re.M):
            errors.append((n, 'concise-sources-present'))
        if 'Файл репозитория:' in concise:
            errors.append((n, 'concise-source-list-present'))
        if re.search(r'https?://|\[[^]]+\]\([^)]*\)', concise, re.I):
            errors.append((n, 'external-link'))
        if any(ord(c) < 32 and c not in '\n\r\t' for c in concise):
            errors.append((n, 'control-characters'))
        original_body = re.split(r'\n##\s+Источники\s*\n', original_rest, maxsplit=1, flags=re.I)[0]
        original_norm = norm(original_body)
        concise_norm = norm(concise_body)
        original_headings = set(re.findall(r'^###\s+(.+)$', original_body, re.M))
        concise_headings = re.findall(r'^###\s+(.+)$', concise_body, re.M)
        if not concise_headings:
            errors.append((n, 'no-sections'))
        for heading in concise_headings:
            if heading not in original_headings:
                errors.append((n, 'new-section-heading', heading))
        # Все числа и нормативные ссылки должны происходить из исходного ответа.
        original_numbers = set(NUMBER_RE.findall(original_norm))
        concise_numbers = set(NUMBER_RE.findall(concise_norm))
        original_refs = {x.strip('.,') for x in REF_RE.findall(original_norm)}
        concise_refs = {x.strip('.,') for x in REF_RE.findall(concise_norm)}
        total_original_numbers += len(original_numbers)
        total_original_refs += len(original_refs)
        missing_numbers += len(original_numbers - concise_numbers)
        missing_refs += len(original_refs - concise_refs)
        if concise_numbers - original_numbers:
            errors.append((n, 'new-numbers', sorted(concise_numbers - original_numbers)[:20]))
        if concise_refs - original_refs:
            errors.append((n, 'new-legal-refs', sorted(concise_refs - original_refs)[:20]))
        # Каждый содержательный текстовый блок — дословный фрагмент исходника.
        for block_text in re.split(r'\n\s*\n', concise_body):
            block_text = block_text.strip()
            if not block_text or block_text.startswith('### ') or block_text.startswith('- '):
                continue
            for sentence in condenser.sentences(block_text):
                candidate = norm(sentence)
                if candidate in original_norm:
                    continue
                # В отобранных нумерованных действиях допускается только
                # новая последовательная нумерация, сам текст остаётся
                # дословным фрагментом исходного ответа.
                without_number = re.sub(r'^\d{1,2}\.\s+', '', candidate)
                if without_number not in original_norm:
                    errors.append((n, 'non-extractive-sentence', sentence[:140]))
                    break
        source_md = original_path.with_name(original_path.stem + '-istochniki.md')
        if source_md.is_file():
            source_md_count += 1
        else:
            errors.append((n, 'source-md-missing'))
        stats[n] = {
            'original_words': len(units(original_body)),
            'concise_words': len(units(concise_body)),
            'sections': len(concise_headings),
        }

    docx_info = {}
    reading_info = None
    if not DOCX.is_file():
        errors.append(('docx', 'missing'))
    else:
        doc = Document(DOCX)
        paragraphs = doc.paragraphs
        heads = [p for p in paragraphs
                 if p.style.name == 'Heading 1' and re.match(r'^Вопрос \d+\.', p.text.strip())]
        found = []
        for paragraph in heads:
            match = re.match(r'^Вопрос (\d+)\.\s*(.+)$', paragraph.text.strip())
            if not match:
                errors.append(('docx', 'bad-heading', paragraph.text[:100]))
                continue
            n = int(match.group(1))
            found.append(n)
            if match.group(2) != questions[n]:
                errors.append((n, 'docx-title'))
        if found != order:
            errors.append(('docx', 'question-order'))
        if len(heads) != 149:
            errors.append(('docx', 'question-count', len(heads)))
        bookmarks = [x.get(qn('w:name')) for x in doc.element.body.iter(qn('w:bookmarkStart'))]
        qbookmarks = [b for b in bookmarks if b and re.fullmatch(r'q\d{3}', b)]
        if qbookmarks != [f'q{n:03d}' for n in order]:
            errors.append(('docx', 'bookmarks', len(qbookmarks)))
        anchors = [x.get(qn('w:anchor')) for x in doc.element.body.iter(qn('w:hyperlink'))]
        if [a for a in anchors if a] != [f'q{n:03d}' for n in order]:
            errors.append(('docx', 'toc-links', len([a for a in anchors if a])))
        source_headings = [p.text for p in paragraphs
                           if p.style.name == 'Heading 2'
                           and p.text.strip() in {'Источники', 'Использованные источники'}]
        if source_headings:
            errors.append(('docx', 'source-headings-present', len(source_headings)))
        if any('Файл репозитория:' in p.text for p in paragraphs):
            errors.append(('docx', 'repository-listings-present'))
        if any('источники указаны после каждого ответа' in p.text for p in paragraphs):
            errors.append(('docx', 'old-source-note'))

        groups = {}
        current = None
        for paragraph in paragraphs:
            text = paragraph.text.strip()
            match = re.match(r'^Вопрос (\d+)\.', text)
            if paragraph.style.name == 'Heading 1' and match:
                current = int(match.group(1))
                groups[current] = []
            elif current is not None and text:
                groups[current].append(text)
        for n in range(1, 150):
            concise_body = concise_files[n].read_text(encoding='utf-8').split('\n', 1)[1]
            expected = words(concise_body)
            actual = words('\n'.join(groups.get(n, [])))
            if actual != expected:
                i = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b),
                         min(len(actual), len(expected)))
                errors.append((n, 'docx-text-mismatch', {
                    'index': i,
                    'docx': actual[max(0, i - 5):i + 8],
                    'md': expected[max(0, i - 5):i + 8],
                    'docx_words': len(actual),
                    'md_words': len(expected),
                }))
        answer_words = sum(len(units('\n'.join(groups.get(n, [])))) for n in range(1, 150))
        question_words = sum(len(units(p.text)) for p in heads)
        reading_words = answer_words + question_words
        reading_minutes = reading_words / 100
        hours = int(reading_minutes // 60)
        remaining = reading_minutes - hours * 60
        whole_minutes = int(remaining)
        seconds = round((remaining - whole_minutes) * 60)
        reading_info = {
            'words': reading_words,
            'answer_words': answer_words,
            'question_heading_words': question_words,
            'words_per_minute': 100,
            'minutes': reading_minutes,
            'hours': reading_minutes / 60,
            'duration': f'{hours} ч {whole_minutes:02d} мин {seconds:02d} с',
            'limit_words': 150000,
            'within_25_hours': reading_words <= 150000,
            'scope': 'заголовки 149 вопросов, сокращённые ответы, подзаголовки и их нумерация; без содержания и колонтитулов',
        }
        if reading_words > 150000:
            errors.append(('reading-limit', reading_words))
        with ZipFile(DOCX) as archive:
            bad = archive.testzip()
            if bad:
                errors.append(('docx', 'zip-corrupt', bad))
            xml = archive.read('word/document.xml')
            if xml.count(b'<w:bookmarkStart') < 149:
                errors.append(('docx', 'bookmarks-xml'))
            external = [name for name in archive.namelist()
                        if name.endswith('.rels') and b'TargetMode="External"' in archive.read(name)]
            if external:
                errors.append(('docx', 'external-relationships', external))
            footer_xml = b''.join(archive.read(name) for name in archive.namelist()
                                  if name.startswith('word/footer') and name.endswith('.xml'))
            if b'w:instrText' not in footer_xml:
                errors.append(('docx', 'page-number-field'))
        docx_info = {
            'path': str(DOCX.relative_to(ROOT)),
            'bytes': DOCX.stat().st_size,
            'sha256': hashlib.sha256(DOCX.read_bytes()).hexdigest(),
            'paragraphs': len(paragraphs),
            'questions': len(heads),
            'toc_links': len([a for a in anchors if a]),
            'bookmarks': len(qbookmarks),
            'source_sections': len(source_headings),
        }

    retention = {
        'unique_numbers_pct': round(100 * (total_original_numbers - missing_numbers) / total_original_numbers, 2),
        'unique_legal_refs_pct': round(100 * (total_original_refs - missing_refs) / total_original_refs, 2),
        'note': 'Доля уникальных чисел и нормативных ссылок исходных ответов, сохранённых в сокращённой редакции',
    }
    report = {
        'status': 'PASS' if not errors else 'FAIL',
        'errors': errors,
        'questions_in_list': len(questions),
        'answers_markdown': len(concise_files),
        'answers_docx': docx_info.get('questions', 0),
        'source_md_files_preserved': source_md_count,
        'reading': reading_info,
        'retention': retention,
        'docx': docx_info,
        'shuffle': {
            'blocks': len(plan['blocks']),
            'adjacent_same_block': plan['metrics']['adjacent_same_block'],
            'min_position_gap': plan['metrics']['min_position_gap'],
        },
        'word_stats': {
            'original_total': sum(v['original_words'] for v in stats.values()),
            'concise_total': sum(v['concise_words'] for v in stats.values()),
        },
    }
    (TOOLS / 'audit_report_25h.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
