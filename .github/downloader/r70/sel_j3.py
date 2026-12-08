# -*- coding: utf-8 -*-
"""Круг 17: третий обход журналов по выпускам (ещё 55 журналов, .work/r70/journals3_*.tsv), статьи 2023 года и новее.
Берутся статьи, в названии которых назван предмет дисциплины (как в sel_core.py) либо тема вопросов, для которых в базе не нашлось
ни одной страницы: производство по делам об административных правонарушениях, меры обеспечения, личная безопасность и общение
сотрудников, применение силы и оружия. Окончательно — просмотром названий: снятые номера в sel_j3_drop.txt.
Запуск: python3 sel_j3.py [show] [queue]"""
import os, re, sys, json, hashlib, collections, glob
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(DL, 'books'))
import sci
from sel_core import CORE, OFF
W = os.path.join(ROOT, '.work', 'r70'); YEAR = 2023
TOPIC = re.compile(r'дел\w* об административн\w+ правонарушени|протокол\w* об административн|административн\w+ расследовани|мер\w* обеспечения производства|административн\w+ задержани|доставлени\w+ (как|граждан|лиц)|'
                   r'личн\w+ безопасност\w+ сотрудник|(физическ\w+ сил\w+|специальн\w+ средств\w*|огнестрельн\w+ оружи\w+).{0,40}(сотрудник|полиц)|(сотрудник|полиц).{0,60}(физическ\w+ сил|специальн\w+ средств|огнестрельн\w+ оружи)|'
                   r'малозначительност|давност\w+ привлечения к административн|обжаловани\w+ постановлени\w+ по дел|неповиновени\w+ законн|статьи 19\.3|ст\. 19\.3|назначени\w+ административн\w+ наказани|'
                   r'административн\w+ (штраф|арест)\w*|лишени\w+ специального права|конфискаци\w+ (транспортн|орудия)|контрол\w+ \(надзор\w*\).{0,60}(полиц|мвд|внутренних дел)|профилактическ\w+ визит|'
                   r'(общени\w+|конфликт\w*|провокац\w+).{0,50}(сотрудник\w+ полиц|полицейск|сотрудник\w+ органов внутренних дел)|автомобильн\w+ дорог\w*.{0,60}(безопасн|содержани|надзор|ответственн)|'
                   r'перевозк\w+ (детей|опасных грузов|пассажиров).{0,60}(безопасн|ответственн|контрол|надзор)|угон|неправомерн\w+ завладени\w+|розыск\w* (транспортн|автомототранспорт)|ст\. 264|статьи 264|статье 264|ст\. 12\.|статьи 12\.|статье 12\.', re.I)
OFF3 = re.compile(r'арбитражн|налогов|таможен|антимонопольн|миграц|несовершеннолетн|экологич|земельн|лесн|пожарн|банкротств|валютн|бюджетн|алкогольн\w+ продукц|наркотик|избирательн|трудов\w+ законодательств|труда|потребител', re.I)
dp = os.path.join(HERE, 'sel_j3_drop.txt'); DROP = {l.split()[0] for l in open(dp, encoding='utf-8') if l.strip()} if os.path.exists(dp) else set()
def run():
    rows = []
    for fn in sorted(glob.glob(os.path.join(W, 'journals3_*.tsv'))):
        rows += [l.rstrip('\n').split('\t') for l in open(fn, encoding='utf-8') if l.startswith('СТАТЬЯ')]
    old = {m['url'].replace('https://cyberleninka.ru', '') for m in json.load(open(os.path.join(DL, 'books', 'manifest_sci.json'), encoding='utf-8')) if m.get('url')}
    old |= {c['slug'] for f in ('sel_old.json', 'sel_jr.json', 'sel_core.json', 'sel_q3.json') for c in json.load(open(os.path.join(HERE, f), encoding='utf-8'))}
    st = collections.Counter(); sel = []; seen = set()
    for r in rows:
        if len(r) < 7 or not r[2].isdigit(): continue
        _, journal, year, label, authors, link, title = r[:7]
        if int(year) < YEAR: continue
        st['статей 2023 года и новее'] += 1
        tl = title.lower().replace('ё', 'е')
        core = bool(CORE.search(tl)); top = bool(TOPIC.search(tl))
        if not link or not authors.strip() or not (core or top): continue
        st['предмет или тема названы в названии'] += 1
        if link in old: st['уже в базе или отбиралась'] += 1; continue
        if OFF.search(tl) or sci.BAD.search(title) or re.search(sci.NEG['g'], tl) or (not core and OFF3.search(tl)): st['другой транспорт, техника, история, зарубежное, иная отрасль'] += 1; continue
        if sum(1 for c in title if 'a' <= c.lower() <= 'z') > len(title) * 0.4: continue
        nt = re.sub(r'[^а-яa-z0-9]+', '', tl)
        if nt in seen: continue
        seen.add(nt)
        sel.append(dict(slug=link, year=year, journal=journal, issue=label, authors=authors, title=title, t=[], q=[], sim=0, vak=False, ann='',
                        how='третий обход журналов по выпускам (круг 17): ' + ('предмет дисциплины в названии' if core else 'тема вопросов без материала в названии'),
                        n='j' + hashlib.sha1(link.encode('utf-8')).hexdigest()[:6], core=core))
    keep = [c for c in sel if c['n'][1:] not in DROP]
    json.dump(keep, open(os.path.join(HERE, 'sel_j3.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(dict(st)); print('отобрано', len(sel), '; снято просмотром', len(sel) - len(keep), '; по годам', dict(sorted(collections.Counter(c['year'] for c in keep).items())))
    if 'show' in sys.argv:
        for c in keep: print('%s %s %s %s' % (c['n'][1:], c['year'][2:], 'П' if c['core'] else 'т', c['title'][:118].lower()))
    if 'queue' not in sys.argv: return
    k = 3; b = [[] for _ in range(k)]
    for i, c in enumerate(keep): b[i % k].append(c)
    for i, x in enumerate(b, 1):
        with open(os.path.join(DL, 'shards', 'r80_art%d.tsv' % i), 'w', encoding='utf-8') as f:
            for c in x: f.write('get\thttps://cyberleninka.ru%s/pdf\t.work/r70/art/%s.pdf\n' % (c['slug'], c['n']))
if __name__ == '__main__': run()
