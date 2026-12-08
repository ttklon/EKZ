# -*- coding: utf-8 -*-
"""Обход профильных журналов на cyberleninka.ru по выпускам (не поиском по словам): все статьи выпусков с заданного года (список статей выпуска — /api/issue/<номер>/articles).
Адрес журнала берётся со страницы известной статьи этого журнала. Запуск: python3 jr.py <таблица> <каталог для образцов страниц>"""
import sys, re, html, time, subprocess, os
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
out, dbg = sys.argv[1], sys.argv[2]
Y0 = int(sys.argv[3]) if len(sys.argv) > 3 else 2023
os.makedirs(dbg, exist_ok=True)
SEED = [l.rstrip('\n').split('\t') for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), sys.argv[4] if len(sys.argv) > 4 else 'jr_seed.tsv'), encoding='utf-8') if l.strip()]
strip = lambda t: ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t or '')).split())
def get(u):
    r = subprocess.run(['curl', '-sS', '-L', '--compressed', '--connect-timeout', '15', '--max-time', '60', '-A', UA, '-H', 'Accept-Language: ru-RU,ru;q=0.9', u], capture_output=True)
    time.sleep(1.2)
    return r.stdout.decode('utf-8', 'replace')
seen_j = set(); rows = 0
with open(out, 'w', encoding='utf-8') as f:
    for name, art in SEED:
        slug = art
        if art.startswith('/article/') or art.startswith('http'):
            p = get(art if art.startswith('http') else 'https://cyberleninka.ru' + art)
            m = re.search(r'href="/journal/n/([^"?#]+)', p)
            if not m:
                f.write('\t'.join(('ЖУРНАЛ НЕ НАЙДЕН', name, art, strip(p)[:200])) + '\n'); continue
            slug = m.group(1)
        if slug in seen_j:
            continue
        seen_j.add(slug)
        jp = get('https://cyberleninka.ru/journal/n/' + slug)
        open(os.path.join(dbg, slug[:60] + '.journal.html'), 'w', encoding='utf-8').write(jp[:300000])
        import json
        issues = []; years = {}
        mj = re.search(r'issues:\s*(\[.*?\])', jp, re.S)
        try:
            its = json.loads(mj.group(1)) if mj else []
        except ValueError:      # в названии выпуска встретилась «]» — разбор по отдельным записям
            its = [dict(id=int(i), name=n, year=y) for i, n, y in re.findall(r'\{"id":(\d+),"name":"((?:[^"\\]|\\.)*)","year":"?(\d{4})', jp)]
        for it in its:
            href = '/journal/n/%s?i=%s' % (slug, it.get('id'))
            issues.append((href, str(it.get('name') or '')))
            years[href] = str(it.get('year') or '')
        f.write('\t'.join(('ЖУРНАЛ', name, slug, 'выпусков: %d' % len(issues))) + '\n')
        done = set(); first = True
        for href, label in issues:
            if href in done:
                continue
            done.add(href)
            y = years.get(href, '')
            if y and int(y) < Y0:
                continue
            raw = get('https://cyberleninka.ru/api/issue/%s/articles' % href.rsplit('=', 1)[1])
            if first:
                open(os.path.join(dbg, slug[:60] + '.issue.json'), 'w', encoding='utf-8').write(raw[:300000]); first = False
            try:
                arts = json.loads(raw)
            except Exception:
                f.write('\t'.join(('ОШИБКА ВЫПУСКА', name, y, label, raw[:120].replace('\n', ' '))) + '\n'); continue
            for a in arts:
                f.write('\t'.join(('СТАТЬЯ', name, str(a.get('year') or y), label, '; '.join(a.get('authors') or []), a.get('link') or '', strip(a.get('name'))[:400], strip(a.get('annotation'))[:400])) + '\n'); rows += 1
            f.flush()
print('журналов: %d, статей: %d' % (len(seen_j), rows))
