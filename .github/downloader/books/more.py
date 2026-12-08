# -*- coding: utf-8 -*-
"""Добор статей 2023 года и новее под вопросы, для которых привязка (byq.py) не нашла ни одного материала.
Дисциплины: «Деятельность Госавтоинспекции» (g), «Обеспечение собственной безопасности органов внутренних дел» (s).
Команды:
  queries  — запросы к cyberleninka.ru по каждому вопросу без материалов (cyber_q2_<d><n>.txt) и задания на поиск (shards/r50_*);
  queries3 — третий круг: запросы по отдельным предложениям вопроса и по номеру статьи для вопросов, оставшихся без материалов (cyber_q3_*, shards/r54_*);
  select   — отбор статей по результатам поиска (cyber2_<d><n>.tsv): название и аннотация сравниваются с вопросом, не более двух статей на вопрос;
             пишет cyber_<d>_selected2.json и задания на загрузку (shards/r51_*);
  place    — проверка и раскладка загруженных файлов (.work/art2) в «Статьи», дополнение manifest_sci.json.
После place: python3 sci_place.py registry; python3 byq.py g s."""
import os, re, sys, json, math, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, HERE)
import byq
NSH = {'g': 3, 's': 3}           # на сколько заданий делится поиск
DEBUG = bool(os.environ.get('MORE_DEBUG'))
ROUND = int(os.environ.get('MORE_ROUND', '2'))    # круг добора: 2 — запрос целой темой вопроса; 3 — запросы по отдельным предложениям вопроса и по номеру статьи; 4 — ответы поиска из баз других дисциплин
PER_Q = 2                        # статей на один вопрос
T_SEL = 0.30                     # порог сходства названия и аннотации с вопросом; отобранное затем просматривается глазами (DROP2)
T_CROSS = 0.15                   # надбавка к порогу, если статья найдена не по запросу этого вопроса, а по другому запросу (в том числе на этапе 4)
T_NOCTX = {'g': 0.45, 's': 0.50}  # то же для статей, у которых нет признака дисциплины или правовой темы (общая тема: досмотр, взятка; техника, организация движения)
GEN = [(r'подразделени\w+ собственной безопасности', 'органов внутренних дел'), (r'сотрудник\w* подразделени\w+ собственной безопасности', 'сотрудников органов внутренних дел')]
LEAD = re.compile(r'^(судебная практика|практика судов|позиции? (конституционного|верховного) суда( российской федерации)?|разъяснения пленума верховного суда( российской федерации)?)\s+(по (делам|искам|спорам|жалобам|вопросам)\s+)?(о|об|по)?\s*', re.I)
# снято после просмотра названий (шесть знаков ключа): другая сфера или ведомство, техническая или слишком общая статья, с вопросом совпали только слова
DROP2 = {'g': '4f5787 cce647 0fbbdf 871c2b 3a8375 20a7d9 c9ff16 35a1cf 0423f7 a1c74a c633d6 e84e63 1fe3db '
              '9bad43 611735 295671 e41090 e23bf9 142d55 8f6119 d16685 e62222 68fa76 77f658 6e768b 975c19 b1720a 3eda63 efe038 e23def 7d4562 3a08c1 d2daab bb8e78 d0384e b9888e '
              '3a9b5c fe9c07 7d8d5f a61706 e142c7 61e7d5 2be439 103116 361d84 52d50d 918df0 a19bfd 2c5193 4bc8b0 5deecd 3c3081 4005db 6f99f5 16b722 76f47b 846f96 25697c 70044f 8bef64 0006e5 96e993 1dd9c4 83175f '
              'd0de35 982b0c f8e0ea 6e3314 5a9bd2 6b2dee f85924 cda055 2ad2db 3b1c2d'.split(),
         's': '043b49 215e8a a73fe9 127c1e 39c171 ed69ed a9080f a7f09c 55dbfc 043455 d12252 46b006 8deaef 2be889 7be0a9 add274 576ff0 6c4cc2 2e1d0d 9feeee da7769 a1548e 0a0eff e725b4 2468f2 921495 98ae71 26ce6f 1a9b51 72e608 5ba42f 2a07c7 '
              '2749bd 319a22 74802a 375390 6980b4 3615cb 3a2de4 820e32 12b2be c238ea 26bcc6 ae60b1 aa0018 34e9d6 05084d df7ae7 2aeaa4 a9be36 8d0418 be7499 93f2f7 '
              'cda6ca 14864f d3bf58 e3b729 0d3c5c e9984b ca0863 cc1839 64c74c 867dc4 21f3e7 62abb3 7c6a31 2509d2 5009f7 38fc6f 109d45 5e3c46'.split()}
# после просмотра статья отнесена к другому вопросу, чем подобрала программа
FIX_Q = {'g': {'33b60f': [730]}, 's': {}}
def uncovered(d):
    qs, parts = byq.questions(d); fx = os.path.join(HERE, 'more_unc%s_%s.txt' % ('' if ROUND == 2 else ROUND, d))
    if os.path.exists(fx):                      # список зафиксирован на момент добора: после добора привязка пересчитывается
        keep = {int(l) for l in open(fx, encoding='utf-8') if l.strip()}; return [q for q in qs if q['n'] in keep], qs
    have = {x['q'] for x in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8'))}
    return [q for q in qs if q['n'] not in have], qs
def query(text):
    """Поисковый запрос из вопроса: тема до двоеточия, без скобок и вводных слов, не длиннее 12 слов."""
    t = byq.head(text); t = re.sub(r'[«»"]', '', t); t = re.sub(r'\s+', ' ', t).strip(' .')
    t = LEAD.sub('', t)
    w = t.split()
    if len(w) > 12:
        cut = ' '.join(w[:12]); m = max(cut.rfind(','), cut.rfind('.'))
        t = cut[:m] if m > 40 else cut
    t = t.strip(' ,.;—–-')
    while re.search(r'\s(и|в|во|на|с|со|по|или|а|к|о|об|от|для|при|их|его|как|за|у|из)$', t, re.I): t = t.rsplit(' ', 1)[0].strip(' ,.;—–-')
    return t
def queries():
    for d in 'gs':
        unc, qs = uncovered(d); rows = []
        for q in unc:
            a = query(q['text']); v = [a]
            if d == 's':
                b = a
                for pat, rep in GEN[::-1]: b = re.sub(pat, rep, b, flags=re.I)
                if b != a: v.append(b)
            if d == 'g' and not re.search(r'дорожн|транспорт|водител|госавтоинспекц|автомобил|пешеход', a, re.I): v = [a + ' Госавтоинспекция дорожное движение']
            if d == 's' and not re.search(r'сотрудник|внутренних дел|полици|собственной безопасности|мвд|должностн|служб|коррупц', a, re.I): v = [a + ' сотрудники органов внутренних дел']
            for x in v: rows.append('%d\t%s' % (q['n'], x))
        n = NSH[d]; per = (len(rows) + n - 1) // n
        for i in range(n):
            lf = 'cyber_q2_%s%d.txt' % (d, i + 1); open(os.path.join(HERE, lf), 'w', encoding='utf-8').write('\n'.join(rows[i * per:(i + 1) * per]) + '\n')
            open(os.path.join(DL, 'shards', 'r50_cyb_%s%d.tsv' % (d, i + 1)), 'w', encoding='utf-8').write('cybersearch\t.github/downloader/books/%s#15\t.github/downloader/books/cyber2_%s%d.tsv\n' % (lf, d, i + 1))
        print(d, 'вопросов без материалов', len(unc), 'из', len(qs), '; запросов', len(rows), '; заданий', n)
ROAD = r'дорожн|транспорт|водител|госавтоинспекц|автомобил|пешеход|дпс|движени|дтп'
OVD = r'сотрудник|внутренних дел|полици|собственной безопасности|мвд|должностн|служб|коррупц|взят'
def clauses(text, d):
    """Запросы третьего круга: каждое предложение вопроса отдельно (до двоеточия, не длиннее восьми слов) и запрос по номеру статьи."""
    t = re.sub(r'\([^)]*\)', ' ', text); t = re.sub(r'[«»"]', '', t); out = []
    for sent in re.split(r'(?<=[а-яё])\.\s+', t):
        c = LEAD.sub('', sent.split(':')[0].strip(' .')); w = c.split()
        if len(w) > 8:
            cut = ' '.join(w[:8]); m = cut.rfind(','); c = cut[:m] if m > 25 else cut
        c = c.strip(' ,.;—–-')
        while re.search(r'\s(и|в|во|на|с|со|по|или|а|к|о|об|от|для|при|их|его|как|за|у|из)$', c, re.I): c = c.rsplit(' ', 1)[0].strip(' ,.;—–-')
        sig = [x for x in byq.tokens(c) if x not in byq.STRUCT]
        if len(sig) < 2: continue
        if len(sig) < 4 and not re.search(ROAD if d == 'g' else OVD, c, re.I): c += ' Госавтоинспекция' if d == 'g' else ' сотрудник органов внутренних дел'
        if d == 's':
            for pat, rep in GEN[::-1]: c = re.sub(pat, rep, c, flags=re.I)
        out.append(c)
    m = re.search(r'стать\w+\s+(\d+(?:\.\d+)*(?:,\s*\d+(?:\.\d+)*)*(?:\s+и\s+\d+(?:\.\d+)*)?)\s+(КоАП|УК|УПК)', text)
    if m:
        first = ' '.join(LEAD.sub('', re.sub(r'\([^)]*\)', ' ', text)).split(':')[0].split('.')[0].split()[:5]).strip(' ,.;')
        out.append('статья %s %s РФ %s' % (re.split(r',|\s+и\s+', m.group(1))[0], m.group(2), first))
    return out
def queries3():
    for d in 'gs':
        qs, parts = byq.questions(d); have = {x['q'] for x in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8'))}
        fx = os.path.join(HERE, 'more_unc3_%s.txt' % d)
        if not os.path.exists(fx): open(fx, 'w', encoding='utf-8').write(''.join('%d\n' % q['n'] for q in qs if q['n'] not in have))
        keep = {int(l) for l in open(fx, encoding='utf-8') if l.strip()}; unc = [q for q in qs if q['n'] in keep]
        old = collections.defaultdict(set)
        for i in range(1, NSH[d] + 1):
            for l in open(os.path.join(HERE, 'cyber_q2_%s%d.txt' % (d, i)), encoding='utf-8'):
                if l.strip(): n, q = l.rstrip('\n').split('\t'); old[int(n)].add(q.lower())
        rows = []
        for q in unc:
            seen = set(old[q['n']])
            for c in clauses(q['text'], d)[:3]:
                if c.lower() in seen or any(c.lower() == o[:len(c)] and len(o.split()) - len(c.split()) <= 3 for o in old[q['n']]): continue
                seen.add(c.lower()); rows.append('%d\t%s' % (q['n'], c))
        n = NSH[d]; per = (len(rows) + n - 1) // n
        for i in range(n):
            lf = 'cyber_q3_%s%d.txt' % (d, i + 1); open(os.path.join(HERE, lf), 'w', encoding='utf-8').write('\n'.join(rows[i * per:(i + 1) * per]) + '\n')
            open(os.path.join(DL, 'shards', 'r54_cyb_%s%d.tsv' % (d, i + 1)), 'w', encoding='utf-8').write('cybersearch\t.github/downloader/books/%s#15\t.github/downloader/books/cyber3_%s%d.tsv\n' % (lf, d, i + 1))
        print(d, 'вопросов без материалов', len(unc), '; новых запросов', len(rows), '; вопросов с новым запросом', len({r.split('\t')[0] for r in rows}))
OTHER = ['cyber.tsv', 'cyber2.tsv', 'cyber3.tsv', 'cyber4.tsv', 'd5/cyber_gpp.tsv', 'd5/cyber_tp.tsv', 'd5/cyber_tsp.tsv', 'd5/cyber_tsp2.tsv', 'd5/cyber_up.tsv', 'd5/cyber_upp.tsv', 'd5/cyber_x3.tsv', 'd5/cyber_x4.tsv',
         'krim/cyber1.tsv', 'krim/cyber2.tsv', 'krim/cyber3.tsv']
def results(d):
    rows = []
    for rnd in range(2, min(ROUND, 3) + 1):
        for i in range(1, NSH[d] + 1):
            p = os.path.join(HERE, 'cyber%d_%s%d.tsv' % (rnd, d, i))
            if os.path.exists(p): rows += [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8') if l.strip()]
    return rows
def select():
    import sci
    for d in 'gs':
        rows = results(d)
        if not rows: print(d, 'нет результатов поиска'); continue
        # ответы поиска этапа 4 (по разделам): из них берётся то, что тогда не отбиралось, и сравнивается со всеми вопросами без материалов
        rows += [l.rstrip('\n').split('\t')[:8] + ['этап 4'] for l in open(os.path.join(HERE, 'cyber_%s.tsv' % d), encoding='utf-8') if l.strip()]
        if ROUND >= 4:      # четвёртый круг: ответы поиска статей, сохранённые при сборе баз других дисциплин этого хранилища (тот же сайт, тот же формат)
            for f in OTHER: rows += [l.rstrip('\n').split('\t')[:8] + ['этап 4'] for l in open(os.path.join(DL, f), encoding='utf-8') if l.strip() and l.count('\t') >= 7]
        unc, qs = uncovered(d); byn = {q['n']: q for q in qs}; st = collections.Counter(); errs = [r for r in rows if len(r) > 1 and r[1] == 'ОШИБКА']
        for q in qs:
            q['terms'] = sorted(set(byq.tokens(q['text']))); q['head'] = set(byq.tokens(byq.head(q['text'])))
        qf = collections.Counter(t for q in qs for t in q['terms']); lo, hi = 0.01 * len(qs), 0.10 * len(qs)
        qw = {t: 1.0 if n <= lo else (0.4 if n >= hi else 1.0 - 0.6 * math.log(n / lo) / math.log(hi / lo)) for t, n in qf.items()}
        # уже имеющееся и уже отвергнутое: всё, что отбиралось на этапе 4
        old = {c['slug'] for c in json.load(open(os.path.join(HERE, 'cyber_%s_selected.json' % d), encoding='utf-8'))}
        if ROUND > 2: old |= {c['slug'] for c in json.load(open(os.path.join(HERE, 'cyber_%s_selected2.json' % d), encoding='utf-8')) if c.get('round', 2) < ROUND}   # отобранное на прошлых кругах добора (взятое и снятое) повторно не рассматривается
        arts = {}; hits = collections.defaultdict(set); seen_t = {}
        for r in rows:
            if len(r) < 8 or r[1] == 'ОШИБКА': continue
            tag, year, vak, journal, authors, title, link, abstr = r[:8]; own_q = r[-1] != 'этап 4'; st['строк' if own_q else 'строк этапа 4'] += 1
            if not link or not authors.strip(): continue
            if link in old: st['уже отбиралась раньше'] += 1; continue
            tl = title.lower().replace('ё', 'е'); al = abstr.lower().replace('ё', 'е')
            if link not in arts:
                if sci.BAD.search(title) or sci.BAD.search(journal): st['иностранное, историческое'] += 1; continue
                if sum(1 for c in title if 'a' <= c.lower() <= 'z') > len(title) * 0.4: st['название не на русском'] += 1; continue
                if re.search(sci.NEG[d], tl): st['другая отрасль'] += 1; continue
                ctx = bool(re.search(sci.CTX[d], tl) or len(re.findall(sci.CTX[d], al)) >= 2)      # признак дисциплины: без него статья берётся только при близком совпадении с вопросом
                legal = bool(re.search(sci.LEGAL, tl) or len(re.findall(sci.LEGAL, al)) >= 2)   # правовая тема: без неё (техника, организация движения, психология) — тоже только при близком совпадении
                if not ctx and not legal: st['ни признака дисциплины, ни правовой темы'] += 1; continue
                nt = re.sub(r'[^а-яa-z0-9]+', '', tl)
                if nt in seen_t and seen_t[nt] != link: st['повтор названия'] += 1; continue
                seen_t[nt] = link
                arts[link] = dict(slug=link, year=year, vak=bool(vak), journal=journal, authors=authors, title=title, ann=abstr[:300], own=set(byq.tokens(title)), ext=set(byq.tokens(abstr)), ctx=ctx and legal)
            if own_q: hits[int(tag)].add(link)
        df = collections.Counter(t for a in arts.values() for t in a['own'] | a['ext']); n = len(arts) or 1
        idf = lambda t: math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
        for a in arts.values():
            w = {t: 0.35 for t in a['ext']}; w.update({t: 1.0 for t in a['own']}); a['w'] = {t: x * idf(t) * (byq.SW if t in byq.STRUCT else 1.0) for t, x in w.items()}
            a['norm'] = math.sqrt(sum(x * x for x in a['w'].values())) or 1.0
        chosen = collections.OrderedDict(); perq = {}; ALL = []
        for qn in sorted(q['n'] for q in unc):
            q = byn[qn]; qv = {t: idf(t) * (1.0 if t in q['head'] else 0.3) * qw[t] * (byq.SW if t in byq.STRUCT else 1.0) for t in q['terms']}
            qn_ = math.sqrt(sum(x * x for t, x in qv.items() if t in q['head'])) or 1.0; cand = []
            for link, a in arts.items():
                own = link in hits[qn]; sh = [t for t in qv if t in a['w']]
                if not sh or (all(t in byq.STRUCT for t in sh) and len(sh) < 3): continue
                # слова темы вопроса должны быть в названии: совпадения с одной аннотацией мало
                if not any(t in a['own'] and t not in byq.STRUCT for t in q['head']): continue
                sim = min(1.0, sum(qv[t] * a['w'][t] for t in sh) / (qn_ * a['norm']))
                if sim >= (T_SEL if a['ctx'] else T_NOCTX[d]) + (0 if own else T_CROSS): cand.append((own, sim + (0.02 if a['vak'] else 0) + {'2026': 0.02, '2025': 0.02, '2024': 0.01}.get(a['year'], 0), sim, link))
            cand.sort(reverse=True); perq[qn] = cand[:PER_Q]; ALL.extend((sim, qn, link, arts[link]['ctx']) for _, _, sim, link in cand)
            for own, _, sim, link in cand[:PER_Q]:
                c = chosen.setdefault(link, dict({k: arts[link][k] for k in ('slug', 'year', 'vak', 'journal', 'authors', 'title', 'ann', 'ctx')}, t=[], q=[], sim=0, cross=not own))
                if q['part'] not in c['t']: c['t'].append(q['part'])
                c['q'].append(qn); c['sim'] = max(c['sim'], round(sim, 3))
        # отбор накопительный: отобранное при прежних запусках остаётся как было, новое добавляется в конец
        fp = os.path.join(HERE, 'cyber_%s_selected2.json' % d); sel = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else []; was = {c['slug'] for c in sel}
        for link, c in chosen.items():
            if link in was: continue
            c['n'] = 'b' + d + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]; c['round'] = ROUND; sel.append(c)
        json.dump(sel, open(os.path.join(HERE, 'cyber_%s_selected2.json' % d), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        got = len({n for c in sel for n in c['q']})
        if DEBUG: json.dump([(a, b, arts[c]['title'], e) for a, b, c, e in ALL], open('/tmp/all_%s.json' % d, 'w', encoding='utf-8'), ensure_ascii=False)
        print(d.upper(), 'вопросов без материалов', len(unc), '; запросов с ответом', len({r[0] for r in rows}), '; ошибок поиска', len(errs), '; строк', st['строк'], dict(st))
        print('  прошло фильтры статей', len(arts), '; отобрано', len(sel), '(ВАК %d)' % sum(c['vak'] for c in sel), 'по годам', dict(sorted(collections.Counter(c['year'] for c in sel).items())), '; вопросов со статьёй', got, 'из', len(unc))
        placed = {m['key'] for m in json.load(open(os.path.join(HERE, 'manifest_sci.json'), encoding='utf-8')) if m.get('batch') == 2 and m[d]}
        need = [c for c in sel if c['n'][2:] not in DROP2[d] and c['n'] not in placed and not os.path.exists(os.path.join(ROOT, '.work', 'art2', c['n'] + '.pdf'))]
        print('  снято после просмотра названий', sum(1 for c in sel if c['n'][2:] in DROP2[d]), '; к загрузке', len(need))
        k = 2; b = [[] for _ in range(k)]
        for i, c in enumerate(need): b[i % k].append(c)
        for i, x in enumerate(b, 1):
            with open(os.path.join(DL, 'shards', 'r%s_art_%s%d.tsv' % (os.environ.get('MORE_SHARD', '51'), d, i)), 'w', encoding='utf-8') as f:
                for c in x: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/art2/%s.pdf\n' % (c['slug'], c['n']))
def place():
    import sci_place as P          # после импорта рабочий каталог — корень репозитория
    S5 = P.S5; man = json.load(open(P.MAN, encoding='utf-8')); st = collections.Counter(); bad = {'g': [], 's': []}; have = {}
    fp = os.path.join(HERE, 'more_fail.json'); prev = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else {}
    for d in 'gs': bad[d] = [tuple(x) for x in prev.get(d, [])]
    for d in 'gs':
        sel = json.load(open(os.path.join(HERE, 'cyber_%s_selected2.json' % d), encoding='utf-8'))
        p5 = os.path.join(HERE, 'cyber_%s_selected5.json' % d)      # точечный добор: запросы написаны вручную, статьи отобраны просмотром названий
        if os.path.exists(p5): sel = sel + json.load(open(p5, encoding='utf-8'))
        have[d] = {m['key'] for m in man if m.get('batch') == 2 and m[d]}
        taken = {m['name'].lower() for m in man if m['cat'] == 'art' and m[d]}; shas = {m['sha'] for m in man if m['cat'] == 'art' and m[d]}
        for c in sel:
            if c['n'][2:] in DROP2[d]: st['снято после просмотра названий (%s)' % d] += 1; continue
            if c['n'] in have[d]: st['разложена раньше (%s)' % d] += 1; continue      # раскладка накопительная: разложенное на прошлых кругах не трогается
            if any(x[0] == c['n'] for x in bad[d]): st['не взята раньше (%s)' % d] += 1; continue
            src = os.path.join(ROOT, '.work', 'art2', c['n'] + '.pdf')
            if not os.path.exists(src): st['статья не загружена (%s)' % d] += 1; bad[d].append((c['n'], 'не загружена', c['title'])); continue
            data = open(src, 'rb').read(); pages, text = P.pdf_info(data)
            if not pages or len(text.strip()) < 200: st['брак статьи (%s)' % d] += 1; bad[d].append((c['n'], 'нет текстового слоя' if pages else 'не PDF', c['title'])); continue
            sha = hashlib.sha256(data).hexdigest()
            if sha in shas: st['тот же файл уже есть (%s)' % d] += 1; continue
            shas.add(sha); garbled = len(re.findall('[а-яё]', text.lower())) < 300
            al = [S5.author(a).split()[0].replace('ѐ', 'ё') for a in re.split(r'[,;]\s*', c['authors']) if a.strip() and not re.search(r'центр|университет|институт|академи|мвд', a, re.I)]
            au = ', '.join(al[:2]) + (' и др.' if len(al) > 2 else '')
            if len(au) > 60: au = al[0] + ' и др.'
            title = P.art_title(c['title']); name = P.art_name(S5.clean(au), title, c['journal'], c['year'])
            base, k = name, 2
            while name.lower() in taken: name = base[:-4] + ' (%d).pdf' % k; k += 1
            taken.add(name.lower())
            P.put(data, [os.path.join(ROOT, P.DISC[d], P.D4A, name)])
            e = dict(key=c['n'], cat='art', authors=au, title=title, kind='статья', what='', pub=c['journal'], year=int(c['year']), pages=pages, size=len(data), sha=sha,
                     name=name, g=[], s=[], url='https://cyberleninka.ru' + c['slug'], vak=bool(c['vak']), origin='cyberleninka.ru', garbled=garbled, batch=2, round=c.get('round', 2), q=sorted(FIX_Q[d].get(c['n'][2:], c['q'])))
            e[d] = sorted(c['t']); man.append(e); st['статей (%s)' % d] += 1
    json.dump(man, open(P.MAN + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=0); os.replace(P.MAN + '.tmp', P.MAN)
    json.dump({d: [x for x in bad[d] if x[1] != 'не загружена'] for d in 'gs'}, open(os.path.join(HERE, 'more_fail.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)   # незагруженное — не брак: загрузку можно повторить
    print(dict(st)); print('макс. длина имени, байт:', max(len(m['name'].encode('utf-8')) for m in man))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'queries': queries()
    elif cmd == 'queries3': queries3()
    elif cmd == 'select': select()
    elif cmd == 'place': place()
    else: print(__doc__)
