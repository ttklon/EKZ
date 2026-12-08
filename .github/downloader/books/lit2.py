# -*- coding: utf-8 -*-
"""Добор учебных и научных изданий из баз других дисциплин этого хранилища (2023 года и новее).
Издание берётся, если в его оглавлении есть раздел на тему вопроса, к которому в привязке (byq.py) ещё нет ни учебного, ни научного издания.
Команды:
  cand   — кандидаты: издания папок 3 и 4 (кроме статей) других дисциплин, которых ещё нет в базе; описания — из описей тех баз;
  match  — сравнение оглавлений кандидатов с вопросами (правило то же, что в byq.py); пишет lit2_match.json;
  place  — копирование отобранных изданий в базы двух дисциплин, дополнение manifest_lit3.json и manifest_sci.json."""
import os, re, sys, json, glob, hashlib, subprocess, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, HERE)
import byq
DISC = {'g': 'Деятельность Госавтоинспекции', 's': 'Обеспечение собственной безопасности органов внутренних дел'}
OLD = {'up': 'Уголовное право', 'upp': 'Уголовно-процессуальное право', 'gpp': 'Гражданско-процессуальное право', 'tp': 'Трудовое право', 'tsp': 'Тактико-специальная подготовка',
       'lit': 'Административная деятельность полиции', '': 'Криминалистика', 'adp': 'Административная деятельность полиции'}
def year_of(v):
    m = re.search(r'20\d\d', str(v or '')); return int(m.group(0)) if m else 0
def cand():
    idx = byq.oids(); have = {d: {o for p, o in idx.items() if p.startswith(DISC[d] + '/2. Источники/')} for d in 'gs'}
    bypath = {}
    for f in sorted(glob.glob(DL + '/**/manifest*.json', recursive=True)):
        if os.path.basename(os.path.dirname(f)) == 'books': continue
        code = re.sub(r'.*manifest_?|\.json', '', f); owner = 'Криминалистика' if '/krim/' in f else OLD.get(code)
        for e in json.load(open(f, encoding='utf-8')):
            dst = e.get('dst', '')
            if not dst or not owner: continue
            if not dst.split('/')[0] in OLD.values(): dst = owner + '/2. Источники/' + dst
            bypath[dst] = e
    out = []; st = collections.Counter()
    for p, o in sorted(idx.items()):
        m = re.match(r'([^/]+)/2\. Источники/(3\. Учебная литература|4\. Научные материалы[^/]*)/(.*)$', p)
        if not m or m.group(1) in DISC.values() or not p.lower().endswith('.pdf') or 'Статьи/' in m.group(3): continue
        e = bypath.get(p)
        if not e: st['нет описания в описи базы'] += 1; continue
        y = year_of(e.get('year'))
        if y < 2023: st['издание старше 2023 года'] += 1; continue
        if o in have['g'] and o in have['s']: st['уже есть в обеих базах'] += 1; continue
        if any(x['oid'] == o for x in out): st['повтор того же файла'] += 1; continue
        out.append(dict(oid=o, src=p, cat='lit' if m.group(2).startswith('3') else 'sci', title=e.get('title', ''), kind=(e.get('kind') or '').lower(), authors=e.get('authors', ''), pub=e.get('pub', ''), year=y,
                        pages=int(e.get('pages') or 0), url=e.get('url', ''), name=os.path.basename(p), base=m.group(1), g=o in have['g'], s=o in have['s'])); st['кандидатов'] += 1
    json.dump(out, open(os.path.join(HERE, 'lit2_cand.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(dict(st)); print(collections.Counter((x['base'][:16], x['cat']) for x in out))
def match():
    C = json.load(open(os.path.join(HERE, 'lit2_cand.json'), encoding='utf-8')); res = {}
    orig = byq.sources
    for d in 'gs':
        extra = [dict(cat=c['cat'], level=1, rel=c['src'], show='КАНДИДАТ/' + c['name'], title=c['title'], extra='', ingit=True, cand=i, journal=c['cat'] == 'sci' and (c['kind'] in ('журнал', 'бюллетень') or not c['authors']))
                 for i, c in enumerate(C) if not c[d]]
        byq.sources = lambda dd, extra=extra: orig(dd) + extra
        ix = byq.build(d); byq.units(ix)
        cur = collections.defaultdict(set)
        for r in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8')): cur[r['q']].add(r['cat'])
        rows = []
        for q in ix['qs']:
            seen = set(); rank = collections.Counter()
            for fin, sim, body, ui in byq.match(ix, q):
                if fin < byq.T_LIST: break
                u = ix['U'][ui]; sr = ix['src'][u['fi']]
                if u['fi'] in seen or body < byq.T_BODY: continue
                seen.add(u['fi']); rank[sr['cat']] += 1
                if 'cand' in sr: rows.append(dict(q=q['n'], cand=sr['cand'], score=round(fin, 3), sim=round(sim, 3), body=round(body, 3), kind=u['kind'], title=u['title'], p=u.get('p'), rank=rank[sr['cat']],
                                                  nolit=not (cur[q['n']] & {'lit', 'sci'}), none=not cur[q['n']]))
        res[d] = rows
        files = collections.Counter(r['cand'] for r in rows)
        print(d, 'строк с кандидатами', len(rows), '; кандидатов с совпадениями', len(files), '; вопросов без изданий, получивших кандидата', len({r['q'] for r in rows if r['nolit']}), '; вопросов без материалов', len({r['q'] for r in rows if r['none']}))
    byq.sources = orig
    json.dump(res, open(os.path.join(HERE, 'lit2_match.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
# Отобрано после просмотра названий (номера в lit2_cand.json). Правило программы: издание трижды и более вошло в первую тройку по своему виду
# либо даёт раздел с оценкой от 0,55 для вопроса, к которому изданий не было. Сняты издания другой службы или отрасли, совпавшие с вопросами только словами.
PICK = {'g': [1, 11, 212, 339, 303, 5, 173, 204, 228, 242, 194, 309, 310, 56, 12, 25, 96, 278, 279, 291, 111, 184, 294, 98, 260, 280, 354, 356, 271],
        's': [340, 56, 42, 41, 230, 311, 249, 342, 354, 90, 279, 285, 94, 280, 357, 366, 92, 93, 103, 111, 184, 267, 277, 349, 356, 261, 278, 295, 286, 150, 290]}
FIX = {56: dict(title='Организация охраны общественного порядка и обеспечения общественной безопасности. Часть 2', kind='учебник', pub='Академия управления МВД России'),
       96: dict(title='Актуальные вопросы совершенствования деятельности патрульно-постовой службы полиции', kind='сборник научных трудов', pub='РЮИ МВД')}
MAXMB = 60          # издания крупнее не копируются: база не должна разрастаться из-за одного сборника
NOTE = 'описание взято из базы другой дисциплины; добор по оглавлению'
def place():
    import fitz
    C = json.load(open(os.path.join(HERE, 'lit2_cand.json'), encoding='utf-8')); M = json.load(open(os.path.join(HERE, 'lit2_match.json'), encoding='utf-8'))
    lp = os.path.join(HERE, 'manifest_lit3.json'); sp = os.path.join(HERE, 'manifest_sci.json'); L = json.load(open(lp, encoding='utf-8')); Sc = json.load(open(sp, encoding='utf-8'))
    st = collections.Counter(); skipped = []
    for d in 'gs':
        qs, _ = byq.questions(d); part = {q['n']: q['part'] for q in qs}
        for c in PICK[d]:
            x = dict(C[c]); x.update(FIX.get(c, {}))
            data = subprocess.run(['git', '-C', ROOT, 'cat-file', 'blob', x['oid']], capture_output=True).stdout
            if len(data) > MAXMB * 1e6: st['крупнее %d МБ (%s)' % (MAXMB, d)] += 1; skipped.append((d, x['title'], round(len(data) / 1e6))); continue
            doc = fitz.open(stream=data, filetype='pdf'); pages = doc.page_count; flat = ' '.join(doc[i].get_text() for i in range(min(8, pages))); doc.close()
            sha = hashlib.sha256(data).hexdigest(); seen = str(x['year']) in flat
            parts = sorted({part[r['q']] for r in M[d] if r['cand'] == c and r['rank'] <= 3})
            if x['cat'] == 'lit':
                m = next((m for m in L if m.get('sha') == sha or m.get('src') == x['src']), None)
                if m is None:
                    m = dict(n='e' + hashlib.md5(x['src'].encode()).hexdigest()[:6], url=x['url'], origin='база дисциплины «%s»' % x['base'], title=x['title'], kind=x['kind'], authors=x['authors'], pub=x['pub'], year=x['year'],
                             pages=pages, size=len(data), g=0, s=0, name=x['name'], how=NOTE, src=x['src'], year_seen=seen, sha=sha, add=2); L.append(m)
                if m[d]: st['уже в базе (%s)' % d] += 1; continue
                m[d] = 1; m.setdefault('addq', {})[d] = parts
                dst = os.path.join(ROOT, DISC[d], '2. Источники', '3. Учебная литература', '2. Смежные издания', m['name'])
            else:
                m = next((m for m in Sc if m.get('sha') == sha), None)
                if m is None:
                    kind = x['kind'] or 'сборник'
                    m = dict(key='x' + hashlib.md5(x['src'].encode()).hexdigest()[:6], cat='sci', authors=x['authors'], title=x['title'], kind=kind, what=(kind[:1].upper() + kind[1:] + (' ' + x['pub'] if x['pub'] else '')).strip(), pub=x['pub'], year=x['year'],
                             pages=pages, size=len(data), sha=sha, name=x['name'], g=[], s=[], url=x['url'], origin='база дисциплины «%s»' % x['base'], add=2, year_seen=seen); Sc.append(m)
                if m[d]: st['уже в базе (%s)' % d] += 1; continue
                m[d] = parts or ['*']
                dst = os.path.join(ROOT, DISC[d], '2. Источники', '4. Научные материалы (с 2023 года)', m['name'])
            if len(m['name'].encode('utf-8')) > 240: print('ДЛИННОЕ ИМЯ', m['name'])
            if os.path.exists(dst) and hashlib.sha256(open(dst, 'rb').read()).hexdigest() != sha: print('ИМЯ ЗАНЯТО ДРУГИМ ФАЙЛОМ:', dst); continue
            open(dst, 'wb').write(data); st['%s (%s)' % ('учебных' if x['cat'] == 'lit' else 'научных', d)] += 1
            if not seen: st['год издания в тексте первых страниц не найден (%s)' % d] += 1
    json.dump(L, open(lp + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=0); os.replace(lp + '.tmp', lp)
    json.dump(Sc, open(sp + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, indent=0); os.replace(sp + '.tmp', sp)
    json.dump(skipped, open(os.path.join(HERE, 'lit2_skipped.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(dict(st)); print(skipped)
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'cand': cand()
    elif cmd == 'match': match()
    elif cmd == 'place': place()
    else: print(__doc__)
