# -*- coding: utf-8 -*-
"""Новый сбор: отбор статей из обхода журналов по выпускам (.work/r70/journals?.tsv, 28 журналов, 2018–2026 годы).
Берутся статьи, в названии которых есть признак дисциплины (дорожное движение, Госавтоинспекция, транспортное средство…);
название сравнивается с вопросами, у которых нет раздела учебного или научного издания (включая издания до 2023 года);
не более двух статей на вопрос. Аннотаций в списках выпусков нет — сравнение только по названию.
Запуск: python3 sel_jr.py [show] [queue] — пишет r70/sel_jr.json; с «queue» — ещё и задания shards/r75_art*.tsv"""
import os, re, sys, json, math, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, os.path.join(DL, 'books'))
import byq, sci
d = 'g'; W = os.path.join(ROOT, '.work', 'r70'); T = 0.40; PER_Q = 2
dp = os.path.join(HERE, 'sel_jr_drop.txt'); DROP = {l.split()[0] for l in open(dp, encoding='utf-8') if l.strip()} if os.path.exists(dp) else set()
def run(show):
    rows = []
    for i in (1, 2, 3): rows += [l.rstrip('\n').split('\t') for l in open(os.path.join(W, 'journals%d.tsv' % i), encoding='utf-8') if l.startswith('СТАТЬЯ')]
    qs, _ = byq.questions(d); byn = {q['n']: q for q in qs}
    fx = os.path.join(HERE, 'sel_jr_need.txt')
    if os.path.exists(fx): need = {int(l) for l in open(fx, encoding='utf-8') if l.strip()}      # список зафиксирован на момент отбора
    else:
        have = collections.defaultdict(set)
        for r in json.load(open(os.path.join(DL, 'books', 'byq_g.json'), encoding='utf-8')): have[r['q']].add(r['cat'])
        need = {q['n'] for q in qs if not (have[q['n']] & {'lit', 'sci', 'old'})}
        open(fx, 'w', encoding='utf-8').write(''.join('%d\n' % n for n in sorted(need)))
    for q in qs:
        q['terms'] = sorted(set(byq.tokens(q['text']))); q['head'] = set(byq.tokens(byq.head(q['text'])))
    qf = collections.Counter(t for q in qs for t in q['terms']); lo, hi = 0.01 * len(qs), 0.10 * len(qs)
    qw = {t: 1.0 if n <= lo else (0.4 if n >= hi else 1.0 - 0.6 * math.log(n / lo) / math.log(hi / lo)) for t, n in qf.items()}
    old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
    old |= {c['slug'] for c in json.load(open(os.path.join(HERE, 'sel_old.json'), encoding='utf-8'))}
    st = collections.Counter(); arts = {}; seen_t = {}
    for r in rows:
        _, journal, year, label, authors, link, title = r[:7]; st['статей в выпусках'] += 1
        if not link or not authors.strip() or link in arts: continue
        if link in old: st['уже в базе или отбиралась'] += 1; continue
        tl = title.lower().replace('ё', 'е')
        if not re.search(sci.CTX[d], tl): continue
        st['с признаком дисциплины в названии'] += 1
        if sci.BAD.search(title): st['иностранное, историческое'] += 1; continue
        if re.search(sci.NEG[d], tl): st['другой вид транспорта'] += 1; continue
        if sum(1 for c in title if 'a' <= c.lower() <= 'z') > len(title) * 0.4: continue
        nt = re.sub(r'[^а-яa-z0-9]+', '', tl)
        if nt in seen_t: continue
        seen_t[nt] = link
        arts[link] = dict(slug=link, year=year, journal=journal, issue=label, authors=authors, title=title, own=set(byq.tokens(title)))
    df = collections.Counter(t for a in arts.values() for t in a['own']); n = len(arts) or 1
    idf = lambda t: math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
    for a in arts.values():
        a['w'] = {t: idf(t) * (byq.SW if t in byq.STRUCT else 1.0) for t in a['own']}; a['norm'] = math.sqrt(sum(x * x for x in a['w'].values())) or 1.0
    chosen = collections.OrderedDict()
    for qn in sorted(need):
        q = byn[qn]; qv = {t: idf(t) * (1.0 if t in q['head'] else 0.3) * qw[t] * (byq.SW if t in byq.STRUCT else 1.0) for t in q['terms']}
        qn_ = math.sqrt(sum(x * x for t, x in qv.items() if t in q['head'])) or 1.0; cand = []
        for link, a in arts.items():
            sh = [t for t in qv if t in a['w']]
            if not sh or (all(t in byq.STRUCT for t in sh) and len(sh) < 3): continue
            if not any(t in a['own'] and t not in byq.STRUCT for t in q['head']): continue
            sim = min(1.0, sum(qv[t] * a['w'][t] for t in sh) / (qn_ * a['norm']))
            if sim >= T: cand.append((sim + (0.03 if int(a['year']) >= 2023 else 0.0), sim, link))
        cand.sort(reverse=True)
        for _, sim, link in cand[:PER_Q]:
            c = chosen.setdefault(link, dict({k: arts[link][k] for k in ('slug', 'year', 'journal', 'issue', 'authors', 'title')}, t=[], q=[], sim=0, vak=False, ann='', how='обход журнала по выпускам'))
            if q['part'] not in c['t']: c['t'].append(q['part'])
            c['q'].append(qn); c['sim'] = max(c['sim'], round(sim, 3))
    sel = []
    for link, c in chosen.items(): c['n'] = 'j' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]; sel.append(c)
    keep = [c for c in sel if c['n'][1:] not in DROP]
    json.dump(sel, open(os.path.join(HERE, 'sel_jr.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(dict(st)); print('вопросов без раздела учебного или научного издания', len(need), '; статей с признаком дисциплины', len(arts), '; отобрано', len(sel), '; снято просмотром', len(sel) - len(keep),
          '; по годам', dict(sorted(collections.Counter(c['year'] for c in keep).items())), '; вопросов со статьёй', len({x for c in keep for x in c['q']}))
    if show:
        for c in sel: print('%s\t%s\t%s\t%s\t%s\t| %s' % (c['n'][1:], c['sim'], c['year'], ','.join(map(str, c['q'][:3])), c['title'][:115], byn[c['q'][0]]['text'][:80]))
    if "queue" not in sys.argv: return
    k = 3; b = [[] for _ in range(k)]
    for i, c in enumerate(keep): b[i % k].append(c)
    for i, x in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r75_art%d.tsv' % i), 'w', encoding='utf-8') as f:
            for c in x: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (c['slug'], c['n']))
if __name__ == '__main__': run(len(sys.argv) > 1)
