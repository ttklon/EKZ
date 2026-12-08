#!/usr/bin/env python3
"""Build a searchable corpus from source files in the repository.

Usage:
  build_corpus.py add "Административная деятельность полиции"
  build_corpus.py search "проверка документов" --discipline "Административная деятельность полиции" --limit 20
  build_corpus.py show 123 --start 0 --length 20000
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

import fitz
from bs4 import BeautifulSoup
from charset_normalizer import from_bytes
from docx import Document

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / '.work' / 'corpus.sqlite'
TEXT_EXTENSIONS = {'.txt', '.md', '.html', '.htm', '.pdf', '.docx', '.doc', '.xls', '.xlsx', '.json'}
SKIP_NAMES = {'Контрольные суммы SHA-256.txt', '.gitkeep'}

SCHEMA = """
PRAGMA journal_mode=OFF;
PRAGMA synchronous=OFF;
PRAGMA temp_store=FILE;
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    sha256 TEXT UNIQUE,
    size INTEGER,
    text TEXT,
    pages INTEGER,
    status TEXT
);
CREATE TABLE IF NOT EXISTS paths (
    id INTEGER PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    discipline TEXT,
    kind TEXT,
    path TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS paths_source ON paths(source_id);
CREATE INDEX IF NOT EXISTS paths_discipline ON paths(discipline, kind);
CREATE VIRTUAL TABLE IF NOT EXISTS sources_fts USING fts5(
    text,
    content='sources',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
"""


def kind_for(path):
    value = str(path)
    if '1. Нормативные правовые акты' in value:
        return 'НПА'
    if '2. Судебная практика' in value:
        return 'Судебная практика'
    if '3. Учебная литература' in value:
        return 'Учебная литература'
    if '4. Научные материалы' in value:
        return 'Научные материалы'
    if '5. Эмпирические материалы' in value:
        return 'Эмпирические материалы'
    if '0. Загружено пользователем' in value:
        return 'Загружено пользователем'
    if 'Реестр источников' in value or 'по вопросам' in value or 'Контрольные суммы' in value:
        return 'Служебное'
    return 'Прочее'


def normalize_text(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\x00', '')
    text = text.replace('\u00a0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r' *\n *', '\n', text)
    text = re.sub(r'\n{4,}', '\n\n\n', text)
    return text.strip()


def extract_txt(path):
    data = path.read_bytes()
    result = from_bytes(data).best()
    if result is None:
        return data.decode('utf-8', errors='replace')
    return str(result)


def extract_html(path):
    soup = BeautifulSoup(path.read_bytes(), 'lxml')
    for tag in soup(['script', 'style', 'noscript', 'svg']):
        tag.decompose()
    return soup.get_text('\n', strip=True)


def extract_pdf(path):
    document = fitz.open(path)
    chunks = []
    empty_pages = 0
    for index, page in enumerate(document):
        text = page.get_text('text', sort=True)
        if len(text.strip()) < 40:
            empty_pages += 1
        chunks.append(f'\n\n=== СТРАНИЦА {index + 1} ===\n{text}')
    pages = len(document)
    document.close()
    status = 'ok' if empty_pages == 0 else f'no_text_pages:{empty_pages}/{pages}'
    return '\n'.join(chunks), pages, status


def extract_docx(path):
    document = Document(path)
    chunks = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            chunks.append(paragraph.text)
    for table in document.tables:
        for row in table.rows:
            chunks.append(' | '.join(cell.text for cell in row.cells))
    return '\n'.join(chunks), 0, 'ok'


def extract(path):
    extension = path.suffix.lower()
    if extension == '.pdf':
        return extract_pdf(path)
    if extension in {'.html', '.htm'}:
        return extract_html(path), 0, 'ok'
    if extension == '.docx':
        return extract_docx(path)
    if extension in {'.txt', '.md', '.json'}:
        return extract_txt(path), 0, 'ok'
    return '', 0, 'unsupported_extension'


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.executescript(SCHEMA)
    return connection


def add_discipline(name):
    folder = ROOT / name / '2. Источники'
    if not folder.is_dir():
        raise SystemExit(f'No sources folder: {folder}')
    files = []
    for current, dirs, names in os.walk(folder):
        for filename in names:
            path = Path(current) / filename
            if filename in SKIP_NAMES:
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            files.append(path)
    files.sort()
    connection = connect()
    start = time.monotonic()
    added = 0
    mapped = 0
    for number, path in enumerate(files, 1):
        relative = str(path.relative_to(ROOT))
        if connection.execute('SELECT 1 FROM paths WHERE path = ?', (relative,)).fetchone():
            continue
        try:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            row = connection.execute('SELECT id FROM sources WHERE sha256 = ?', (digest,)).fetchone()
            if row:
                source_id = row[0]
            else:
                text, pages, status = extract(path)
                text = normalize_text(text)
                cursor = connection.execute(
                    'INSERT INTO sources(sha256, size, text, pages, status) VALUES (?, ?, ?, ?, ?)',
                    (digest, len(data), text, pages, status),
                )
                source_id = cursor.lastrowid
                added += 1
            connection.execute(
                'INSERT OR IGNORE INTO paths(source_id, discipline, kind, path) VALUES (?, ?, ?, ?)',
                (source_id, name, kind_for(path), relative),
            )
            mapped += 1
            if added:
                connection.execute('INSERT INTO sources_fts(rowid, text) VALUES (?, ?)', (source_id, connection.execute('SELECT text FROM sources WHERE id=?',(source_id,)).fetchone()[0]))
            if number % 25 == 0:
                connection.commit()
                print(f'{number}/{len(files)} files; new texts={added}; mapped={mapped}; elapsed={time.monotonic()-start:.0f}s', flush=True)
        except Exception as error:
            print(f'ERROR {relative}: {error}', file=sys.stderr, flush=True)
            try:
                connection.execute(
                    'INSERT OR IGNORE INTO sources(sha256, size, text, pages, status) VALUES (?, ?, ?, ?, ?)',
                    (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_size, '', 0, f'error:{type(error).__name__}'),
                )
                source_id = connection.execute('SELECT id FROM sources WHERE sha256=?', (hashlib.sha256(path.read_bytes()).hexdigest(),)).fetchone()[0]
                connection.execute('INSERT OR IGNORE INTO paths(source_id, discipline, kind, path) VALUES (?, ?, ?, ?)', (source_id, name, kind_for(path), relative))
            except Exception:
                pass
    connection.commit()
    print('Rebuilding FTS index...', flush=True)
    connection.execute("INSERT INTO sources_fts(sources_fts) VALUES('rebuild')")
    connection.commit()
    connection.close()
    print(f'Done: {len(files)} files; new texts={added}; mapped={mapped}; elapsed={time.monotonic()-start:.0f}s')


def search(query, discipline=None, kind=None, limit=20):
    connection = connect()
    sql = '''
        SELECT s.id, p.discipline, p.kind, p.path, s.pages, s.status,
               snippet(sources_fts, 0, '【', '】', ' … ', 45) AS snippet,
               bm25(sources_fts) AS rank
        FROM sources_fts
        JOIN sources s ON s.id = sources_fts.rowid
        JOIN paths p ON p.source_id = s.id
        WHERE sources_fts MATCH ?
    '''
    params = [query]
    if discipline:
        sql += ' AND p.discipline = ?'
        params.append(discipline)
    if kind:
        sql += ' AND p.kind = ?'
        params.append(kind)
    sql += ' ORDER BY rank LIMIT ?'
    params.append(limit)
    try:
        rows = connection.execute(sql, params).fetchall()
    except sqlite3.OperationalError as error:
        print('Search syntax error:', error)
        return
    for row in rows:
        print(f'\nID={row[0]} | {row[1]} | {row[2]} | pages={row[4]} | {row[5]}\n{row[3]}\n{row[6]}')
    print(f'\nResults: {len(rows)}')
    connection.close()


def show(source_id, start, length, output=None):
    connection = connect()
    row = connection.execute('SELECT text, pages, status FROM sources WHERE id=?', (source_id,)).fetchone()
    if not row:
        raise SystemExit('Source not found')
    text = row[0][start:start + length]
    if output:
        Path(output).write_text(text, encoding='utf-8')
        print(f'Wrote {len(text)} characters to {output}; pages={row[1]}; status={row[2]}')
    else:
        print(text)
        print(f'\n--- source pages={row[1]}; status={row[2]}; total chars={len(row[0])}; shown={start}:{start+len(text)} ---')
    connection.close()


def stats():
    connection = connect()
    for row in connection.execute('SELECT p.discipline, p.kind, COUNT(*), SUM(LENGTH(s.text)) FROM paths p JOIN sources s ON s.id=p.source_id GROUP BY p.discipline, p.kind ORDER BY p.discipline, p.kind'):
        print(row)
    print('sources:', connection.execute('SELECT COUNT(*) FROM sources').fetchone()[0])
    print('paths:', connection.execute('SELECT COUNT(*) FROM paths').fetchone()[0])
    print('db bytes:', DB_PATH.stat().st_size)
    connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    add = sub.add_parser('add')
    add.add_argument('discipline')
    search_parser = sub.add_parser('search')
    search_parser.add_argument('query')
    search_parser.add_argument('--discipline')
    search_parser.add_argument('--kind')
    search_parser.add_argument('--limit', type=int, default=20)
    show_parser = sub.add_parser('show')
    show_parser.add_argument('id', type=int)
    show_parser.add_argument('--start', type=int, default=0)
    show_parser.add_argument('--length', type=int, default=20000)
    show_parser.add_argument('--output')
    sub.add_parser('stats')
    args = parser.parse_args()
    if args.command == 'add':
        add_discipline(args.discipline)
    elif args.command == 'search':
        search(args.query, args.discipline, args.kind, args.limit)
    elif args.command == 'show':
        show(args.id, args.start, args.length, args.output)
    elif args.command == 'stats':
        stats()
