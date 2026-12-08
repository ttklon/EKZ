#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Постраничный поиск по текстам изданий базы (другой способ привязки, 30.11.2026).

Зачем. Основная привязка (byq.py) сравнивает вопрос с ЗАГОЛОВКАМИ оглавлений. Узкие практические вопросы
(«Стационарный пост», «Патрулирование на автомобиле») в заголовки не выносятся и остаются «без материала»,
хотя в тексте изданий о них написано. Здесь вопрос сравнивается с текстом КАЖДОЙ СТРАНИЦЫ каждого файла.

Как. Страница считается найденной, если на ней в пределах короткого отрезка текста (окна) стоят вместе
главные слова темы вопроса (тема — текст до двоеточия; служебные слова вроде «организация», «порядок» не в счёт),
страница относится к дорожному движению и не является оглавлением, списком литературы или перечнем вопросов.
Соседние найденные страницы склеиваются в диапазон. Номера — это номера страниц ФАЙЛА (как в программе просмотра),
а не напечатанные на листе.

Запуск: python3 pages.py g [show N]  — пишет pages_g.json и файл «Страницы изданий по вопросам (постраничный поиск).md».
Тексты страниц берутся из того же кэша, что у byq.py (/tmp/txt), поэтому сначала git add и byq.py."""
import os, re, sys, json, math, pickle, random, hashlib, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import byq
OUT = 'Страницы изданий по вопросам (постраничный поиск).md'
ROAD = set(byq.tokens('дорожный транспортный водитель госавтоинспекция автомобиль автомобильный автотранспорт'))
GENERIC = set(byq.tokens('дорожный движение транспортный средство госавтоинспекция сотрудник полиция служба наряд дорожно патрульная инспектор безопасность административный правонарушение '
                         'особенности порядок основания виды понятие вопросы проблемы практика российская федерация лицо орган внутренних дел дело производство'))
LISTP = re.compile(r'(?m)^\s*\d{1,3}[.)]\s')
MAXF, MAXP = 3, 8          # файлов на вопрос, страниц файла в строке
def index(d):
    cp = '/tmp/pidx_%s.pkl' % d
    o = byq.oids(); srcs = [s for s in byq.sources(d) if s['rel'] in o and not s.get('garbled')]
    sig = hashlib.sha1('|'.join(sorted(o[s['rel']] for s in srcs)).encode()).hexdigest()
    if os.path.exists(cp):
        ix = pickle.load(open(cp, 'rb'))
        if ix['sig'] == sig: return ix
    voc = {}; pages = []; meta = []; post = collections.defaultdict(list)
    for si, s in enumerate(srcs):
        try: pg = byq.pages_of(s['rel'], o[s['rel']])
        except Exception: continue
        for pi, t in enumerate(pg):
            if len(t) < 300 or byq.service(t) or len(LISTP.findall(t)) >= 12: continue
            tk = byq.tokens(t)
            if len(tk) < 60: continue
            ids = np.fromiter((voc.setdefault(w, len(voc)) for w in tk), dtype=np.uint32, count=len(tk))
            pid = len(pages); pages.append(ids); meta.append((si, pi + 1))
            for w in np.unique(ids): post[int(w)].append(pid)
    ix = dict(sig=sig, srcs=[dict(cat=s['cat'], show=s['show'], title=s['title'], rel=s['rel']) for s in srcs], voc=voc, pages=pages, meta=meta,
              post={w: np.array(v, dtype=np.uint32) for w, v in post.items()})
    pickle.dump(ix, open(cp, 'wb'), protocol=4); return ix
def window(ids, want, need):
    """Самый короткий отрезок страницы, где есть need разных слов из want; возвращает (длина, начало) или None."""
    pos = [(i, int(w)) for i, w in enumerate(ids) if int(w) in want]
    best = None; cnt = collections.Counter(); have = 0; l = 0
    for r in range(len(pos)):
        cnt[pos[r][1]] += 1
        if cnt[pos[r][1]] == 1: have += 1
        while have >= need:
            ln = pos[r][0] - pos[l][0] + 1
            if best is None or ln < best[0]: best = (ln, pos[l][0])
            cnt[pos[l][1]] -= 1
            if cnt[pos[l][1]] == 0: have -= 1
            l += 1
    return best
def search(ix, q, N):
    voc = ix['voc']; post = ix['post']
    hd = [w for w in dict.fromkeys(byq.tokens(byq.head(q['text']))) if w not in byq.STRUCT and w not in GENERIC]
    al = [w for w in dict.fromkeys(byq.tokens(q['text'])) if w not in byq.STRUCT and w not in GENERIC]
    if len(hd) < 2: hd = al[:4]                      # тема состоит из общих слов — берутся первые содержательные слова всего вопроса
    hd = [w for w in hd if w in voc][:6]; rest = [w for w in al if w in voc and w not in hd]
    if len(hd) < 2: return []
    idf = lambda w: math.log(1 + N / (1 + len(post[voc[w]])))
    need = len(hd) if len(hd) <= 4 else int(math.ceil(0.8 * len(hd)))
    hid = {voc[w] for w in hd}; cnt = collections.Counter()
    for w in hid:
        for p in post[w]: cnt[int(p)] += 1
    road = {voc[w] for w in ROAD if w in voc}; rid = {voc[w]: idf(w) for w in rest}; tot = sum(idf(w) for w in hd); inv = {voc[w]: w for w in hd}
    hits = []
    for p, c in cnt.items():
        if c < need: continue
        ids = ix['pages'][p]; st = set(int(x) for x in np.unique(ids))
        if not (st & road): continue
        wd = window(ids, hid, need)
        if wd is None or wd[0] > 12 + 8 * need: continue
        extra = sum(v for w, v in rid.items() if w in st)
        if rid and extra < (0.3 if len(hd) <= 2 else 0.2) * sum(rid.values()): continue      # на странице должны быть и слова остальной части вопроса (для короткой темы — больше)
        sc = sum(idf(inv[w]) for w in hid if w in st) / tot + 0.5 * (extra / (sum(rid.values()) or 1.0)) + 0.3 * (1 - wd[0] / (12 + 8 * need))
        hits.append((sc, p, wd[1]))
    return hits
def run(d):
    ix = index(d); N = len(ix['pages']); qs, parts = byq.questions(d); res = {}
    for q in qs:
        byf = collections.defaultdict(list)
        for sc, p, st in search(ix, q, N):
            si, pn = ix['meta'][p]; byf[si].append((pn, sc, p, st))
        fl = []
        for si, v in byf.items():
            v.sort(); top = max(x[1] for x in v)
            fl.append((top + 0.05 * min(len(v), 6), si, v))
        fl.sort(reverse=True, key=lambda x: x[0])
        res[q['n']] = [dict(cat=ix['srcs'][si]['cat'], show=ix['srcs'][si]['show'], title=ix['srcs'][si]['title'], score=round(sc, 3),
                            pages=[x[0] for x in sorted(v, key=lambda x: -x[1])[:MAXP]], best=max(v, key=lambda x: x[1])[2:]) for sc, si, v in fl[:MAXF]]
    return ix, qs, parts, res
def snippet(ix, p, st, n=45):
    inv = getattr(snippet, 'inv', None)
    if inv is None: inv = snippet.inv = {v: k for k, v in ix['voc'].items()}
    ids = ix['pages'][p]; return ' '.join(inv[int(w)] for w in ids[max(0, st - 8): st + n])
def write(d, ix, qs, parts, res):
    D = byq.DISC[d][0]; root = os.path.join(byq.ROOT, D, '2. Источники')
    have = collections.defaultdict(set)
    for r in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8')): have[r['q']].add(r['cat'])
    empty = [q['n'] for q in qs if not have[q['n']]]; found = [n for n in empty if res[n]]
    newm = lambda x: x['cat'] in ('lit', 'sci', 'art', 'emp')
    st = dict(total=len(qs), with_pages=sum(1 for q in qs if res[q['n']]), empty=len(empty), empty_found=len(found), empty_found_new=sum(1 for n in found if any(newm(x) for x in res[n])),
              still=len(empty) - len(found), pages=len(ix['pages']), files=len(ix['srcs']))
    json.dump(dict(stat=st, res={str(k): [{a: b for a, b in x.items() if a != 'best'} for x in v] for k, v in res.items()}), open(os.path.join(HERE, 'pages_%s.json' % d), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    chk = CHECKED.get(d)
    o = ['# Страницы изданий по вопросам (постраничный поиск) — %s' % D, '',
         'Состояние на %s. Файл составлен программой `.github/downloader/books/pages.py`.' % byq.TODAY, '',
         '## Зачем этот файл', '',
         'Основная привязка (файл `Учебные и научные материалы по вопросам.md`) сравнивает вопрос с заголовками оглавлений. Узкие практические вопросы в заголовки не выносятся, '
         'поэтому у %d вопросов из %d по ней нет ни одного материала. Здесь вопрос сравнивается с текстом каждой страницы каждого файла папок 3, 4 и 5: просмотрено %d файлов, %d страниц с текстом.' % (st['empty'], st['total'], st['files'], st['pages']), '',
         '## Что получилось', '',
         '| Показатель | Вопросов |', '|---|---|',
         '| Всего вопросов | %d |' % st['total'],
         '| Найдены страницы хотя бы в одном файле | %d |' % st['with_pages'],
         '| Вопросов без материала по основной привязке | %d |' % st['empty'],
         '| — из них найдены страницы в изданиях базы | %d |' % st['empty_found'],
         '| — — в том числе в изданиях и статьях 2023 года и новее | %d |' % st['empty_found_new'],
         '| — страниц не найдено (остаются только акты и судебная практика) | %d |' % st['still'], '',
         '## Как читать и чему не верить', '',
         '- Номер страницы — это номер страницы файла в программе просмотра, а не число, напечатанное на листе.',
         '- Страница найдена, если главные слова темы вопроса стоят на ней рядом (в пределах короткого отрезка текста) и страница относится к дорожному движению. Оглавления, списки литературы и перечни вопросов отброшены.',
         '- Это поиск по словам, а не по смыслу: страница может лишь упоминать тему, а не раскрывать её. ' + (('Глазами просмотрено %d найденных страниц у вопросов без материала: по теме вопроса — %d, смежная тема или только упоминание — %d, мимо — %d.' % chk) if chk else 'Найденные страницы глазами не просматривались.'),
         '- Издания и статьи 2020–2022 годов (папка «Издания 2020–2022 годов (сверить с действующими актами)») помечены словом «сверить»: норму из них брать нельзя, только объяснение.',
         '- На вопрос показано не более %d файлов и не более %d страниц в каждом; страницы идут от самой подходящей.' % (MAXF, MAXP), '']
    byp = collections.defaultdict(list)
    for q in qs: byp[q['part']].append(q)
    for pn, title in parts:
        o += ['## Раздел %d. %s' % (int(pn), title), '']
        for q in byp[pn]:
            o.append('**%d. %s**%s' % (q['n'], q['text'], '' if have[q['n']] else ' — *по основной привязке материала нет*')); o.append('')
            if not res[q['n']]: o += ['- страниц не найдено', '']; continue
            for x in res[q['n']]:
                o.append('- %s%s — `%s%s` — стр. файла %s' % (byq.KIND[x['cat']].split(' (')[0], ' (сверить)' if x['cat'] in ('old', 'oart') else '', byq.FOLD[x['cat']], x['show'], ', '.join(map(str, x['pages']))))
            o.append('')
    open(os.path.join(root, OUT), 'w', encoding='utf-8').write('\n'.join(o))
    cp = os.path.join(root, 'Контрольные суммы SHA-256.txt'); sums = {}
    for l in open(cp, encoding='utf-8'):
        if l.strip(): h, pth = l.rstrip('\n').split('  ', 1); sums[pth] = h
    sums[OUT] = hashlib.sha256(open(os.path.join(root, OUT), 'rb').read()).hexdigest()
    open(cp, 'w', encoding='utf-8').write(''.join('%s  %s\n' % (sums[p], p) for p in sorted(sums)))
    print(st)
CHECKED = {'g': (18, 9, 8, 1)}     # выборочный просмотр найденных страниц глазами: (всего, по теме, смежное или упоминание, мимо)
if __name__ == '__main__':
    d = sys.argv[1]; ix, qs, parts, res = run(d)
    if len(sys.argv) > 3 and sys.argv[2] == 'show':
        have = collections.defaultdict(set)
        for r in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8')): have[r['q']].add(r['cat'])
        pool = [q for q in qs if not have[q['n']] and res[q['n']]]; random.seed(int(sys.argv[4]) if len(sys.argv) > 4 else 7)
        for q in random.sample(pool, min(int(sys.argv[3]), len(pool))):
            x = res[q['n']][0]; print('%d %s\n   [%s %.2f n%d] %s с.%d: %s' % (q['n'], q['text'][:90], x['cat'], x['score'], len(x['pages']), x['show'][-45:], x['pages'][0], snippet(ix, x['best'][0], x['best'][1])[:330]))
    write(d, ix, qs, parts, res)
