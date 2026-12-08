# -*- coding: utf-8 -*-
"""Круг 19 (правило «источники с 2020 года»): то же, что sel_core.py, но для статей 2020–2022 годов из третьего обхода журналов (55 журналов; в круге 17 он шёл только с 2023 года, теперь повторён с 2020 года — journals3b_*.tsv).
Сравнение названия с вопросом (sel_jr2.py) дало мало и неточно, поэтому здесь берутся статьи, в названии которых прямо назван
предмет дисциплины: Госавтоинспекция, дорожное движение, ДТП, опьянение водителя, средства индивидуальной мобильности и т. п.
К вопросам статьи привязывает общая программа books/byq.py по тексту. Снятое просмотром названий — sel_j3b_drop.txt.
Запуск: python3 sel_j3b.py [show] [queue] — пишет sel_j3b.json; с «queue» — задания shards/r85_j3b_*.tsv"""
import os, re, sys, json, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, os.path.join(DL, 'books'))
import sci
W = os.path.join(ROOT, '.work', 'r70'); YEAR = 2023
CORE = re.compile(r'гибдд|госавтоинспекц|\bгаи\b|\bдпс\b|дорожно-патрульн|дорожн\w+ движени|дорожно-транспортн|\bдтп\b|правил\w* дорожного|\bпдд\b|состояни\w+ опьянения|освидетельствован|индивидуальной мобильности|электросамокат|'
                  r'водительск|права управления|право управления|транспортн\w+ средств\w*.{0,40}(административ|задержан|регистрац|осмотр|досмотр)|(административ|задержан|регистрац|досмотр).{0,60}транспортн\w+ средств|'
                  r'фото-? ?и ?видеофиксац|автоматическ\w+ (режим|фиксац)|техническ\w+ осмотр|беспилотн\w+ (автомоб|транспорт)|высокоавтоматизированн|дорожн\w+ надзор|аварийност|\bводител', re.I)
OFF = re.compile(r'железнодорож|воздушн|морск|водного|судоход|авиац|трубопровод|метрополитен|страхов|\bосаго\b|перевозчик|логистик|бульдозер|асфальт|тягов|двигател|шин\b|подвеск|трансмисс|топлив|нейросет|алгоритм|моделирован|'
                 r'зарубежн|в китае|в сша|казахстан|беларус|кыргыз|узбекистан|xix|хiх|\bссср\b|советск|дореволюц|истори', re.I)
dp = os.path.join(HERE, 'sel_j3b_drop.txt'); DROP = {l.split()[0] for l in open(dp, encoding='utf-8') if l.strip()} if os.path.exists(dp) else set()
def run():
    rows = []
    for fn in ['journals3b_%d.tsv' % i for i in range(1, 7)]:
        rows += [l.rstrip('\n').split('\t') for l in open(os.path.join(W, fn), encoding='utf-8') if l.startswith('СТАТЬЯ')]
    old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
    old |= {c['slug'] for f in ('sel_old.json', 'sel_jr.json', 'sel_core.json', 'sel_q3.json', 'sel_j3.json', 'sel_q4.json', 'sel_c22.json', 'sel_c21.json', 'sel_q5.json') if os.path.exists(os.path.join(HERE, f)) for c in json.load(open(os.path.join(HERE, f), encoding='utf-8'))}
    st = collections.Counter(); sel = []; seen = set()
    for r in rows:
        if len(r) < 7 or not r[2].isdigit(): continue
        _, journal, year, label, authors, link, title = r[:7]
        if int(year) < 2020: continue
        st['статей в выпусках с 2020 года'] += 1
        if int(year) not in (2020, 2021, 2022): continue
        st['из них 2020–2022 годов'] += 1
        tl = title.lower().replace('ё', 'е')
        if not link or not authors.strip() or not CORE.search(tl): continue
        st['предмет дисциплины назван в названии'] += 1
        if link in old: st['уже в базе или отбиралась'] += 1; continue
        if OFF.search(tl) or sci.BAD.search(title) or re.search(sci.NEG['g'], tl): st['другой транспорт, техника, история, зарубежное'] += 1; continue
        if sum(1 for c in title if 'a' <= c.lower() <= 'z') > len(title) * 0.4: continue
        nt = re.sub(r'[^а-яa-z0-9]+', '', tl)
        if nt in seen: continue
        seen.add(nt)
        sel.append(dict(slug=link, year=year, journal=journal, issue=label, authors=authors, title=title, t=[], q=[], sim=0, vak=False, ann='', how='обход журналов по выпускам, статьи 2020–2022 годов из третьего обхода (круг 19): предмет дисциплины в названии',
                        n='e' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6]))
    keep = [c for c in sel if c['n'][1:] not in DROP]
    json.dump(keep, open(os.path.join(HERE, 'sel_j3b.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(dict(st)); print('отобрано', len(sel), '; снято просмотром', len(sel) - len(keep), '; по годам', dict(sorted(collections.Counter(c['year'] for c in keep).items())))
    if 'show' in sys.argv:
        for c in keep: print('%s %s %s' % (c['n'][1:], c['year'][2:], c['title'][:105].lower()))
    if 'queue' not in sys.argv: return
    k = 4; b = [[] for _ in range(k)]
    for i, c in enumerate(keep): b[i % k].append(c)
    for i, x in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r85_j3b_%d.tsv' % i), 'w', encoding='utf-8') as f:
            for c in x: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (c['slug'], c['n']))
if __name__ == '__main__': run()
