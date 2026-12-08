# -*- coding: utf-8 -*-
"""Поиск в открытом электронном каталоге библиотеки СибЮИ МВД России (lib.sibli.ru/opac, программа Absopac) — формой «Простой поиск»:
слово в заглавии или рубрике, год издания с 2023, только записи с электронным ресурсом. Запросов немного, пауза 3 с.
Пишет таблицу «запрос, номер записи, описание» и сохраняет страницы выдачи. Запуск: python3 sibli.py <список «поле<TAB>слово»> <каталог> <таблица> [год с]"""
import sys, re, os, subprocess, html, time, urllib.parse
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
src, d, out = sys.argv[1:4]; Y0 = sys.argv[4] if len(sys.argv) > 4 else '2023'
os.makedirs(d, exist_ok=True); jar = os.path.join(d, 'cookies.txt')
B = 'http://lib.sibli.ru/opac/index.php?url='
def curl(url, data=None):
    cmd = ['curl', '-sS', '-L', '--compressed', '--connect-timeout', '20', '--max-time', '90', '-A', UA, '-H', 'Accept-Language: ru-RU,ru;q=0.9', '-b', jar, '-c', jar, '-e', B + '/search_forms']
    if data is not None: cmd += ['--data', data]
    r = subprocess.run(cmd + [url], capture_output=True); time.sleep(3.0)
    return r.stdout.decode('utf-8', 'replace')
strip = lambda t: ' '.join(html.unescape(re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>', ' ', t, flags=re.S)).split())
curl(B + '/search_forms')
seen = set()
with open(out, 'w', encoding='utf-8') as f:
    for n, l in enumerate(open(src, encoding='utf-8')):
        if not l.strip(): continue
        field, word = l.rstrip('\n').split('\t')[:2]
        body = [('_method', 'POST'), ('data[1][field]', field), ('data[1][value]', word)]
        for i in range(2, 7): body += [('data[%d][oper]' % i, 'AND'), ('data[%d][field]' % i, '200_A'), ('data[%d][value]' % i, '')]
        body += [('data[between][210_D][start]', Y0), ('data[between][210_D][end]', '2026'), ('data[exist][856_U]', '1'), ('data[Notice][Categ][all]', '1')]
        page = curl(B + '/search_forms/simpleSearch', urllib.parse.urlencode(body)); k = 1; total = 0
        while page and k <= 15:
            open(os.path.join(d, 's%02d_%d.html' % (n, k)), 'w', encoding='utf-8').write(page[:400000])
            ids = []
            for m in re.finditer(r'IdNotice:(\d+)', page):
                if m.group(1) not in ids: ids.append(m.group(1))
            for i in ids:
                j = page.find('IdNotice:' + i); desc = strip(page[max(0, j - 200):j + 1500])[:500]
                f.write('\t'.join((field + ' ' + word, i, 'повтор' if i in seen else '', desc)) + '\n'); seen.add(i); total += 1
            f.flush()
            nx = re.search(r'href="([^"]*page:%d[^"]*)"' % (k + 1), page)
            if not nx or not ids: break
            u = html.unescape(nx.group(1)); page = curl(u if u.startswith('http') else 'http://lib.sibli.ru' + u); k += 1
        f.write('\t'.join((field + ' ' + word, 'ИТОГО', str(total), 'страниц: %d; длина первой: %d; %s' % (k, len(page or ''), strip(page or '')[:200]))) + '\n'); f.flush()
