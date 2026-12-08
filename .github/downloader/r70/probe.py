# -*- coding: utf-8 -*-
"""Проба адресов: скачивает каждую страницу из списка «метка<TAB>адрес» в каталог и пишет таблицу «метка, код, тип, размер, заголовок».
Запуск: python3 probe.py <список> <каталог> <таблица>"""
import sys, re, os, subprocess, html, time
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
src, d, out = sys.argv[1:4]
os.makedirs(d, exist_ok=True)
with open(out, 'w', encoding='utf-8') as f:
    for l in open(src, encoding='utf-8'):
        if not l.strip() or l.startswith('#'):
            continue
        tag, url = l.rstrip('\n').split('\t')[:2]
        p = os.path.join(d, tag)
        r = subprocess.run(['curl', '-sS', '-L', '-g', '--compressed', '--connect-timeout', '20', '--max-time', '90', '-A', UA, '-H', 'Accept-Language: ru-RU,ru;q=0.9',
                            '-o', p, '-w', '%{http_code}\t%{content_type}\t%{size_download}\t%{url_effective}', url], capture_output=True)
        meta = r.stdout.decode('utf-8', 'replace') or ('ошибка\t' + r.stderr.decode('utf-8', 'replace')[:150])
        title = ''
        if os.path.exists(p):
            b = open(p, 'rb').read(400000)
            if b[:4] != b'%PDF':
                t = b.decode('utf-8', 'replace')
                if t.count('\ufffd') > 50:
                    t = b.decode('cp1251', 'replace')
                    open(p, 'w', encoding='utf-8').write(open(p, 'rb').read().decode('cp1251', 'replace'))
                m = re.search(r'<title[^>]*>(.*?)</title>', t, re.S | re.I)
                title = ' '.join(html.unescape(m.group(1)).split())[:150] if m else ''
        f.write('\t'.join((tag, meta, title)) + '\n'); f.flush()
        time.sleep(1.0)
