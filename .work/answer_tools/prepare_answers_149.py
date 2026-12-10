#!/usr/bin/env python3
"""Подготовка недостающих ответов 122–149 из архивного полного исходника.

Содержание берётся из полного варианта ответов, ранее переданного пользователем
и сохранённого в истории репозитория. Далее применяются те же правила чистки,
что и для ответов 1–121: удаляются учебные шаблоны, примеры разносятся по темам,
а ссылки на акты, отсутствующие в разрешённом корпусе, заменяются ссылками на
нормы КоАП РФ и другие имеющиеся в репозитории материалы.
"""
from pathlib import Path
from docx import Document
from io import BytesIO
import importlib.util
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / '.work/answer_tools'
ANS = ROOT / 'answers'
ARCHIVE_COMMIT = '7d4ed6cca59b6444b8b7a65053b5ddc1d1e12ca6'
ARCHIVE_NAME = 'АДП подробный экзамен (1).docx'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load_module('builder149', TOOLS / 'build_docx_121.py')
fin = load_module('fin149', TOOLS / 'finalize_answers_121.py')
sys.path.insert(0, str(TOOLS))
from repository_sources_121 import extract_sources

TRANSLIT = {
    'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'e','ж':'zh','з':'z','и':'i','й':'y',
    'к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f',
    'х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
}

# Точечные замены для актов, которых нет в разрешённом корпусе. Нормы КоАП РФ,
# учебник и профильные акты, на которые опираются ответы, в репозитории есть.
REPAIRS = {
    122: [
        ('; Кодекс торгового мореплавания Российской Федерации от 30.04.1999 № 81-ФЗ.',
         '; иными актами, регулирующими морские перевозки.'),
        ('Обратите внимание: ст. 11.18 (безбилетный проезд) и ст. 11.19 (провоз ручной клади) утратили силу (Федеральный закон от 01.07.2021 № 283-ФЗ).',
         'Обратите внимание: в действующей редакции КоАП РФ ст. 11.18 (безбилетный проезд) и ст. 11.19 (провоз ручной клади) отсутствуют.'),
    ],
    125: [
        ('- Закон Российской Федерации от 21.02.1992 № 2395-1 «О недрах»; Федеральный закон от 27.12.2018 № 498-ФЗ «Об ответственном обращении с животными и о внесении изменений в отдельные законодательные акты Российской Федерации».',
         '- Законодательство о недрах и об ответственном обращении с животными — в части, необходимой для применения бланкетных норм главы 8 КоАП РФ.'),
    ],
    127: [
        ('- Жилищный кодекс Российской Федерации от 29.12.2004 № 188-ФЗ; Закон Российской Федерации от 21.02.1992 № 2395-1 «О недрах»; Федеральный закон от 25.06.2002 № 73-ФЗ «Об объектах культурного наследия (памятниках истории и культуры) народов Российской Федерации».',
         '- Иные федеральные законы, регулирующие отношения собственности, жилищный фонд и объекты культурного наследия, — в части, необходимой для применения главы 7 КоАП РФ.'),
    ],
    128: [
        ('- Федеральный закон от 08.08.2001 № 129-ФЗ «О государственной регистрации юридических лиц и индивидуальных предпринимателей».',
         '- Законодательство о государственной регистрации юридических лиц и индивидуальных предпринимателей — в части, необходимой для применения ст. 14.1 КоАП РФ.'),
    ],
    129: [
        ('- Частные охранные организации: сотрудники охраны торговых объектов задерживают лицо на месте и незамедлительно передают полиции (Закон Российской Федерации от 11.03.1992 № 2487-1 «О частной детективной и охранной деятельности в Российской Федерации»).',
         '- Частные охранные организации: оказывают содействие правоохранительным органам в обеспечении правопорядка, в том числе в местах оказания охранных услуг и на прилегающих территориях; взаимодействие с органами внутренних дел строится непосредственно или через объединения частных охранных организаций (по учебной литературе).'),
    ],
    142: [
        ('- Религиозные обряды и церемонии: их проведение регулирует Федеральный закон от 26.09.1997 № 125-ФЗ «О свободе совести и о религиозных объединениях» — так сказано в ч. 2 ст. 1 Закона № 54-ФЗ.',
         '- Религиозные обряды и церемонии: на них не распространяется Закон № 54-ФЗ (ч. 2 ст. 1); при их организации учитывается специальное правовое регулирование.'),
        ('- Регулирование: Федеральный закон от 26.09.1997 № 125-ФЗ «О свободе совести и о религиозных объединениях» (отсылка — в ч. 2 ст. 1 Закона № 54-ФЗ). Религиозные обряды и церемонии, проводимые в общественных местах, требующие мер по обеспечению общественного порядка, проводятся по правилам для публичных мероприятий (учебное положение).',
         '- Регулирование: религиозные обряды и церемонии имеют специальное правовое регулирование; Закон № 54-ФЗ применяется с учётом исключения, установленного ч. 2 его ст. 1 (учебное положение).'),
    ],
    146: [
        (' Он заменил приказ МВД России от 15.08.2011 № 942.',
         ' Порядок применяется при привлечении указанных сотрудников к выполнению обязанностей полиции.'),
    ],
    147: [
        ('Перечень Правительства утверждён распоряжением от 12.04.2020 № 975-р. В п. 1 ч. 2 ст. 28.3 статьи 20.6.1 нет. Поэтому право сотрудника полиции составить протокол проверяют по этому перечню.',
         'В п. 1 ч. 2 ст. 28.3 статьи 20.6.1 нет. Поэтому право сотрудника полиции составить протокол проверяется по перечню должностных лиц, установленному Правительством Российской Федерации, и ведомственным актам.'),
    ],
}
for n in (148, 149):
    REPAIRS.setdefault(n, []).append(
        ('Закон № 114-ФЗ', 'Закон о противодействии экстремистской деятельности'))

MANUAL_LAW_SOURCES = {
    123: ['Административная деятельность полиции/2. Источники/1. Нормативные правовые акты/7. Приказы МВД России/Приказ МВД России № 1022, Минтранса России № 487 от 27.12.2013 Наряды полиции в поездах (действующая редакция).pdf'],
    148: ['Административная деятельность полиции/2. Источники/1. Нормативные правовые акты/5. Указы Президента РФ/Концепция противодействия терроризму в РФ (утв. Президентом РФ 05.10.2009).pdf'],
}

# Профильное учебное издание подбирается по действительному содержанию ответа.
# Автоматическая оценка близости слов не используется там, где она даёт ложную
# тематическую связь (например, транспортные составы и хулиганство).
MANUAL_BOOK_SOURCES = {
    122: ['Административная деятельность полиции/2. Источники/3. Учебная литература/Тепляков и др. Актуальные вопросы деятельности подразделений по обеспечению безопасности на…. Курс лекций. ДВЮИ МВД, 2021.pdf'],
    125: ['Административная деятельность полиции/2. Источники/3. Учебная литература/Странцов, Смышляев. Обеспечение экологического правопорядка в деятельности органов…. Учебное пособие. БЮИ МВД, 2020.pdf'],
    148: ['Административная деятельность полиции/2. Источники/3. Учебная литература/Демин и др. Противодействие экстремистской деятельности, создающей…. Курс лекций. Академия управления МВД, 2021.pdf'],
}

# Ложные срабатывания автоматического разрешения одинаковых номеров актов.
EXCLUDE_SOURCES = {
    136: {'ФЗ от 15.08.1996 № 114-ФЗ', 'ФЗ от 05.12.2005 № 154-ФЗ'},
    142: {'ФЗ от 05.12.2005 № 154-ФЗ'},
    143: {'ФЗ от 05.12.2005 № 154-ФЗ', 'ФЗ от 22.05.2003 № 54-ФЗ'},
    144: {'ФЗ от 05.12.2005 № 154-ФЗ'},
    148: {'ФЗ от 15.08.1996 № 114-ФЗ'},
    149: {'ФЗ от 15.08.1996 № 114-ФЗ'},
}


def slugify(title, n):
    s = ''.join(TRANSLIT.get(ch, ch) for ch in title.lower())
    words = re.findall(r'[a-z0-9]+', s)
    stop = {'i','v','vo','na','po','o','ob','ot','s','so','dlya','ee','kak','pri','k','iz','u','a'}
    words = [w for w in words if w not in stop]
    return f'{n:03d}-' + ('-'.join(words[:7])[:70].strip('-') or 'vopros')


def to_markdown(blocks):
    out = []
    for kind, text in blocks:
        text = text.replace('\xa0', ' ')
        text = re.sub(r'[ \t]+', ' ', text).strip()
        if not text:
            continue
        if kind == 'heading':
            out.append('### ' + text)
        elif re.match(r'^[–—-]\s*\t?', text):
            out.append('- ' + re.sub(r'^[–—-]\s*\t?', '', text))
        else:
            out.append(text)
    return '\n\n'.join(out)


def open_original():
    data = subprocess.check_output(
        ['git', 'show', f'{ARCHIVE_COMMIT}:{ARCHIVE_NAME}'], cwd=ROOT)
    return Document(BytesIO(data))


def extract_original():
    doc = open_original()
    answers, current = {}, None
    for p in doc.paragraphs:
        text = p.text.strip()
        match = re.match(r'^Вопрос\s+(\d+)\.\s*(.+)$', text)
        if p.style.name == 'Heading 1' and match:
            current = int(match.group(1))
            answers[current] = []
            continue
        if current is None or not text:
            continue
        answers[current].append(('heading' if p.style.name == 'Heading 2' else 'text', text))
    return answers


def apply_repairs(n, text):
    for old, new in REPAIRS.get(n, []):
        if old not in text:
            raise AssertionError((n, 'repair not found', old[:120]))
        text = text.replace(old, new)
    if n in (138, 139, 140):
        text = text.replace('### Типичные ошибки квалификации',
                            '### Особенности квалификации и предотвращение ошибок')
    if n in (148, 149):
        forms = {'': 'Закон', 'а': 'Закона', 'у': 'Закону', 'ом': 'Законом', 'е': 'Законе'}
        text = re.sub(r'Закон([ауео]?) № 114-ФЗ',
                      lambda m: forms[m.group(1)] + ' о противодействии экстремистской деятельности',
                      text)
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def main():
    questions = builder.read_questions()
    original = extract_original()
    lit = {int(k): v for k, v in json.loads(
        (TOOLS / 'literature_selection_122_149.json').read_text(encoding='utf-8')).items()}
    stats = {}
    all_unmatched = {}
    for n in range(122, 150):
        assert n in original, n
        raw = f'# Вопрос {n}. {questions[n]}\n\n{to_markdown(original[n])}\n\n## Источники\n\n'
        title, body = fin.clean(raw)
        body = apply_repairs(n, body)
        laws, unmatched = extract_sources(body)
        entries = []
        seen = set()
        for record in laws:
            if any(record['stem'].startswith(prefix)
                   for prefix in EXCLUDE_SOURCES.get(n, set())):
                continue
            if record['path'] not in seen:
                entries.append({'path': record['path'], 'group': 'law'})
                seen.add(record['path'])
        for path in MANUAL_LAW_SOURCES.get(n, []):
            if path not in seen:
                entries.append({'path': path, 'group': 'law'})
                seen.add(path)
        entries.append({'path': lit[n]['general']['path'], 'group': 'book'})
        if n in MANUAL_BOOK_SOURCES:
            for path in MANUAL_BOOK_SOURCES[n]:
                entries.append({'path': path, 'group': 'book'})
        else:
            specific = lit[n]['specific']
            if specific:
                entries.append({'path': specific[0]['path'], 'group': 'book'})
        unique = {}
        for entry in entries:
            path = entry['path']
            if not (ROOT / path).is_file():
                raise AssertionError((n, 'missing source file', path))
            unique[path] = entry
        entries = list(unique.values())
        unmatched = sorted(set(unmatched))
        if unmatched:
            all_unmatched[n] = unmatched
        source_text = fin.format_source_list(entries)
        slug = slugify(questions[n], n)
        main_path = ANS / f'{slug}.md'
        src_path = ANS / f'{slug}-istochniki.md'
        main_path.write_text(
            f'{title}\n\n{body}\n\n## Источники\n\n{source_text}\n', encoding='utf-8')
        src_path.write_text(
            f'# Источники к вопросу {n}\n\n{questions[n]}\n\n{source_text}\n', encoding='utf-8')
        stats[n] = {
            'chars': len(body),
            'headings': len(re.findall(r'^### ', body, re.M)),
            'sources': len(entries),
            'law_sources': sum(e['group'] == 'law' for e in entries),
            'book_sources': sum(e['group'] == 'book' for e in entries),
            'file': main_path.name,
        }
        print(n, stats[n])
    if all_unmatched:
        raise SystemExit('UNMATCHED: ' + json.dumps(all_unmatched, ensure_ascii=False, indent=2))
    Path('/tmp/new_stats_149.json').write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Создано ответов:', len(stats))
    print('Минимальный объём:', min(v['chars'] for v in stats.values()))
    print('Источников:', sum(v['sources'] for v in stats.values()))


if __name__ == '__main__':
    main()
