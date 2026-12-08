# -*- coding: utf-8 -*-
"""Круг 17: точечный поиск статей 2023–2026 годов по вопросам, для которых постраничный поиск не нашёл ни одной страницы (cy_q3.txt → .work/r70/cy3.tsv).
Отбор: статья ещё не в базе, в названии или аннотации есть слова запроса; окончательно — просмотром названий (оставленные номера — sel_q3_keep.txt).
Запуск: python3 sel_q3.py [show] [queue]"""
import os, re, sys, json, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, os.path.join(DL, 'books'))
import Stemmer
st = Stemmer.Stemmer('russian')
STOP = set('и в на по с о об при для от к из за как его их или а не до над под во со то же ли бы это этот эта эти'.split())
tok = lambda s: {st.stemWord(w) for w in re.findall(r'[а-яёa-z0-9]{3,}', s.lower().replace('ё', 'е')) if w not in STOP}
W = os.path.join(ROOT, '.work', 'r70')
Q = dict(l.rstrip('\n').split('\t') for l in open(os.path.join(HERE, 'cy_q3.txt'), encoding='utf-8') if l.strip())
old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
for f in ('sel_old.json', 'sel_jr.json', 'sel_core.json'):
    old |= {c['slug'] for c in json.load(open(os.path.join(HERE, f), encoding='utf-8'))}
kp = os.path.join(HERE, 'sel_q3_keep.txt'); KEEP = {l.split()[0] for l in open(kp, encoding='utf-8') if l.strip()} if os.path.exists(kp) else None
OFFT = re.compile(r'казахстан|беларус|кыргыз|узбекистан|таджикистан|азербайдж|армени|китае|китая|кнр|сша|зарубежн|ссср|советск|xix|истори', re.I)
cand = collections.OrderedDict(); c = collections.Counter()
for l in open(os.path.join(W, 'cy3.tsv'), encoding='utf-8'):
    r = l.rstrip('\n').split('\t')
    if len(r) < 7 or not r[1].isdigit(): continue
    q, year, vak, journal, authors, title, link = r[:7]; ann = r[7] if len(r) > 7 else ''
    c['строк в выдаче'] += 1
    if link in old: c['уже в базе или отбиралась'] += 1; continue
    if not authors.strip() or OFFT.search(title): c['без автора, зарубежное, история'] += 1; continue
    qt = tok(Q[q]); tt = tok(title); ta = tok(ann)
    share_t = len(qt & tt) / len(qt); share = len(qt & (tt | ta)) / len(qt)
    if share_t < 0.34 and share < 0.6: c['слов запроса мало'] += 1; continue
    n = 'q' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]
    if link in cand: cand[link]['q'].append(int(q)); continue
    cand[link] = dict(slug=link, year=year, journal=journal, issue='', authors=authors, title=title, t=[], q=[int(q)], sim=round(share, 2), vak=bool(vak), ann=ann,
                      how='точечный поиск по вопросу (круг 17)', n=n)
sel = list(cand.values()); c['кандидатов'] = len(sel)
keep = [x for x in sel if KEEP is None or x['n'][1:] in KEEP]
json.dump(keep if KEEP is not None else [], open(os.path.join(HERE, 'sel_q3.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(dict(c), '; оставлено просмотром:', len(keep) if KEEP is not None else 'ещё не просмотрено')
if 'show' in sys.argv:
    for x in sel: print('%s %s %s| %s' % (x['n'][1:], ','.join(map(str, x['q'])), x['year'][2:], x['title'][:120].lower()))
if 'queue' in sys.argv and KEEP is not None:
    k = 2; b = [[] for _ in range(k)]
    for i, x in enumerate(keep): b[i % k].append(x)
    for i, y in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r79_art%d.tsv' % i), 'w', encoding='utf-8') as f:
            for x in y: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (x['slug'], x['n']))
