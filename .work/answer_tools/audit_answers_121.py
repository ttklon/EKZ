#!/usr/bin/env python3
"""Сквозная проверка Markdown-комплекта 1–121 и собранного DOCX.

Проверяются состав, заголовки, объём относительно пилота, отсутствие внешних
ссылок, существование файлов-источников, закладки содержания и сохранность
текста при переносе в Word.
"""
from pathlib import Path
from zipfile import ZipFile
import collections
import hashlib
import importlib.util
import json
import re
import statistics
import sys

from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
ANS = ROOT / 'answers'
QFILE = ROOT / 'Административная деятельность полиции/1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt'
DOCX = ROOT / 'Административная деятельность полиции/3. Ответы на вопросы/Административная деятельность полиции. Ответы на вопросы 1–121.docx'
PILOT = ROOT / 'Административная деятельность полиции/3. Новые ответы/Пилот АДП.docx'

spec = importlib.util.spec_from_file_location('builder', ROOT / '.work/answer_tools/build_docx_121.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def words(text):
    return re.findall(r'[A-Za-zА-Яа-яЁё]+(?:[-–][A-Za-zА-Яа-яЁё]+)*', text)


def pilot_bounds():
    d = Document(PILOT)
    result = {}
    current = None
    for p in d.paragraphs:
        m = re.match(r'Вопрос\s+(\d+)\.', p.text.strip())
        if p.style.name == 'Heading 1' and m:
            current = int(m.group(1))
            result[current] = []
        elif current is not None and p.text.strip():
            result[current].append(p.text.strip())
    return {n: len('\n'.join(lines)) for n, lines in result.items()}


def main():
    questions = builder.read_questions()
    files = builder.answer_files()
    errors = []
    stats = {}
    md_tokens = {}
    source_sets = {}
    forbidden_heading = re.compile(
        r'^(?:главное(?:\s+для\s+запоминания)?|типичные\s+ошибки.*|'
        r'вопросы\s+(?:для\s+самопроверки|преподавателя).*|примеры?(?::.*)?|'
        r'.*\bпамятка\b.*|как\s+запомнить.*)$', re.I)
    forbidden_text = [
        re.compile(r'Главное для запоминания\.', re.I),
        re.compile(r'вопросы\s+преподавателя', re.I),
    ]

    if len(questions) != 149 or set(questions) != set(range(1, 150)):
        errors.append(('question-list', len(questions), sorted(set(range(1, 150)) - set(questions))))
    all_sources = set()
    for n in range(1, 122):
        p = files[n]
        text = p.read_text(encoding='utf-8')
        title, rest = text.split('\n', 1)
        if title.strip() != f'# Вопрос {n}. {questions[n]}':
            errors.append((n, 'title', title))
        if len(re.findall(r'^# Вопрос \d+\.', text, re.M)) != 1:
            errors.append((n, 'question headings', len(re.findall(r'^# Вопрос \d+\.', text, re.M))))
        if not re.search(r'^## Источники$', text, re.M):
            errors.append((n, 'no sources'))
            continue
        body, sources = re.split(r'\n##\s+Источники\s*\n', rest, maxsplit=1, flags=re.I)
        heads = re.findall(r'^###\s+(.+)$', body, re.M)
        for h in heads:
            if forbidden_heading.match(h.strip()):
                errors.append((n, 'template heading', h))
        for pattern in forbidden_text:
            if pattern.search(body):
                errors.append((n, 'template phrase', pattern.pattern))
        if re.search(r'https?://|\[[^]]+\]\([^)]*\)', text, re.I):
            errors.append((n, 'external link'))
        if re.search(r'Википеди', text, re.I):
            errors.append((n, 'wikipedia'))
        paths = re.findall(r'`([^`]+)`', sources)
        if len(paths) < 3:
            errors.append((n, 'too few sources', len(paths)))
        for path in paths:
            all_sources.add(path)
            if not path.startswith('Административная деятельность полиции/2. Источники/'):
                errors.append((n, 'outside ADP corpus', path))
            if not (ROOT / path).is_file():
                errors.append((n, 'missing source', path))
        source_file = p.with_name(p.stem + '-istochniki.md')
        if not source_file.is_file():
            errors.append((n, 'missing source md', source_file.name))
        else:
            sf = source_file.read_text(encoding='utf-8')
            if sf.count('Файл репозитория:') != len(paths):
                errors.append((n, 'source file count', sf.count('Файл репозитория:'), len(paths)))
            for path in paths:
                if path not in sf:
                    errors.append((n, 'source file mismatch', path))
        entries = re.findall(r'^(\d+)\.\s+', sources, re.M)
        if entries != [str(i) for i in range(1, len(entries) + 1)]:
            errors.append((n, 'source numbering', entries))
        chars = len(body.strip())
        wc = len(re.findall(r'\b\w+[\w-]*\b', body, re.U))
        stats[n] = {
            'chars': chars,
            'words': wc,
            'headings': len(heads),
            'sources': len(paths),
            'law_sources': len(re.findall(r'Файл репозитория:', sources.split('**Учебные издания:**')[0])),
        }
        if stats[n]['headings'] < 2:
            errors.append((n, 'too few sections', stats[n]['headings']))
        if not re.search(r'^\*\*Нормативные правовые акты и судебная практика:\*\*$', sources, re.M):
            errors.append((n, 'no law source group'))
        if not re.search(r'^\*\*Учебные издания:\*\*$', sources, re.M):
            errors.append((n, 'no book source group'))
        md_tokens[n] = words(body + '\nИсточники\n' + sources)
        source_sets[n] = paths

    pilot = pilot_bounds()
    pilot_min = min(pilot.values())
    if min(v['chars'] for v in stats.values()) < pilot_min:
        errors.append(('volume', 'below pilot minimum', min(v['chars'] for v in stats.values()), pilot_min))

    docx_info = {}
    if not DOCX.is_file():
        errors.append(('docx', 'missing', str(DOCX)))
    else:
        d = Document(DOCX)
        paragraphs = d.paragraphs
        heads = [p for p in paragraphs if p.style.name == 'Heading 1' and re.match(r'^Вопрос \d+\.', p.text.strip())]
        if len(heads) != 121:
            errors.append(('docx', 'Heading 1 count', len(heads)))
        found_numbers = []
        for p in heads:
            m = re.match(r'^Вопрос (\d+)\.\s*(.+)$', p.text.strip())
            if not m:
                errors.append(('docx', 'bad heading', p.text[:100]))
                continue
            n = int(m.group(1))
            found_numbers.append(n)
            if m.group(2) != questions[n]:
                errors.append((n, 'docx title', m.group(2)))
        if found_numbers != list(range(1, 122)):
            errors.append(('docx', 'question order', found_numbers))
        bookmarks = [x.get(qn('w:name')) for x in d.element.body.iter(qn('w:bookmarkStart'))]
        qbookmarks = [b for b in bookmarks if b and re.fullmatch(r'q\d{3}', b)]
        if qbookmarks != [f'q{n:03d}' for n in range(1, 122)]:
            errors.append(('docx', 'bookmarks', len(qbookmarks), qbookmarks[:5], qbookmarks[-5:]))
        anchors = [x.get(qn('w:anchor')) for x in d.element.body.iter(qn('w:hyperlink'))]
        if [a for a in anchors if a] != [f'q{n:03d}' for n in range(1, 122)]:
            errors.append(('docx', 'toc links', len([a for a in anchors if a])))
        if sum(1 for p in paragraphs if p.style.name == 'Heading 2' and p.text.strip() == 'Источники') != 121:
            errors.append(('docx', 'source headings', sum(1 for p in paragraphs if p.style.name == 'Heading 2' and p.text.strip() == 'Источники')))
        groups = {}
        current = None
        for p in paragraphs:
            text = p.text.strip()
            m = re.match(r'^Вопрос (\d+)\.', text)
            if p.style.name == 'Heading 1' and m:
                current = int(m.group(1))
                groups[current] = []
            elif current is not None and text:
                groups[current].append(text)
        for n in range(1, 122):
            actual = words('\n'.join(groups.get(n, [])))
            expected = md_tokens[n]
            if actual != expected:
                i = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), min(len(actual), len(expected)))
                errors.append((n, 'docx text mismatch', {'index': i, 'docx': actual[max(0, i-5):i+8], 'md': expected[max(0, i-5):i+8], 'docx_words': len(actual), 'md_words': len(expected)}))
        with ZipFile(DOCX) as z:
            bad = z.testzip()
            if bad:
                errors.append(('docx', 'zip corrupt', bad))
            xml = z.read('word/document.xml')
            if xml.count(b'<w:bookmarkStart') < 121:
                errors.append(('docx', 'bookmarks xml'))
            external = []
            for name in z.namelist():
                if not name.endswith('.rels'):
                    continue
                data = z.read(name)
                if b'TargetMode="External"' in data:
                    external.append(name)
            if external:
                errors.append(('docx', 'external relationships', external))
            if b'w:instrText' not in z.read('word/footer1.xml'):
                errors.append(('docx', 'page number field'))
        docx_info = {
            'path': str(DOCX.relative_to(ROOT)),
            'bytes': DOCX.stat().st_size,
            'sha256': hashlib.sha256(DOCX.read_bytes()).hexdigest(),
            'paragraphs': len(paragraphs),
            'questions': len(heads),
            'toc_links': len(anchors),
            'bookmarks': len(qbookmarks),
        }

    chars = [v['chars'] for v in stats.values()]
    wc = [v['words'] for v in stats.values()]
    sc = [v['sources'] for v in stats.values()]
    report = {
        'status': 'PASS' if not errors else 'FAIL',
        'errors': errors,
        'questions_in_list': len(questions),
        'answers': len(stats),
        'unique_source_files': len(all_sources),
        'chars': {'total': sum(chars), 'min': min(chars), 'median': statistics.median(chars), 'max': max(chars)},
        'words': {'total': sum(wc), 'min': min(wc), 'median': statistics.median(wc), 'max': max(wc)},
        'sources': {'total': sum(sc), 'min': min(sc), 'median': statistics.median(sc), 'max': max(sc)},
        'pilot_chars': pilot,
        'pilot_min_chars': pilot_min,
        'docx': docx_info,
        'min_answers': {n: stats[n] for n, _ in sorted(stats.items(), key=lambda x: x[1]['chars'])[:5]},
        'max_answers': {n: stats[n] for n, _ in sorted(stats.items(), key=lambda x: x[1]['chars'], reverse=True)[:5]},
    }
    out = Path('/tmp/audit_report_121.json')
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
