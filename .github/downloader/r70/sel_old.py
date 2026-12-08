# -*- coding: utf-8 -*-
"""Круг 1 нового сбора: отбор статей 2018–2022 годов (cyberleninka.ru) под вопросы без учебной и научной литературы.
Правило то же, что в books/more.py select: название и аннотация сравниваются с вопросом, не более двух статей на вопрос.
Запуск: python3 sel_old.py [show] — пишет r70/sel_old.json и задание на загрузку shards/r74_art*.tsv"""
import os, re, sys, json, math, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, os.path.join(DL, 'books'))
import byq, sci
import more as M
d = 'g'; W = os.path.join(ROOT, '.work', 'r70')
# снято после просмотра названий (шесть знаков ключа)
DROP = set(l.split()[0] for l in open(os.path.join(HERE, 'sel_old_drop.txt'), encoding='utf-8') if l.strip()) if os.path.exists(os.path.join(HERE, 'sel_old_drop.txt')) else set()
def run(show):
    rows = []
    for f in ('cyold1.tsv', 'cyold2.tsv'):
        rows += [l.rstrip('\n').split('\t') for l in open(os.path.join(W, f), encoding='utf-8') if l.strip()]
    qs, _ = byq.questions(d); byn = {q['n']: q for q in qs}
    unc = {int(l) for l in open(os.path.join(HERE, 'unc.txt'), encoding='utf-8') if l.strip()}
    for q in qs:
        q['terms'] = sorted(set(byq.tokens(q['text']))); q['head'] = set(byq.tokens(byq.head(q['text'])))
    qf = collections.Counter(t for q in qs for t in q['terms']); lo, hi = 0.01 * len(qs), 0.10 * len(qs)
    qw = {t: 1.0 if n <= lo else (0.4 if n >= hi else 1.0 - 0.6 * math.log(n / lo) / math.log(hi / lo)) for t, n in qf.items()}
    old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
    st = collections.Counter(); arts = {}; hits = collections.defaultdict(set); seen_t = {}
    for r in rows:
        if len(r) < 8 or r[1] == 'ОШИБКА': st['ошибок поиска'] += r[1] == 'ОШИБКА'; continue
        tag, year, vak, journal, authors, title, link, abstr = r[:8]; st['строк'] += 1
        if not link or not authors.strip(): continue
        if link in old: st['уже в базе'] += 1; continue
        tl = title.lower().replace('ё', 'е'); al = abstr.lower().replace('ё', 'е')
        if link not in arts:
            if sci.BAD.search(title) or sci.BAD.search(journal): st['иностранное, историческое'] += 1; continue
            if sum(1 for c in title if 'a' <= c.lower() <= 'z') > len(title) * 0.4: st['название не на русском'] += 1; continue
            if re.search(sci.NEG[d], tl): st['другая отрасль'] += 1; continue
            ctx = bool(re.search(sci.CTX[d], tl) or len(re.findall(sci.CTX[d], al)) >= 2)
            legal = bool(re.search(sci.LEGAL, tl) or len(re.findall(sci.LEGAL, al)) >= 2)
            if not ctx and not legal: st['ни признака дисциплины, ни правовой темы'] += 1; continue
            nt = re.sub(r'[^а-яa-z0-9]+', '', tl)
            if nt in seen_t and seen_t[nt] != link: st['повтор названия'] += 1; continue
            seen_t[nt] = link
            arts[link] = dict(slug=link, year=year, vak=bool(vak), journal=journal, authors=authors, title=title, ann=abstr[:300], own=set(byq.tokens(title)), ext=set(byq.tokens(abstr)), ctx=ctx and legal)
        hits[int(tag)].add(link)
    df = collections.Counter(t for a in arts.values() for t in a['own'] | a['ext']); n = len(arts) or 1
    idf = lambda t: math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
    for a in arts.values():
        w = {t: 0.35 for t in a['ext']}; w.update({t: 1.0 for t in a['own']}); a['w'] = {t: x * idf(t) * (byq.SW if t in byq.STRUCT else 1.0) for t, x in w.items()}
        a['norm'] = math.sqrt(sum(x * x for x in a['w'].values())) or 1.0
    chosen = collections.OrderedDict()
    for qn in sorted(unc):
        q = byn[qn]; qv = {t: idf(t) * (1.0 if t in q['head'] else 0.3) * qw[t] * (byq.SW if t in byq.STRUCT else 1.0) for t in q['terms']}
        qn_ = math.sqrt(sum(x * x for t, x in qv.items() if t in q['head'])) or 1.0; cand = []
        for link, a in arts.items():
            own = link in hits[qn]; sh = [t for t in qv if t in a['w']]
            if not sh or (all(t in byq.STRUCT for t in sh) and len(sh) < 3): continue
            if not any(t in a['own'] and t not in byq.STRUCT for t in q['head']): continue
            sim = min(1.0, sum(qv[t] * a['w'][t] for t in sh) / (qn_ * a['norm']))
            if sim >= (M.T_SEL if a['ctx'] else M.T_NOCTX[d]) + (0 if own else M.T_CROSS):
                cand.append((own, sim + (0.02 if a['vak'] else 0) + {'2022': 0.02, '2021': 0.02, '2020': 0.01}.get(a['year'], 0), sim, link))
        cand.sort(reverse=True)
        for own, _, sim, link in cand[:M.PER_Q]:
            c = chosen.setdefault(link, dict({k: arts[link][k] for k in ('slug', 'year', 'vak', 'journal', 'authors', 'title', 'ann', 'ctx')}, t=[], q=[], sim=0))
            if q['part'] not in c['t']: c['t'].append(q['part'])
            c['q'].append(qn); c['sim'] = max(c['sim'], round(sim, 3))
    sel = []
    for link, c in chosen.items():
        c['n'] = 'o' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]; sel.append(c)
    json.dump(sel, open(os.path.join(HERE, 'sel_old.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    keep = [c for c in sel if c['n'][1:] not in DROP]
    print('строк', st['строк'], dict(st)); print('прошло фильтры', len(arts), '; отобрано', len(sel), '; снято просмотром', len(sel) - len(keep), '; ВАК', sum(c['vak'] for c in keep),
          '; по годам', dict(sorted(collections.Counter(c['year'] for c in keep).items())), '; вопросов со статьёй', len({x for c in keep for x in c['q']}), 'из', len(unc))
    if show:
        for c in sel: print('%s\t%s\t%s\t%s\t%s\t| %s' % (c['n'][1:], c['sim'], c['year'], ','.join(map(str, c['q'][:3])), c['title'][:120], byn[c['q'][0]]['text'][:90]))
    k = 2; b = [[] for _ in range(k)]
    for i, c in enumerate(keep): b[i % k].append(c)
    for i, x in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r74_art%d.tsv' % i), 'w', encoding='utf-8') as f:
            for c in x: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (c['slug'], c['n']))
if __name__ == '__main__': run(len(sys.argv) > 1)
