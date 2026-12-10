#!/usr/bin/env python3
"""Извлекает ответы 1–121 из исходного подробного документа, добавляет
текущие новые редакции 5, 28, 29, 56, 100 и формирует Markdown-комплект.
Списки источников добавляются отдельно скриптом build_sources_121.py.
"""
from pathlib import Path
from docx import Document
from io import BytesIO
import re, json, subprocess

ROOT = Path(__file__).resolve().parents[2]
ADP = ROOT / 'Административная деятельность полиции'
QFILE = ADP / '1. Примерный перечень вопросов/Примерный перечень вопросов к экзамену по административной деятельности полиции России.txt'
ORIGINAL = ROOT / '.work/original_answers_111/АДП подробный экзамен (1).docx'
# Исходный подробный ответ сохранён в архивном коммите 7d4ed6c; рабочие
# каталоги могут содержать только новый комплект, поэтому предусмотрен
# запуск без локальной копии старого DOCX.
ARCHIVE_COMMIT = '7d4ed6cca59b6444b8b7a65053b5ddc1d1e12ca6'
ARCHIVE_NAME = 'АДП подробный экзамен (1).docx'
NEW = ADP / '3. Новые ответы'
OUT = ROOT / 'answers'
OUT.mkdir(exist_ok=True)


def open_original():
    if ORIGINAL.is_file():
        return Document(ORIGINAL)
    data = subprocess.check_output(
        ['git', 'show', f'{ARCHIVE_COMMIT}:{ARCHIVE_NAME}'], cwd=ROOT)
    return Document(BytesIO(data))


def read_questions():
    text = QFILE.read_text(encoding='utf-8-sig').replace('\r\n','\n').replace('\r','\n')
    result, cur = {}, None
    for raw in text.split('\n'):
        line = raw.strip()
        m = re.match(r'^(\d+)\.\s*(.*)$', line)
        if m:
            cur = int(m.group(1)); result[cur] = m.group(2).strip()
        elif cur is not None and line:
            result[cur] += ' ' + line
    clean = {}
    for n,t in result.items():
        t = re.sub(r'\s+', ' ', t).strip()
        # В исходном PDF в конец отдельных формулировок попали номера страниц.
        t = re.sub(r'\s+\d{2,3}$', '', t)
        clean[n] = t
    return clean


def extract_original():
    d = open_original()
    answers, cur = {}, None
    for p in d.paragraphs:
        t = p.text.strip()
        m = re.match(r'^Вопрос\s+(\d+)\.\s*(.+)$', t)
        if p.style.name == 'Heading 1' and m:
            cur = int(m.group(1)); answers[cur] = []
            continue
        if cur is None or not t:
            continue
        if p.style.name == 'Heading 2':
            answers[cur].append(('heading', t))
        else:
            answers[cur].append(('text', t))
    return answers


def extract_new(n):
    p = NEW / f'{n}.txt'
    if not p.exists(): return None
    lines = p.read_text(encoding='utf-8-sig').replace('\r\n','\n').split('\n')
    blocks, buf = [], []
    def flush():
        if buf:
            blocks.append(('text', re.sub(r'\s+', ' ', ' '.join(buf)).strip()))
            buf.clear()
    for raw in lines:
        line = raw.strip()
        if not line:
            flush(); continue
        m = re.fullmatch(r'\*\*(.+?)\*\*', line)
        if m:
            flush(); blocks.append(('heading', m.group(1).strip()))
        else:
            buf.append(line)
    flush()
    return blocks

TRANSLIT = {
    'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'e','ж':'zh','з':'z','и':'i','й':'y',
    'к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f',
    'х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
}

def slugify(title, n):
    # Короткое, но узнаваемое имя файла.
    s = ''.join(TRANSLIT.get(ch, ch) for ch in title.lower())
    words = re.findall(r'[a-z0-9]+', s)
    stop = {'i','v','vo','na','po','o','ob','ot','s','so','dlya','ee','ee','kak','pri','k','iz','u','a'}
    words = [w for w in words if w not in stop]
    slug = '-'.join(words[:7])[:70].strip('-')
    return f'{n:03d}-{slug or "vopros"}'


def to_markdown(blocks):
    out = []
    for kind, text in blocks:
        text = text.replace('\xa0',' ')
        text = re.sub(r'[ \t]+', ' ', text).strip()
        if not text: continue
        if kind == 'heading':
            # Не дублируем служебные номера разделов в оглавлении Word.
            out.append('### ' + text)
        elif re.match(r'^[–—-]\s*\t?', text):
            text = re.sub(r'^[–—-]\s*\t?', '', text)
            out.append('- ' + text)
        else:
            out.append(text)
    return '\n\n'.join(out)

questions = read_questions()
original = extract_original()
assert all(n in original for n in range(1,122)), [n for n in range(1,122) if n not in original]
index = {}
for n in range(1,122):
    blocks = extract_new(n) or original[n]
    slug = slugify(questions[n], n)
    # slug сохраняется между запусками
    index[n] = {'slug': slug, 'title': questions[n],
                'source': 'new' if (NEW / f'{n}.txt').exists() else 'original'}
    md = f'# Вопрос {n}. {questions[n]}\n\n{to_markdown(blocks)}\n\n## Источники\n\n'
    (OUT / f'{slug}.md').write_text(md, encoding='utf-8')
    (OUT / f'{slug}-istochniki.md').write_text(
        f'# Источники к вопросу {n}\n\n{questions[n]}\n\n', encoding='utf-8')
(OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
print('Создано ответов:', len(index))
print('Новые редакции:', [n for n,v in index.items() if v['source']=='new'])
print('Из исходного подробного документа:', len(index)-sum(v['source']=='new' for v in index.values()))
