#!/usr/bin/env python3
"""Независимая проверка комплекта из 149 ответов и итогового DOCX.

Проверяются файловый состав, репозиторное происхождение источников, сохранность
архивного текста 122–149 после чистки, отсутствие шаблонов и внешних ссылок,
тематическое перемешивание, полное соответствие DOCX основным текстам Markdown
и отсутствие списков источников в пользовательском документе.
"""
from pathlib import Path
from zipfile import ZipFile
import collections
import hashlib
import importlib.util
import json
import re
import statistics
import subprocess
import sys

from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '.work/answer_tools'
ANS = ROOT / 'answers'
DOCX = ROOT / 'Административная деятельность полиции/3. Ответы на вопросы/Административная деятельность полиции. Ответы на вопросы 1–149.docx'
PILOT = ROOT / 'Административная деятельность полиции/3. Новые ответы/Пилот АДП.docx'
PLAN = TOOLS / 'shuffle_plan_149.json'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


builder = load('builder_audit149', TOOLS / 'build_docx_121.py')
prepare = load('prepare_audit149', TOOLS / 'prepare_answers_149.py')


def words(text):
    return re.findall(r'[A-Za-zА-Яа-яЁё]+(?:[-–][A-Za-zА-Яа-яЁё]+)*', text)


def pilot_bounds():
    doc = Document(PILOT)
    result = {}
    current = None
    for paragraph in doc.paragraphs:
        match = re.match(r'Вопрос\s+(\d+)\.', paragraph.text.strip())
        if paragraph.style.name == 'Heading 1' and match:
            current = int(match.group(1))
            result[current] = []
        elif current is not None and paragraph.text.strip():
            result[current].append(paragraph.text.strip())
    return {n: len('\n'.join(lines)) for n, lines in result.items()}


def main():
    errors = []
    questions = builder.read_questions()
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    order = plan['order']
    if len(questions) != 149 or set(questions) != set(range(1, 150)):
        errors.append(('question-list', len(questions)))
    if sorted(order) != list(range(1, 150)) or len(order) != 149:
        errors.append(('shuffle-coverage', len(order)))

    # Независимый пересчёт блоков и интервалов.
    blocks = plan['blocks']
    flat = [n for block in blocks.values() for n in block['questions']]
    if sorted(flat) != list(range(1, 150)):
        errors.append(('block-coverage', len(flat)))
    block_of = {n: key for key, block in blocks.items() for n in block['questions']}
    sequence = [block_of[n] for n in order]
    if any(a == b for a, b in zip(sequence, sequence[1:])):
        errors.append(('shuffle-adjacent-blocks', [
            (i + 1, order[i], order[i + 1]) for i, (a, b) in enumerate(zip(sequence, sequence[1:])) if a == b
        ]))
    gaps_by_block = {}
    for key in blocks:
        positions = [i for i, block in enumerate(sequence) if block == key]
        gaps_by_block[key] = [b - a for a, b in zip(positions, positions[1:])]
    all_gaps = [gap for gaps in gaps_by_block.values() for gap in gaps]
    min_gap = min(all_gaps)
    if min_gap < 13:
        errors.append(('shuffle-min-gap', min_gap))
    if any(abs(a - b) == 1 for a, b in zip(order, order[1:])):
        errors.append(('shuffle-consecutive-original-numbers', [
            (a, b) for a, b in zip(order, order[1:]) if abs(a - b) == 1
        ]))

    files = {}
    for path in ANS.glob('[0-9][0-9][0-9]-*.md'):
        if not path.name.endswith('-istochniki.md'):
            files[int(path.name[:3])] = path
    if set(files) != set(range(1, 150)):
        errors.append(('answer-files', len(files), sorted(set(range(1, 150)) - set(files))))

    forbidden_heading = re.compile(
        r'^(?:главное(?:\s+для\s+запоминания)?|типичные\s+ошибки(?:\s+.*)?|'
        r'вопросы\s+(?:для\s+самопроверки|преподавателя).*|'
        r'примеры?(?:\s+для\s+ответа)?|памятка.*|как\s+запомнить.*)$', re.I)
    stats = {}
    md_tokens = {}
    source_sets = {}
    all_sources = set()
    for n in range(1, 150):
        path = files[n]
        text = path.read_text(encoding='utf-8')
        title, rest = text.split('\n', 1)
        if title.strip() != f'# Вопрос {n}. {questions[n]}':
            errors.append((n, 'title', title))
        if len(re.findall(r'^# Вопрос \d+\.', text, re.M)) != 1:
            errors.append((n, 'question heading count'))
        if not re.search(r'^## Источники$', text, re.M):
            errors.append((n, 'no sources'))
            continue
        body, sources = re.split(r'\n##\s+Источники\s*\n', rest, maxsplit=1, flags=re.I)
        headings = re.findall(r'^###\s+(.+)$', body, re.M)
        for heading in headings:
            if forbidden_heading.match(heading.strip()):
                errors.append((n, 'template heading', heading))
        if re.search(r'Главное для запоминания\.|вопросы\s+преподавателя|Сокращения в ответе:', body, re.I):
            errors.append((n, 'template phrase'))
        if re.search(r'https?://|\[[^]]+\]\([^)]*\)', text, re.I):
            errors.append((n, 'external link'))
        if re.search(r'Википеди', text, re.I):
            errors.append((n, 'wikipedia'))
        paths = re.findall(r'`([^`]+)`', sources)
        if len(paths) < 3:
            errors.append((n, 'too few sources', len(paths)))
        if len(paths) != len(set(paths)):
            errors.append((n, 'duplicate source path'))
        for source_path in paths:
            all_sources.add(source_path)
            if not source_path.startswith('Административная деятельность полиции/2. Источники/'):
                errors.append((n, 'outside ADP corpus', source_path))
            if not (ROOT / source_path).is_file():
                errors.append((n, 'missing source', source_path))
            if 'утратил силу' in source_path.lower() or 'исходные страницы' in source_path.lower():
                errors.append((n, 'outdated source selected', source_path))
        source_file = path.with_name(path.stem + '-istochniki.md')
        if not source_file.is_file():
            errors.append((n, 'missing source md'))
        else:
            source_md = source_file.read_text(encoding='utf-8')
            if source_md.count('Файл репозитория:') != len(paths):
                errors.append((n, 'source md count', source_md.count('Файл репозитория:'), len(paths)))
            for source_path in paths:
                if source_path not in source_md:
                    errors.append((n, 'source md path mismatch', source_path))
            if not source_md.startswith(f'# Источники к вопросу {n}\n'):
                errors.append((n, 'source md heading'))
        entries = re.findall(r'^(\d+)\.\s+', sources, re.M)
        if entries != [str(i) for i in range(1, len(entries) + 1)]:
            errors.append((n, 'source numbering'))
        if not re.search(r'^\*\*Нормативные правовые акты и судебная практика:\*\*$', sources, re.M):
            errors.append((n, 'no law sources'))
        if not re.search(r'^\*\*Учебные издания:\*\*$', sources, re.M):
            errors.append((n, 'no book sources'))
        chars = len(body.strip())
        stats[n] = {
            'chars': chars,
            'words': len(re.findall(r'\b\w+[\w-]*\b', body, re.U)),
            'headings': len(headings),
            'sources': len(paths),
        }
        if len(headings) < 2:
            errors.append((n, 'too few sections', len(headings)))
        md_tokens[n] = words(body)
        source_sets[n] = paths

    pilot = pilot_bounds()
    pilot_min = min(pilot.values())
    below = {n: v['chars'] for n, v in stats.items() if v['chars'] < pilot_min}
    if below:
        errors.append(('volume-below-pilot', below, pilot_min))

    # Повторное извлечение 122–149 из архивного DOCX в истории репозитория.
    archive_reproduction = {}
    try:
        subprocess.check_output(
            ['git', 'cat-file', '-e', f'{prepare.ARCHIVE_COMMIT}^{{commit}}'], cwd=ROOT)
        original = prepare.extract_original()
        lit = {int(k): v for k, v in json.loads(
            (TOOLS / 'literature_selection_122_149.json').read_text(encoding='utf-8')).items()}
        for n in range(122, 150):
            raw = f'# Вопрос {n}. {questions[n]}\n\n{prepare.to_markdown(original[n])}\n\n## Источники\n\n'
            title, body = prepare.fin.clean(raw)
            body = prepare.apply_repairs(n, body)
            actual_text = files[n].read_text(encoding='utf-8')
            actual_body = actual_text.split('\n', 1)[1].split('\n## Источники\n')[0].strip()
            if body != actual_body:
                errors.append((n, 'archive reproduction body mismatch'))
            laws, unmatched = prepare.extract_sources(body)
            if unmatched:
                errors.append((n, 'unmatched legal citations', sorted(set(unmatched))))
            entries = []
            seen = set()
            for record in laws:
                if any(record['stem'].startswith(prefix)
                       for prefix in prepare.EXCLUDE_SOURCES.get(n, set())):
                    continue
                if record['path'] not in seen:
                    entries.append({'path': record['path'], 'group': 'law'})
                    seen.add(record['path'])
            for source_path in prepare.MANUAL_LAW_SOURCES.get(n, []):
                if source_path not in seen:
                    entries.append({'path': source_path, 'group': 'law'})
                    seen.add(source_path)
            entries.append({'path': lit[n]['general']['path'], 'group': 'book'})
            if n in prepare.MANUAL_BOOK_SOURCES:
                for source_path in prepare.MANUAL_BOOK_SOURCES[n]:
                    entries.append({'path': source_path, 'group': 'book'})
            else:
                specific = lit[n]['specific']
                if specific:
                    entries.append({'path': specific[0]['path'], 'group': 'book'})
            unique = {}
            for entry in entries:
                unique[entry['path']] = entry
            expected_sources = prepare.fin.format_source_list(list(unique.values()))
            actual_sources = re.split(r'\n##\s+Источники\s*\n', actual_text, maxsplit=1, flags=re.I)[1].strip()
            if actual_sources != expected_sources:
                errors.append((n, 'archive reproduction sources mismatch'))
            archive_reproduction[n] = {
                'archive_chars': sum(len(text) for _, text in original[n]),
                'clean_chars': len(body),
                'sources': len(unique),
            }
    except Exception as exc:
        errors.append(('archive-reproduction', repr(exc)))

    docx_info = {}
    reading_info = None
    if not DOCX.is_file():
        errors.append(('docx', 'missing'))
    else:
        doc = Document(DOCX)
        paragraphs = doc.paragraphs
        heads = [
            p for p in paragraphs
            if p.style.name == 'Heading 1' and re.match(r'^Вопрос \d+\.', p.text.strip())
        ]
        found_numbers = []
        for paragraph in heads:
            match = re.match(r'^Вопрос (\d+)\.\s*(.+)$', paragraph.text.strip())
            if not match:
                errors.append(('docx', 'bad heading', paragraph.text[:100]))
                continue
            n = int(match.group(1))
            found_numbers.append(n)
            if match.group(2) != questions[n]:
                errors.append((n, 'docx title', match.group(2)))
        if found_numbers != order:
            errors.append(('docx', 'question order mismatch', found_numbers[:20], order[:20]))
        if len(heads) != 149:
            errors.append(('docx', 'question count', len(heads)))

        bookmarks = [x.get(qn('w:name')) for x in doc.element.body.iter(qn('w:bookmarkStart'))]
        qbookmarks = [b for b in bookmarks if b and re.fullmatch(r'q\d{3}', b)]
        if qbookmarks != [f'q{n:03d}' for n in order]:
            errors.append(('docx', 'bookmark order/count', len(qbookmarks)))
        anchors = [x.get(qn('w:anchor')) for x in doc.element.body.iter(qn('w:hyperlink'))]
        if [a for a in anchors if a] != [f'q{n:03d}' for n in order]:
            errors.append(('docx', 'toc links order/count', len([a for a in anchors if a])))
        if any(p.style.name == 'Heading 2' and p.text.strip() in {'Источники', 'Использованные источники'}
               for p in paragraphs):
            errors.append(('docx', 'source headings still present'))
        if any('Файл репозитория:' in p.text for p in paragraphs):
            errors.append(('docx', 'source repository listings still present'))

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
            actual = words('\n'.join(groups.get(n, [])))
            expected = md_tokens[n]
            if actual != expected:
                i = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b),
                         min(len(actual), len(expected)))
                errors.append((n, 'docx text mismatch', {
                    'index': i,
                    'docx': actual[max(0, i - 5):i + 8],
                    'md': expected[max(0, i - 5):i + 8],
                    'docx_words': len(actual),
                    'md_words': len(expected),
                }))
        answer_reading_words = sum(
            len(re.findall(r'\b\w+[\w-]*\b', '\n'.join(groups.get(n, [])), re.U))
            for n in range(1, 150)
        )
        question_heading_words = sum(
            len(re.findall(r'\b\w+[\w-]*\b', paragraph.text, re.U))
            for paragraph in heads
        )
        reading_words = answer_reading_words + question_heading_words
        reading_minutes = reading_words / 100
        reading_hours = int(reading_minutes // 60)
        reading_remaining_minutes = reading_minutes - reading_hours * 60
        reading_whole_minutes = int(reading_remaining_minutes)
        reading_seconds = round((reading_remaining_minutes - reading_whole_minutes) * 60)
        reading_info = {
            'words': reading_words,
            'answer_words': answer_reading_words,
            'question_heading_words': question_heading_words,
            'words_per_minute': 100,
            'minutes': reading_minutes,
            'hours': reading_minutes / 60,
            'duration': f'{reading_hours} ч {reading_whole_minutes:02d} мин {reading_seconds:02d} с',
            'scope': 'заголовки 149 вопросов, полные ответы, подзаголовки и их нумерация; без содержания и колонтитулов',
            'token_rule': 'числа считаются словами, дефисные слова — одним словом; Markdown-разметка не учитывается',
        }

        with ZipFile(DOCX) as archive:
            bad = archive.testzip()
            if bad:
                errors.append(('docx', 'zip corrupt', bad))
            xml = archive.read('word/document.xml')
            if xml.count(b'<w:bookmarkStart') < 149:
                errors.append(('docx', 'bookmarks xml'))
            external = []
            for name in archive.namelist():
                if name.endswith('.rels') and b'TargetMode="External"' in archive.read(name):
                    external.append(name)
            if external:
                errors.append(('docx', 'external relationships', external))
            footer_xml = b''.join(
                archive.read(name) for name in archive.namelist()
                if name.startswith('word/footer') and name.endswith('.xml'))
            if b'w:instrText' not in footer_xml:
                errors.append(('docx', 'page number field'))
        docx_info = {
            'path': str(DOCX.relative_to(ROOT)),
            'bytes': DOCX.stat().st_size,
            'sha256': hashlib.sha256(DOCX.read_bytes()).hexdigest(),
            'paragraphs': len(paragraphs),
            'questions': len(heads),
            'toc_links': len([a for a in anchors if a]),
            'bookmarks': len(qbookmarks),
            'source_sections': sum(
                1 for p in paragraphs
                if p.style.name == 'Heading 2' and p.text.strip() in {'Источники', 'Использованные источники'}),
        }

    chars = [v['chars'] for v in stats.values()]
    word_counts = [v['words'] for v in stats.values()]
    source_counts = [v['sources'] for v in stats.values()]
    report = {
        'status': 'PASS' if not errors else 'FAIL',
        'errors': errors,
        'questions_in_list': len(questions),
        'answers_markdown': len(files),
        'answers_docx': docx_info.get('questions', 0),
        'unique_source_files': len(all_sources),
        'chars': {
            'total': sum(chars), 'min': min(chars),
            'median': statistics.median(chars), 'max': max(chars),
        },
        'words': {
            'total': sum(word_counts), 'min': min(word_counts),
            'median': statistics.median(word_counts), 'max': max(word_counts),
        },
        'sources': {
            'total': sum(source_counts), 'min': min(source_counts),
            'median': statistics.median(source_counts), 'max': max(source_counts),
        },
        'pilot_chars': pilot,
        'pilot_min_chars': pilot_min,
        'new_answers_122_149': {
            'archive_commit': prepare.ARCHIVE_COMMIT,
            'archive_file': prepare.ARCHIVE_NAME,
            'reproduction': archive_reproduction,
        },
        'shuffle': {
            'blocks': len(blocks),
            'order': order,
            'block_sequence': sequence,
            'adjacent_same_block': sum(a == b for a, b in zip(sequence, sequence[1:])),
            'adjacent_consecutive_original_numbers': sum(abs(a - b) == 1 for a, b in zip(order, order[1:])),
            'min_position_gap': min_gap,
            'min_questions_between_same_block': min_gap - 1,
            'max_position_gap': max(all_gaps),
            'mean_position_gap': statistics.mean(all_gaps),
            'gaps_by_block': gaps_by_block,
        },
        'docx': docx_info,
        'reading': reading_info,
        'min_answers': {
            n: stats[n] for n, _ in sorted(stats.items(), key=lambda item: item[1]['chars'])[:5]
        },
        'max_answers': {
            n: stats[n] for n, _ in sorted(stats.items(), key=lambda item: item[1]['chars'], reverse=True)[:5]
        },
    }
    out = Path('/tmp/audit_report_149.json')
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    (TOOLS / 'audit_report_149.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in {
        'shuffle', 'new_answers_122_149', 'min_answers', 'max_answers',
    }}, ensure_ascii=False, indent=2))
    print('Shuffle metrics:', json.dumps({
        k: v for k, v in report['shuffle'].items() if k not in {'order', 'block_sequence', 'gaps_by_block'}
    }, ensure_ascii=False, indent=2))
    print('Archive answers:', len(archive_reproduction))
    print('Full report:', out)
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
