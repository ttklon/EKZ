# -*- coding: utf-8 -*-
"""Привязка учебной литературы, научных и эмпирических материалов к каждому вопросу перечня.
Вопрос сравнивается с заголовками: строками оглавлений изданий, названиями изданий, названиями и аннотациями статей (функции units, match).
Совпадение заголовка подтверждается текстом: слова вопроса должны встречаться на страницах самого раздела (page_raw).
Поиск по тексту страниц без заголовков (score) оставлен для проверки, в выходной файл не идёт: при выборочном просмотре он ошибался примерно в половине случаев.
Запуск: python3 byq.py [g] [s] — пишет «Учебные и научные материалы по вопросам.md», byq_<d>.json, блок BYQ в реестре и строки .md в файле контрольных сумм.
Текст страниц кэшируется в каталоге BYQ_CACHE (по умолчанию /tmp/txt); нужны pymupdf, PyStemmer, numpy."""
import os, re, sys, json, math, subprocess, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
CACHE = os.environ.get('BYQ_CACHE', '/tmp/txt')
TODAY = '30.11.2026'
DISC = {'g': ('Деятельность Госавтоинспекции', 'gai'), 's': ('Обеспечение собственной безопасности органов внутренних дел', 'sb')}
SRC = '2. Источники/'
F3 = SRC + '3. Учебная литература/'; F4 = SRC + '4. Научные материалы (с 2023 года)/'; F5 = SRC + '5. Эмпирические материалы (с 2023 года)/'
SUB = {2: '1. Профильные издания/', 1: '2. Смежные издания/'}
OUT = 'Учебные и научные материалы по вопросам.md'
import Stemmer
_st = Stemmer.Stemmer('russian'); _cache = {}
STOP = set('''и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам
ведь там потом себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы нее сейчас были куда
зачем всех никогда можно при наконец два об другой хоть после над больше тот через эти нас про всего них какая много разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда конечно всю между
также иной иные иных которые который которая которых которым его ее их это эта эти этих также либо ст рф др т п пр см тд тп г гг рис табл стр
понятие виды вид порядок особенности особенность основания основание значение содержание общая общие характеристика вопросы вопрос проблемы проблема роль место система основные основной отдельные отдельных различные случаи случай
правовая правовой правовые правовое правовых основа основы связанные связанных связи том числе осуществление осуществления осуществляемые'''.split())
EXPAND = {'гибдд': ['госавтоинспекция'], 'гаи': ['госавтоинспекция'], 'дтп': ['дорожно', 'транспортное', 'происшествие'], 'дпс': ['дорожно', 'патрульная', 'служба'], 'овд': ['органы', 'внутренних', 'дел'],
          'орд': ['оперативно', 'розыскная', 'деятельность'], 'орм': ['оперативно', 'розыскное', 'мероприятие'], 'тс': ['транспортное', 'средство'], 'пдд': ['правила', 'дорожного', 'движения'],
          'бдд': ['безопасность', 'дорожного', 'движения'], 'осб': ['собственная', 'безопасность'], 'усб': ['собственная', 'безопасность'], 'гусб': ['собственная', 'безопасность'], 'сим': ['средство', 'индивидуальной', 'мобильности']}
TOK = re.compile(r'[а-яa-z]+|\d+(?:\.\d+)+')
def stem(w):
    s = _cache.get(w)
    if s is None:
        s = _st.stemWord(w)
        if s.startswith('разыск'): s = 'розыск' + s[6:]
        _cache[w] = s
    return s
def tokens(text):
    t = text.lower().replace('ё', 'е').replace('\xad', '')
    t = re.sub(r'(?<=[а-я])[-‐‑]\s*\n\s*(?=[а-я])', '', t)
    out = []
    for w in TOK.findall(t):
        if w in EXPAND: out += [stem(x) for x in EXPAND[w]]; continue
        if w in STOP or (len(w) < 3 and not w[0].isdigit()): continue
        out.append(stem(w))
    return out
def head(text):
    """Тема вопроса: текст до первого двоеточия (после него обычно идёт перечисление частностей); скобки убраны."""
    t = re.sub(r'\([^)]*\)', ' ', text); h = t.split(':')[0]
    if len(tokens(h)) < 3: h = t.split('.')[0] if len(tokens(t.split('.')[0])) >= 3 else t
    return h
CLAUSE = re.compile(r'[.,:;()«»"—–?!/]| - ')
def pairs(text, hd):
    """Словосочетания вопроса: соседние значимые слова внутри одной части фразы (между знаками препинания)."""
    out = {}
    for cl in CLAUSE.split(text):
        tk = tokens(cl)
        for a, b in zip(tk, tk[1:]):
            if a != b: out[(a, b)] = max(out.get((a, b), 0), 1.0 if a in hd and b in hd else 0.5)
    return out
BIB = re.compile(r'\s//\s|\[электронный ресурс\]|url:|\bс\.\s?\d+\s?[–-]\s?\d+\.', re.I)
def service(text):
    """Служебная страница: список литературы или оглавление — в привязку не идёт."""
    return len(BIB.findall(text)) >= 5 or len(re.findall(r'\.{6,}|(?:\. ){6,}|…{3,}', text)) >= 6
def questions(d):
    base = os.path.join(ROOT, '.github', 'answers', DISC[d][1], 'parts'); qs = []; parts = []
    for fn in sorted(os.listdir(base)):
        lines = [l.strip() for l in open(os.path.join(base, fn), encoding='utf-8')]
        title = lines[0].lstrip('# ').strip(); parts.append((fn[:2], title))
        for l in lines[1:]:
            if l and not l.startswith('#'): qs.append(dict(n=len(qs) + 1, part=fn[:2], text=l))
    return qs, parts
def oids():
    o = {}
    for rec in subprocess.run(['git', '-C', ROOT, 'ls-files', '-s', '-z'], capture_output=True).stdout.decode('utf-8').split('\0'):
        if rec:
            meta, path = rec.split('\t', 1); o[path] = meta.split()[1]
    return o
def pages_of(rel, oid):
    p = os.path.join(CACHE, '%s.json' % oid[:16])
    if os.path.exists(p): return json.load(open(p, encoding='utf-8'))
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    full = os.path.join(ROOT, rel)      # файла может не быть на диске (папка другой дисциплины не развёрнута) — тогда он читается прямо из хранилища git
    d = fitz.open(full) if os.path.exists(full) else fitz.open(stream=subprocess.run(['git', '-C', ROOT, 'cat-file', 'blob', oid], capture_output=True).stdout, filetype='pdf')
    pg = [d[i].get_text() for i in range(d.page_count)]; d.close()
    os.makedirs(CACHE, exist_ok=True); json.dump(pg, open(p, 'w', encoding='utf-8'), ensure_ascii=False); return pg
def sources(d):
    D = DISC[d][0]; out = []
    for m in json.load(open(os.path.join(HERE, 'manifest_lit3.json'), encoding='utf-8')):
        if m[d]: out.append(dict(cat='lit', level=m[d], rel='%s/%s%s%s' % (D, F3, SUB[m[d]], m['name']), show='%s%s' % (SUB[m[d]], m['name']), title=m['title'], extra=''))
    for m in json.load(open(os.path.join(HERE, 'manifest_sci.json'), encoding='utf-8')):
        if not m[d] or m['cat'] == 'lit' or not m['name'].lower().endswith('.pdf'): continue
        if m['cat'] == 'sci': out.append(dict(cat='sci', rel='%s/%s%s' % (D, F4, m['name']), show=m['name'], title=m['title'], extra='', journal=m['kind'] in ('журнал', 'бюллетень') or not m['authors']))
        elif m['cat'] == 'art': out.append(dict(cat='art', rel='%s/%sСтатьи/%s' % (D, F4, m['name']), show='Статьи/' + m['name'], title=m['title'], extra='', key=m['key'], garbled=m.get('garbled', False), parts=m[d], forq=m.get('q', [])))
        else: out.append(dict(cat='emp', rel='%s/%s%s' % (D, F5, m['name']), show=m['name'], title=m['title'], extra=''))
    ann = {}
    for f in ('cyber_%s_selected.json' % d, 'cyber_%s_selected2.json' % d):
        if os.path.exists(os.path.join(HERE, f)):
            for c in json.load(open(os.path.join(HERE, f), encoding='utf-8')): ann[c['n']] = c.get('ann', '')
    for s in out:
        if s['cat'] == 'art': s['extra'] = ann.get(s['key'], '')
    # новый сбор 30.11.2026 (r70/place.py): издания, лекции и статьи 2020–2022 годов идут отдельными видами «old» и «oart»
    p70 = os.path.join(DL, 'r70', 'manifest_r70.json')
    if d == 'g' and os.path.exists(p70):
        for m in json.load(open(p70, encoding='utf-8')):
            if m['cat'] == 'npa': continue
            rel = '%s/%s%s' % (D, SRC, m['rel']); show = m['rel'][len(FOLD[m['cat']]):]
            if m['cat'] in ('art', 'oart'): out.append(dict(cat=m['cat'], rel=rel, show=show, title=m['title'], extra=m.get('ann', ''), key=m['key'], garbled=m.get('garbled', False), parts=m.get('parts', []), forq=m.get('q', [])))
            else: out.append(dict(cat=m['cat'], rel=rel, show=show, title=m['title'], extra='', journal=m['kind'] == 'журнал', forq=m.get('q', []), qread=m.get('qread', False), qpin=m.get('qpin', False)))
    return out
# ---- оглавления изданий: записи «заголовок — страница» ----
HDR = re.compile(r'(?im)^\s*(оглавление|содержание|с о д е р ж а н и е|о г л а в л е н и е)\s*:?\s*$')
LEAD = re.compile(r'[.…]{3,}|…\.?|(?:\. ){4,}|_{5,}|·{4,}')
SKIP = re.compile(r'^(введение|заключение|предисловие|список |библиограф|литература|приложени|оглавление|содержание|сведения об авторах|об авторах|авторский коллектив|условные сокращения|список сокращений|принятые сокращения|глоссарий|для заметок|рекомендуем|вопросы для|контрольные вопросы|тест)', re.I)
PARENT = re.compile(r'^(глава|раздел|тема|лекция|часть|модуль|секция)\b', re.I)
def norm(t): return re.sub(r'[^а-яa-z0-9]+', '', t.lower().replace('ё', 'е'))
def clean(t):
    t = LEAD.sub(' ', t); t = re.sub(r'(?<=[а-яё])[-‐‑]\s+(?=[а-яё])', '', t); t = re.sub(r'\s+', ' ', t).strip(' .…_·\t'); return t
def toc_pages(pg):
    n = len(pg); ent = [len(re.findall(r'(?m)(?:[.…]{3,}|…\.?|(?:\. ){4,}|_{5,}|·{4,})\s*\d{1,4}\s*$', t)) + len(re.findall(r'(?m)^\s*\d{1,4}\s*$', t)) for t in pg]
    starts = [i for i, t in enumerate(pg) if HDR.search(t[:500]) and (i < 15 or i >= n - 30) and ent[i] >= 3]
    if not starts: starts = [i for i in range(n) if (i < 15 or i >= n - 30) and len(LEAD.findall(pg[i])) >= 6]
    out = []
    for i in starts:
        j = i
        while j < n and (j == i or ent[j] >= 4 and len(LEAD.findall(pg[j])) + ent[j] >= 6) and j - i < 30:
            if j not in out: out.append(j)
            j += 1
    return sorted(out)
def entries(pg):
    tp = toc_pages(pg)
    if not tp: return [], tp
    lead_mode = sum(len(LEAD.findall(pg[i])) for i in tp) >= 5
    out = []; parent = ''
    for i in tp:
        buf = []; lines = [l.strip() for l in pg[i].split('\n')]
        for l in lines:
            if not l or HDR.match(l): continue
            m = re.match(r'^(.*?)\s*(\d{1,4})$', l)
            done = None
            if m and re.fullmatch(r'[\s.…_·]*', m.group(1)):          # строка из одних точек и номера или только номер
                if buf: done = (' '.join(buf), int(m.group(2)))
                else: continue
            elif m and (LEAD.search(m.group(1)) if lead_mode else (len(l) >= 25 and not re.search(r'(глава|раздел|тема|лекция|часть|§|№)\s*$', m.group(1), re.I))):
                done = (' '.join(buf + [m.group(1)]), int(m.group(2)))
            if done is None:
                buf.append(l)
                if len(buf) > 8: buf = buf[-8:]
                continue
            buf = []; t = clean(done[0])
            if len(t) < 6 or len(t) > 420 or done[1] == 0: continue
            if PARENT.match(t): parent = t
            if SKIP.match(re.sub(r'^[\d.\s§]+', '', t)): continue
            out.append(dict(t=t, p=done[1], parent=parent if (parent and parent != t) else ''))
    return out, tp
def locate(pg, ents, tp):
    """Лист файла для каждой записи оглавления: поиск заголовка в тексте, затем общий сдвиг нумерации."""
    N = [norm(t) for t in pg]; skip = set(tp); offs = []
    for e in ents:
        k = norm(re.sub(r'^[А-ЯЁ][а-яё-]+ [А-ЯЁ]\.\s?[А-ЯЁ]?\.?,?\s*', '', e['t']))[:40]; e['f'] = None
        if len(k) < 18: continue
        hit = [i for i in range(len(N)) if i not in skip and k in N[i]]
        if hit:
            best = min(hit, key=lambda i: abs(i + 1 - e['p'] - (offs[-1] if offs else 0))); e['f'] = best + 1; offs.append(best + 1 - e['p'])
    mode = collections.Counter(offs).most_common(1)[0][0] if offs else None
    if mode is None:                      # сдвиг по колонцифрам: номер в первой или последней строке листа
        c = collections.Counter()
        for i, t in enumerate(pg):
            ls = [l.strip() for l in t.strip().split('\n')]
            for l in (ls[:1] + ls[-1:]):
                if re.fullmatch(r'\d{1,4}', l): c[i + 1 - int(l)] += 1
        if c and c.most_common(1)[0][1] >= max(5, len(pg) // 10): mode = c.most_common(1)[0][0]
    for e in ents:
        if mode is not None and (e['f'] is None or abs(e['f'] - e['p'] - mode) > 3):
            f = e['p'] + mode; e['f'] = f if 1 <= f <= len(pg) else None
    return mode
K1, B = 1.2, 0.6
def build(d):
    qs, parts = questions(d); src = sources(d); oid = oids()
    for q in qs:
        q['terms'] = sorted(set(tokens(q['text']))); q['head'] = set(tokens(head(q['text']))); q['pairs'] = pairs(q['text'], q['head'])
    vocab = {t: i for i, t in enumerate(sorted({t for q in qs for t in q['terms']}))}
    qf = collections.Counter(t for q in qs for t in q['terms']); lo, hi = 0.01 * len(qs), 0.10 * len(qs)
    # слова, общие для всей дисциплины («безопасность», «сотрудник», «транспортное средство»), вопрос от вопроса не отличают — их вес снижен (до 0,4)
    qw = {t: 1.0 if n <= lo else (0.4 if n >= hi else 1.0 - 0.6 * math.log(n / lo) / math.log(hi / lo)) for t, n in qf.items()}
    post = [collections.defaultdict(int) for _ in vocab]   # терм -> {страница: частота}
    dl = []; pfile = []; ppage = []; nofile = 0; TI = []; TP = []; off = [0]; bad = []
    for fi, s in enumerate(src):
        if s['rel'] not in oid or not (os.path.exists(os.path.join(ROOT, s['rel'])) or s.get('ingit')): nofile += 1; s['first'] = len(dl); s['n'] = 0; continue
        pg = pages_of(s['rel'], oid[s['rel']]); s['first'] = len(dl)
        units = [(0, (s['title'] + '. ') * 3 + s['extra'])] + [(i + 1, t) for i, t in enumerate(pg)] if s['cat'] in ('art', 'oart') else [(i + 1, t) for i, t in enumerate(pg)]
        for pno, text in units:
            tk = tokens(text); di = len(dl); dl.append(len(tk)); pfile.append(fi); ppage.append(pno); bad.append(pno > 0 and service(text))
            for pos, t in enumerate(tk):
                vi = vocab.get(t)
                if vi is not None: post[vi][di] += 1; TI.append(vi); TP.append(pos)
            off.append(len(TI))
        s['n'] = len(dl) - s['first']
    N = len(dl); dl = np.array(dl, dtype=np.float32); avg = float(dl[dl > 20].mean())
    idf = np.zeros(len(vocab), dtype=np.float32); P = []
    for vi, pd in enumerate(post):
        df = len(pd); idf[vi] = math.log(1 + (N - df + 0.5) / (df + 0.5))
        docs = np.fromiter(pd.keys(), dtype=np.int32, count=df); tf = np.fromiter(pd.values(), dtype=np.float32, count=df)
        P.append((docs, idf[vi] * tf * (K1 + 1) / (tf + K1 * (1 - B + B * np.maximum(dl[docs], 60.0) / avg))))
    print('%s: вопросов %d, файлов %d (нет на диске %d), страниц %d, средняя длина %.0f слов, слов в запросах %d' % (d, len(qs), len(src), nofile, N, avg, len(vocab)))
    return dict(qs=qs, parts=parts, src=src, vocab=vocab, P=P, idf=idf, N=N, pfile=np.array(pfile, dtype=np.int32), ppage=np.array(ppage, dtype=np.int32), dl=dl,
                TI=np.array(TI, dtype=np.int32), qw=qw, TP=np.array(TP, dtype=np.int32), off=np.array(off, dtype=np.int64), bad=np.array(bad, dtype=bool))
def page_raw(ix, q):
    """Оценка каждой страницы по плотности слов вопроса (без учёта словосочетаний); возвращает оценки, покрытие и вес вопроса."""
    vs = [(ix['vocab'][t], (1.0 if t in q['head'] else 0.5) * ix['qw'][t]) for t in q['terms']]; mass = float(sum(ix['idf'][v] * w for v, w in vs)) or 1.0
    N = ix['N']; sc = np.zeros(N, dtype=np.float32); cov = np.zeros(N, dtype=np.float32); pres = np.zeros(N + 2, dtype=bool)
    for v, w in vs:
        docs, c = ix['P'][v]; sc[docs] += w * c
        pres[:] = False; pres[docs + 1] = True     # слово считается найденным, если оно есть на этой или соседней странице
        cov += (w * ix['idf'][v]) * (pres[1:-1] | pres[:-2] | pres[2:])
    cov /= mass; fin = sc * cov * cov; fin[ix['bad']] = 0
    return fin, cov, mass
def score(ix, q, top=400):
    """Поиск по тексту страниц. Возвращает по файлам: (оценка, покрытие, файл, лучшая страница, начало, конец, доля словосочетаний)."""
    fin, cov, mass = page_raw(ix, q); fin = fin.copy()
    best = np.argpartition(-fin, min(top, ix['N'] - 1))[:top]
    prs = [(ix['vocab'][a], ix['vocab'][b], w * math.sqrt(ix['qw'][a] * ix['qw'][b]) * float(ix['idf'][ix['vocab'][a]] + ix['idf'][ix['vocab'][b]])) for (a, b), w in q['pairs'].items()]
    pm = sum(w for _, _, w in prs); prox = {}        # редкие словосочетания весят больше
    for di in best:                       # словосочетания вопроса на странице: оба слова не дальше трёх слов друг от друга
        di = int(di)
        if fin[di] <= 0: continue
        if not prs: prox[di] = 1.0; continue
        ids = ix['TI'][ix['off'][di]:ix['off'][di + 1]]; pos = ix['TP'][ix['off'][di]:ix['off'][di + 1]]; got = 0.0; where = {}
        for a, b, w in prs:
            for t in (a, b):
                if t not in where: where[t] = pos[ids == t]
            pa, pb = where[a], where[b]
            if len(pa) and len(pb):
                j = np.searchsorted(pb, pa); near = np.minimum(np.abs(pb[np.minimum(j, len(pb) - 1)] - pa), np.abs(pb[np.maximum(j - 1, 0)] - pa))
                if near.min() <= 3: got += w
        prox[di] = got / pm
        fin[di] *= 0.35 + 0.65 * prox[di]
    best = best[np.argsort(-fin[best])]
    res = {}
    for di in best:
        if fin[di] <= 0: break
        fi = int(ix['pfile'][di])
        r = res.get(fi)
        if r is None: res[fi] = [[float(fin[di])], float(cov[di]), int(di), prox.get(int(di), 0.0)]
        elif len(r[0]) < 3: r[0].append(float(fin[di]))
    out = []
    for fi, (tops, c, di, px) in res.items():
        s = ix['src'][fi]; a = b = di; lo, hi = s['first'], s['first'] + s['n'] - 1; thr = 0.4 * fin[di]
        while a - 1 >= lo and (fin[a - 1] >= thr or (a - 2 >= lo and fin[a - 2] >= thr)) and di - a < 14: a -= 1
        while b + 1 <= hi and (fin[b + 1] >= thr or (b + 2 <= hi and fin[b + 2] >= thr)) and b - di < 14: b += 1
        while a < di and fin[a] < thr: a += 1
        while b > di and fin[b] < thr: b -= 1
        val = tops[0] + 0.5 * (tops[1] if len(tops) > 1 else 0) + 0.25 * (tops[2] if len(tops) > 2 else 0)
        out.append((val / mass, c, fi, int(ix['ppage'][di]), int(ix['ppage'][a]), int(ix['ppage'][b]), px))
    out.sort(reverse=True); return out

# ---- сопоставление по заголовкам: названия изданий и статей, записи оглавлений ----
# слова, которыми в заголовках обозначают строение темы, а не её предмет: одни они совпадением не считаются
STRUCT = set(stem(w) for w in '''объект субъект предмет задачи функции принципы система структура полномочия права обязанности организация ответственность требования
условия пределы признаки элементы стадии этапы формы методы способы меры средства направления цели классификация состав правила основные общие отдельные некоторые
современный актуальный теоретический практический аспект аспекты совершенствование развитие реализация обеспечение деятельность работа участие применение использование
проведение оформление действия выявление роль место анализ оценка контроль'''.split())
SW = 0.35
AUTH = re.compile(r'^(?:(?:[А-ЯЁ][а-яё-]+\s+[А-ЯЁ]\.\s?(?:[А-ЯЁ]\.)?|[А-ЯЁ]\.\s?(?:[А-ЯЁ]\.)?\s?[А-ЯЁ][а-яё-]+),?\s*)+')
NUM = re.compile(r'^(?:(?:глава|раздел|тема|лекция|часть|модуль|секция|параграф|§)\s*)?[\dIVXLivx]*[.)]?(?:\d+[.)]?)*\s*', re.I)
def bare(t): return NUM.sub('', AUTH.sub('', t.strip()), count=1)
def units(ix):
    oid = oids(); U = []; stat = collections.Counter()
    for fi, s in enumerate(ix['src']):
        if not s['n']: continue
        if s['cat'] in ('art', 'oart'):
            U.append(dict(fi=fi, kind='art', title=s['title'], own=tokens(s['title']), ext=tokens(s['extra']), lo=s['first'], hi=s['first'] + s['n'] - 1)); continue
        U.append(dict(fi=fi, kind='file', title=s['title'], own=tokens(s['title']), ext=[], lo=s['first'], hi=s['first'] + s['n'] - 1))
        pg = pages_of(s['rel'], oid[s['rel']]); ents, tp = entries(pg)
        if ents: locate(pg, ents, tp)
        ents = [e for e in ents if e.get('f')]; stat[s['cat'] + (' с оглавлением' if len(ents) >= 3 else ' без оглавления')] += 1
        for k, e in enumerate(ents):
            own = tokens(bare(e['t']))
            if len(set(own)) < 2: continue
            later = [x['f'] for x in ents[k + 1:] if x['f'] >= e['f']]; f2 = min(later[0] if later else e['f'] + 15, e['f'] + 40, s['n'])
            U.append(dict(fi=fi, kind='toc', title=e['t'], p=e['p'], f=e['f'], f2=f2, own=own, ext=tokens(bare(e['parent'])) if e['parent'] else [],
                          lo=s['first'] + e['f'] - 1, hi=s['first'] + f2 - 1))
    df = collections.Counter(t for u in U for t in set(u['own']) | set(u['ext'])); n = len(U)
    uidf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}; inv = collections.defaultdict(list)
    for ui, u in enumerate(U):
        w = {t: 0.35 for t in u['ext']}; w.update({t: 1.0 for t in u['own']}); w = {t: x * (SW if t in STRUCT else 1.0) for t, x in w.items()}
        u['norm'] = math.sqrt(sum((uidf[t] * x) ** 2 for t, x in w.items())) or 1.0
        for t, x in w.items(): inv[t].append((ui, uidf[t] * x))
        del u['own'], u['ext']
    ix['ustat'] = collections.Counter({'записей': sum(1 for u in U if u['kind'] == 'toc'), 'с оглавлением': sum(v for k, v in stat.items() if ' с ' in k), 'без оглавления': sum(v for k, v in stat.items() if ' без ' in k)})
    ix['U'] = U; ix['uidf'] = uidf; ix['udef'] = math.log(1 + (n + 0.5) / 0.5)
    ix['UI'] = {t: (np.array([a for a, _ in v], dtype=np.int32), np.array([b for _, b in v], dtype=np.float32)) for t, v in inv.items()}
    print('единиц сопоставления по заголовкам: %d' % n, dict(collections.Counter(u['kind'] for u in U)), dict(stat))
def match(ix, q, fin=None):
    """Сходство вопроса с заголовками (косинус по редкости слов), подтверждённое плотностью слов вопроса в тексте самого раздела."""
    if fin is None: fin, _, mass = page_raw(ix, q); fin = fin / mass
    # длина вопроса считается по его теме (до двоеточия); слова перечисления после двоеточия добавляют сходство с весом 0,3, но длину не увеличивают
    qv = {t: ix['uidf'].get(t, ix['udef']) * (1.0 if t in q['head'] else 0.3) * ix['qw'][t] * (SW if t in STRUCT else 1.0) for t in q['terms']}
    anchor = np.zeros(len(ix['U']), dtype=np.int16); shared = np.zeros(len(ix['U']), dtype=np.int16)
    qn = math.sqrt(sum(x * x for t, x in qv.items() if t in q['head'])) or 1.0
    dot = np.zeros(len(ix['U']), dtype=np.float32)
    for t, x in qv.items():
        if t in ix['UI']:
            ui, w = ix['UI'][t]; dot[ui] += x * w; shared[ui] += 1
            if t not in STRUCT: anchor[ui] += 1
    out = []
    for ui in np.nonzero(dot > 0)[0]:
        u = ix['U'][ui]; sim = min(1.0, float(dot[ui]) / (qn * u['norm']))
        if sim < 0.2 or (anchor[ui] == 0 and shared[ui] < 3): continue      # совпали только слова о строении темы — не совпадение
        s = ix['src'][u['fi']]
        body = float(fin[u['lo']:u['hi'] + 1].max()) if u['hi'] >= u['lo'] else 0.0
        k = 0.85 if s.get('garbled') else 0.55 + 0.45 * min(1.0, body / 0.9)
        out.append((sim * k, sim, body, int(ui)))
    out.sort(reverse=True); return out

# ---- вывод ----
T_LIST, T_BODY = 0.40, 0.40          # порог включения по заголовку, порог подтверждения текстом раздела
CHECKED = {'g': (20, 11, 7, 2), 's': (20, 10, 4, 6)}   # выборочный просмотр строк глазами: всего, по теме вопроса, смежная тема, мимо темы
LIMIT = collections.OrderedDict([('lit', 3), ('sci', 3), ('art', 3), ('emp', 2), ('old', 3), ('oart', 2)])
KIND = {'lit': 'учебное издание', 'sci': 'научное издание', 'art': 'статья', 'emp': 'эмпирический материал', 'old': 'издание или лекция 2020–2022 годов (сверить с действующими актами)', 'oart': 'статья 2020–2022 годов (сверить с действующими актами)'}
FOLD = {'lit': '3. Учебная литература/', 'sci': '4. Научные материалы (с 2023 года)/', 'art': '4. Научные материалы (с 2023 года)/', 'emp': '5. Эмпирические материалы (с 2023 года)/', 'old': '4. Научные материалы (с 2023 года)/', 'oart': '4. Научные материалы (с 2023 года)/'}
def pick(ix, q):
    """Строки для одного вопроса: по каждому файлу лучший заголовок, затем отбор по порогам и лимитам."""
    seen = set(); got = collections.defaultdict(list)
    for fin, sim, body, ui in match(ix, q):
        if fin < T_LIST: break
        u = ix['U'][ui]; s = ix['src'][u['fi']]
        if u['fi'] in seen: continue
        if s.get('garbled'):
            if sim < 0.5: continue
        elif body < T_BODY: continue
        seen.add(u['fi'])
        if len(got[s['cat']]) < LIMIT[s['cat']]: got[s['cat']].append((fin, sim, body, ui))
    # статьи добора (more.py): подобраны под этот вопрос, название просмотрено в паре с вопросом; ставятся и тогда, когда общее правило их не отнесло (отметка — оценка -1)
    if 'forq' not in ix: ix['forq'] = collections.defaultdict(list); [ix['forq'][n].append(ui) for ui, u in enumerate(ix['U']) if u['kind'] in ('art', 'file') for n in ix['src'][u['fi']].get('forq', [])]
    for ui in ix['forq'].get(q['n'], []):
        if ix['U'][ui]['fi'] not in seen: seen.add(ix['U'][ui]['fi']); got[ix['src'][ix['U'][ui]['fi']]['cat']].append((-1.0, 0.0, 0.0, ui))
    return [x for c in LIMIT for x in got[c]]
def short(t, n=230):
    t = re.sub(r'\s+', ' ', t).strip(' .'); return t if len(t) <= n else t[:n].rsplit(' ', 1)[0] + '…'
def line(ix, x):
    fin, sim, body, ui = x; u = ix['U'][ui]; s = ix['src'][u['fi']]
    o = '- %s · `%s%s` — ' % (KIND[s['cat']], FOLD[s['cat']], s['show'])
    if u['kind'] == 'toc': o += '«%s», с. %d по оглавлению (страницы файла %s)' % (short(u['title']), u['p'], '%d–%d' % (u['f'], u['f2']) if u['f2'] > u['f'] else '%d' % u['f'])
    elif u['kind'] == 'art': o += '«%s»%s%s' % (short(u['title']), ' (текст в файле не извлекается, сверено только название)' if s.get('garbled') else '', ' — добор: статья найдена под этот вопрос, её название просмотрено в паре с вопросом' if fin < 0 else '')
    else: o += ('издание целиком: подобрано под этот вопрос, оглавление и страницы по теме вопроса просмотрены' if s.get('qread') else 'издание целиком: с темой вопроса совпало его название (привязка по общему правилу, закреплена вручную)' if s.get('qpin') else 'издание целиком: подобрано под этот вопрос по названию, содержание не читалось') if fin < 0 else 'издание целиком: с темой вопроса совпало его название'
    return o
def ranges(ns):
    out = []; a = b = None
    for n in ns:
        if a is None: a = b = n
        elif n == b + 1: b = n
        else: out.append((a, b)); a = b = n
    if a is not None: out.append((a, b))
    return ', '.join('%d' % x if x == y else '%d–%d' % (x, y) for x, y in out)
def write(d, ix):
    D = DISC[d][0]; root = os.path.join(ROOT, D, '2. Источники'); res = {q['n']: pick(ix, q) for q in ix['qs']}
    nq = len(ix['qs']); has = [n for n in res if res[n]]; cnt = collections.Counter(ix['src'][ix['U'][x[3]]['fi']]['cat'] for n in res for x in res[n])
    nadd = sum(1 for n in res for x in res[n] if x[0] < 0)
    qcat = collections.Counter(c for n in res for c in {ix['src'][ix['U'][x[3]]['fi']]['cat'] for x in res[n]}); ck = CHECKED[d]
    files = {c: len({ix['U'][x[3]]['fi'] for n in res for x in res[n] if ix['src'][ix['U'][x[3]]['fi']]['cat'] == c}) for c in LIMIT}
    tot = collections.Counter(s['cat'] for s in ix['src'] if s['n']); st = ix['ustat']; garb = sum(1 for s in ix['src'] if s.get('garbled'))
    o = ['# Учебные и научные материалы по вопросам', '', 'Дисциплина: «%s». Состояние на %s.' % (D, TODAY), '',
         'Файл показывает, в каком учебном или научном издании, в какой статье и в каком статистическом обзоре есть раздел на тему вопроса и на каких страницах он находится. '
         'Материалы найдены для **%d из %d вопросов**. По остальным %d вопросам подходящего заголовка не нашлось — они перечислены в конце каждого раздела.' % (len(has), nq, nq - len(has)), '',
         '| Вид материала | Файлов в папке | Файлов, попавших в привязку | Вопросов с таким материалом | Строк |', '|---|---|---|---|---|']
    for c, nm in (('lit', 'Учебные издания (папка 3)'), ('sci', 'Научные издания: сборники, журналы, монографии (папка 4)'), ('art', 'Статьи (папка 4, подпапка «Статьи»)'), ('emp', 'Эмпирические материалы (папка 5), только файлы PDF'),
                  ('old', 'Издания и лекции 2020–2022 годов (папка 4, подпапка «Издания 2020–2022 годов (сверить с действующими актами)»)'), ('oart', 'Статьи 2020–2022 годов (та же подпапка)')):
        if not tot[c] and c in ('old', 'oart'): continue
        o.append('| %s | %d | %d | %d | %d |' % (nm, tot[c], files[c], qcat[c], cnt[c]))
    o += ['', '## Как составлена привязка', '',
          'Привязка сделана программой, глазами тексты не читались. Сравнивались не страницы, а заголовки:', '',
          '- у изданий — строки оглавления (главы, параграфы, темы; в сборниках и журналах — названия статей) и название издания целиком;',
          '- у статей — название и аннотация.', '',
          'Заголовок попадает в список, если выполнены два условия. Первое: его слова в достаточной мере совпадают со словами вопроса; редкие слова весят больше, а слова, общие для всей дисциплины, — меньше. '
          'Второе: слова вопроса действительно встречаются в тексте этого раздела (на страницах от его начала до следующего заголовка).', '',
          'В оглавлениях удалось разобрать %d %s; из них страницу в файле удалось определить у всех, что вошли в сравнение. Оглавление разобрано у %d из %d изданий и обзоров; остальные %d сравнивались только по названию.'
          % (st['записей'], 'заголовков' , st['с оглавлением'], st['с оглавлением'] + st['без оглавления'], st['без оглавления']), '',
          '## Как читать строку', '',
          '- В обратных кавычках — путь к файлу внутри папки `2. Источники`.',
          '- «с. N по оглавлению» — номер страницы, напечатанный в оглавлении самого издания. На него и нужно ссылаться в ответе, предварительно открыв страницу.',
          '- «страницы файла» — порядковые номера листов PDF: от листа, где начинается раздел, до листа, где начинается следующий заголовок. По ним раздел удобно открыть. Номер листа определён по тексту или по общему сдвигу нумерации и может отличаться от настоящего на один-два листа: при проверке 300 случайных строк (по обеим дисциплинам) заголовок нашёлся на указанном листе в 290 случаях. Проверка сделана до добора статей; издания и правило с тех пор не менялись.',
          '- На один вопрос даётся не более трёх учебных изданий, трёх научных изданий, трёх статей и двух эмпирических материалов; внутри каждого вида первыми идут самые близкие.', '',
          '## Чего эта привязка не даёт', '',
          '- Строка означает: заголовок раздела о том же, о чём вопрос, и слова вопроса в разделе есть. Она не означает, что раздел отвечает на вопрос полностью и что он соответствует действующему законодательству. Перед ссылкой в ответе раздел нужно прочитать.',
          '- Часть строк указывает на смежную тему, а не на сам вопрос: например, к вопросу о подразделении Госавтоинспекции или собственной безопасности программа подбирает раздел учебника о полиции или органах внутренних дел в целом. Попадаются и строки мимо темы — когда совпали слова, а предмет другой (к «оперативному эксперименту» подобран «следственный эксперимент»). Заголовок приведён в строке, чтобы это было видно сразу.',
          '- Насколько привязка точна, проверено только на малой выборке, сделанной до добора статей (правило с тех пор не менялось): из %d случайных строк этого файла, просмотренных глазами по заголовкам, %d относятся прямо к теме вопроса, %d — к смежной теме, %d — мимо темы. Остальные строки, поставленные по правилу, не просматривались.' % ck,
          '- Строки с пометкой «добор» (их %d) поставлены иначе: статья найдена поиском по теме именно этого вопроса, и её название просмотрено в паре с вопросом. Текст статьи при этом не читался; часть таких статей освещает вопрос с одной стороны или на материале другой службы.' % nadd,
          '- Вопрос без строк — не значит, что материала по нему нет. Это значит, что ни один заголовок не совпал с вопросом достаточно близко; нужное может находиться внутри раздела с общим названием. Для таких вопросов остаются списки по разделам перечня: `3. Учебная литература/Литература по разделам перечня.md` и `4. Научные материалы (с 2023 года)/Научные материалы по разделам перечня.md`.',
          '- Поиск по тексту страниц без опоры на заголовки пробовался и в привязку не включён: при выборочной проверке он ошибался примерно в половине случаев.',
          '- %d %s с неизвлекаемым текстом сверены только по названию. Файлы XLS и XLSX из папки 5 (формы судебной статистики) в привязку не входят.' % (garb, 'статья' if garb % 10 == 1 and garb != 11 else 'статей'), '']
    js = []
    o += ['## Сколько вопросов с материалами по разделам', '', '| Раздел | Вопросов | С материалами | Без материалов |', '|---|---|---|---|']
    for pn, title in ix['parts']:
        ns = [q['n'] for q in ix['qs'] if q['part'] == pn]; h = sum(1 for n in ns if res[n]); o.append('| %d. %s | %d | %d | %d |' % (int(pn), title, len(ns), h, len(ns) - h))
    o.append('')
    for pn, title in ix['parts']:
        o += ['## Раздел %d. %s' % (int(pn), title), '']; none = []
        for q in ix['qs']:
            if q['part'] != pn: continue
            if not res[q['n']]: none.append(q['n']); continue
            o += ['**%d. %s**' % (q['n'], q['text']), ''] + [line(ix, x) for x in res[q['n']]] + ['']
            for fin, sim, body, ui in res[q['n']]:
                u = ix['U'][ui]; s = ix['src'][u['fi']]
                js.append(dict(q=q['n'], file=s['rel'], cat=s['cat'], kind=u['kind'], title=u['title'], p=u.get('p'), f=u.get('f'), f2=u.get('f2'), score=round(max(fin, 0), 3), sim=round(sim, 3), body=round(body, 3), how='добор' if fin < 0 else 'правило'))
        if none: o += ['Без совпадений по заголовкам (%d): вопросы %s.' % (len(none), ranges(none)), '']
    open(os.path.join(root, OUT), 'w', encoding='utf-8').write('\n'.join(o))
    json.dump(js, open(os.path.join(HERE, 'byq_%s.json' % d), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    # --- отметка в реестре
    rp = os.path.join(root, 'Реестр источников.md'); r = open(rp, encoding='utf-8').read()
    blk = ('<!-- BYQ-BEGIN -->\n## Привязка учебных и научных материалов к вопросам\n\nСостояние на %s. В файле `%s` к вопросам перечня подобраны разделы учебных и научных изданий, статьи и обзоры на ту же тему с указанием страниц. '
           'Материалы найдены для %d из %d вопросов, по остальным подходящего заголовка не нашлось (учебные издания — для %d, научные издания — для %d, статьи — для %d, эмпирические материалы — для %d). '
           'Привязка сделана программой по заголовкам оглавлений и названиям статей, тексты не читались; как она составлена и чего не даёт — в начале самого файла. '
           'ДОБОР'
           'Скрипт: `.github/downloader/books/byq.py`, данные: `.github/downloader/books/byq_%s.json`.\n<!-- BYQ-END -->\n' % (TODAY, OUT, len(has), nq, qcat['lit'], qcat['sci'], qcat['art'], qcat['emp'], d))
    blk = blk.replace('ДОБОР', 'Из строк файла %d поставлено при доборе статей под отдельные вопросы (пометка «добор»): название статьи просмотрено в паре с вопросом. ' % nadd if nadd else '')
    if '<!-- BYQ-BEGIN -->' in r: r = r[:r.index('<!-- BYQ-BEGIN -->')] + blk + r[r.index('<!-- BYQ-END -->') + len('<!-- BYQ-END -->\n'):]
    else:
        i = r.index('## Б. Как составлен перечень вопросов'); r = r[:i] + blk + '\n' + r[i:]
    open(rp, 'w', encoding='utf-8').write(r)
    # --- контрольные суммы: пересчитываются только строки файлов .md, новый файл добавляется
    import hashlib
    cp = os.path.join(root, 'Контрольные суммы SHA-256.txt'); sums = {}
    for l in open(cp, encoding='utf-8'):
        if l.strip(): h, pth = l.rstrip('\n').split('  ', 1); sums[pth] = h
    sums.setdefault(OUT, '')
    for pth in list(sums):
        if not os.path.exists(os.path.join(root, pth)): del sums[pth]
    for pth in sums:
        if pth.endswith('.md'): sums[pth] = hashlib.sha256(open(os.path.join(root, pth), 'rb').read()).hexdigest()
    open(cp, 'w', encoding='utf-8').write(''.join('%s  %s\n' % (sums[pth], pth) for pth in sorted(sums)))
    print('%s: вопросов с материалами %d из %d; строк %s; файлов %s' % (d, len(has), nq, dict(cnt), files))
    return res
if __name__ == '__main__':
    for d in (sys.argv[1:] or ['g', 's']):
        ix = build(d); units(ix); write(d, ix)
