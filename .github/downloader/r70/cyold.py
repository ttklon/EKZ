# -*- coding: utf-8 -*-
"""Поиск статей на cyberleninka.ru за заданные годы (добор декабря 2026: статьи 2018–2022 годов под вопросы без литературы).
Запуск: python3 cyold.py <список «метка<TAB>запрос»> <таблица> <год с> <год по> [предел на запрос]"""
import sys, json, re, html, time, subprocess
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
src, out, y1, y2 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
lim = int(sys.argv[5]) if len(sys.argv) > 5 else 12
strip = lambda t: ' '.join(html.unescape(re.sub(r'<[^>]+>', '', t or '')).split())
n = total = rows = 0
with open(out, 'w', encoding='utf-8') as f:
    for line in open(src, encoding='utf-8'):
        if not line.strip():
            continue
        tag, _, q = line.rstrip('\n').partition('\t')
        total += 1
        body = json.dumps({'mode': 'articles', 'q': q, 'size': 60, 'from': 0, 'year_from': y1, 'year_to': y2}, ensure_ascii=False)
        arts = None
        for attempt in range(5):   # сайт временами отвечает «error code: 520» — повтор с растущей паузой
            r = subprocess.run(['curl', '-sS', '--connect-timeout', '15', '--max-time', '60', '-A', UA, '-H', 'Content-Type: application/json',
                                '--data', body.encode('utf-8'), 'https://cyberleninka.ru/api/search'], capture_output=True)
            time.sleep(1.0)
            try:
                arts = json.loads(r.stdout.decode('utf-8', 'replace')).get('articles', [])
                break
            except Exception:
                time.sleep(20 * (attempt + 1))
        if arts is None:
            f.write('\t'.join((tag, 'ОШИБКА', '', '', '', q, '', r.stdout[:80].decode('utf-8', 'replace'))) + '\n')
            continue
        n += 1
        k = 0
        for a in arts:
            try:
                year = int(a.get('year') or 0)
            except ValueError:
                year = 0
            if not (y1 <= year <= y2):
                continue
            vak = 'ВАК' if any((c or {}).get('alias_name') == 'vak' for c in (a.get('catalogs') or [])) else ''
            f.write('\t'.join((tag, str(year), vak, strip(a.get('journal')), '; '.join(a.get('authors') or []), strip(a.get('name')),
                               a.get('link') or '', strip(a.get('annotation'))[:400])) + '\n')
            k += 1; rows += 1
            if k >= lim:
                break
        f.flush()
print('запросов выполнено: %d из %d, строк: %d' % (n, total, rows))
