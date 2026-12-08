# -*- coding: utf-8 -*-
"""Круг 19 (правило «источники с 2020 года»): точечный поиск статей по 75 вопросам, для которых нет ни материала, ни страницы, —
новые запросы за 2020–2026 годы (cy_q5.txt → cy5.tsv) и прежние запросы кругов 17 и 18 за 2020–2021 годы (cy_q4.txt → cy4_2021.tsv, cy_q3.txt → cy3_2021.tsv).
Отбор: статья ещё не в базе и не отбиралась, в названии или аннотации есть слова запроса; окончательно — просмотром названий.
Оставленные пары «статья — вопрос» записаны в sel_q5_keep.txt (номер статьи, затем номера вопросов через запятую или «-», если статья по предмету, но не под вопрос):
статья привязывается только к тем вопросам, которым отвечает её название, а не ко всем запросам, по которым она нашлась.
Запуск: python3 sel_q5.py [show] [queue]"""
import os, re, sys, json, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, os.path.join(DL, 'books'))
import Stemmer
st = Stemmer.Stemmer('russian')
STOP = set('и в на по с о об при для от к из за как его их или а не до над под во со то же ли бы это этот эта эти'.split())
tok = lambda s: {st.stemWord(w) for w in re.findall(r'[а-яёa-z0-9]{3,}', s.lower().replace('ё', 'е')) if w not in STOP}
W = os.path.join(ROOT, '.work', 'r70')
SRC = (('cy5.tsv', 'cy_q5.txt'), ('cy4_2021.tsv', 'cy_q4.txt'), ('cy3_2021.tsv', 'cy_q3.txt'))
old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
for f in ('sel_old.json', 'sel_jr.json', 'sel_core.json', 'sel_q3.json', 'sel_j3.json', 'sel_q4.json', 'sel_c22.json', 'sel_c21.json'):
    old |= {c['slug'] for c in json.load(open(os.path.join(HERE, f), encoding='utf-8'))}
kp = os.path.join(HERE, 'sel_q5_keep.txt'); KEEP = {l.split()[0]: [int(x) for x in l.split()[1].split(',') if x.isdigit()] for l in open(kp, encoding='utf-8') if l.strip()} if os.path.exists(kp) else None
OFFT = re.compile(r'казахстан|беларус|кыргыз|узбекистан|таджикистан|азербайдж|армени|китае|китая|кнр|сша|зарубежн|ссср|советск|xix|истори', re.I)
cand = collections.OrderedDict(); c = collections.Counter()
LINES = []
for tsv, qf in SRC:
    Q = dict(l.rstrip('\n').split('\t') for l in open(os.path.join(HERE, qf), encoding='utf-8') if l.strip())
    LINES += [(l, Q) for l in open(os.path.join(W, tsv), encoding='utf-8')]
for l, Q in LINES:
    r = l.rstrip('\n').split('\t')
    if len(r) < 7 or not r[1].isdigit(): continue
    q, year, vak, journal, authors, title, link = r[:7]; ann = r[7] if len(r) > 7 else ''
    c['строк в выдаче'] += 1
    if link in old: c['уже в базе или отбиралась'] += 1; continue
    if not authors.strip() or OFFT.search(title): c['без автора, зарубежное, история'] += 1; continue
    qt = tok(Q[q]); tt = tok(title); ta = tok(ann)
    share_t = len(qt & tt) / len(qt); share = len(qt & (tt | ta)) / len(qt)
    if share_t < 0.34 and share < 0.6: c['слов запроса мало'] += 1; continue
    n = 's' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]
    if link in cand: cand[link]['q'].append(int(q)); continue
    cand[link] = dict(slug=link, year=year, journal=journal, issue='', authors=authors, title=title, t=[], q=[int(q)], sim=round(share, 2), vak=bool(vak), ann=ann,
                      how='точечный поиск по вопросу (круг 19, с 2020 года): пара «статья — вопрос» просмотрена по названию', n=n)
sel = list(cand.values()); c['кандидатов'] = len(sel)
keep = [dict(x, q=KEEP[x['n'][1:]]) for x in sel if KEEP is not None and x['n'][1:] in KEEP]
json.dump(keep if KEEP is not None else [], open(os.path.join(HERE, 'sel_q5.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(dict(c), '; оставлено просмотром:', len(keep) if KEEP is not None else 'ещё не просмотрено')
if 'show' in sys.argv:
    for x in sel: print('%s %s %s| %s' % (x['n'][1:], ','.join(map(str, x['q'])), x['year'][2:], x['title'][:120].lower()))
if 'queue' in sys.argv and KEEP is not None:
    k = 2; b = [[] for _ in range(k)]
    for i, x in enumerate(keep): b[i % k].append(x)
    for i, y in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r85_art%d.tsv' % i), 'w', encoding='utf-8') as f:
            for x in y: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (x['slug'], x['n']))
