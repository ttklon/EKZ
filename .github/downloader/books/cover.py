#!/usr/bin/env python3
"""Сводная обеспеченность вопросов источниками: по каждому вопросу — сколько нормативных актов, судебных актов,
учебных и научных изданий, статей и эмпирических материалов к нему привязано в файлах базы.
Ничего не подбирает заново: читает готовые привязки (нормативные акты — md-файл этапа 1, судебная практика — sp/map.tsv,
учебные и научные материалы — byq_<d>.json) и сводит их в один файл «Обеспеченность вопросов источниками.md».
Запуск: python3 cover.py"""
import collections, hashlib, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); DL = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(DL))
sys.path.insert(0, HERE)
import byq
DISC = {'g': 'Деятельность Госавтоинспекции', 's': 'Обеспечение собственной безопасности органов внутренних дел'}
TODAY = '30.11.2026'
OUT = 'Обеспеченность вопросов источниками.md'
def npa(d):
    """номер вопроса -> (актов, из них без текста)"""
    res = {}; cur = None; parts = {}
    for l in open(os.path.join(ROOT, DISC[d], '2. Источники', 'Нормативные правовые акты по вопросам.md'), encoding='utf-8'):
        m = re.match(r'## Раздел (\d+)\. (.*)', l)
        if m: parts['%02d' % int(m.group(1))] = m.group(2).strip(); cur = None; continue
        if l.startswith('## '): cur = None; continue
        m = re.match(r'\*\*(\d+)\. ', l)
        if m: cur = int(m.group(1)); res[cur] = [0, 0]; continue
        if cur and l.startswith('- ') and 'акты не нужны' not in l:
            res[cur][0] += 1
            if 'текста в базе нет' in l: res[cur][1] += 1
    return res, parts
def sp(d, qs):
    """номер вопроса -> число судебных актов"""
    bypart = collections.defaultdict(list)
    for q in qs: bypart[q['part']].append(int(q['n']))
    res = {}
    for l in open(os.path.join(DL, 'sp', 'map.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        dd, pq, codes = l.rstrip('\n').split('\t')[:3]
        if dd.lower() != d: continue
        p, k = pq.split(':'); n = bypart['%02d' % int(p)][int(k) - 1]
        res[n] = 0 if codes.strip() in ('—', '-', '') else len([c for c in codes.split(',') if c.strip()])
    return res
def cell(n): return str(n) if n else '—'
def run():
    for d in (sys.argv[1:] or 'gs'):
        qs, _ = byq.questions(d); N, parts = npa(d); S = sp(d, qs)
        M = collections.defaultdict(collections.Counter)
        for r in json.load(open(os.path.join(HERE, 'byq_%s.json' % d), encoding='utf-8')): M[r['q']][r['cat']] += 1
        rows = []
        for q in qs:
            n = int(q['n']); a, miss = N.get(n, (0, 0)); m = M[n]
            rows.append(dict(n=n, part=q['part'], text=q['text'], npa=a, miss=miss, sp=S.get(n, 0), lit=m['lit'], sci=m['sci'], art=m['art'], emp=m['emp'], old=m['old'] + m['oart'], olde=m['old']))
        for r in rows:
            r['mat'] = r['lit'] + r['sci'] + r['art'] + r['emp'] + r['old']; r['any'] = r['npa'] - r['miss'] + r['sp'] + r['mat']
        tot = len(rows)
        def cnt(f, rs=rows): return sum(1 for r in rs if f(r))
        o = ['# Обеспеченность вопросов источниками — ' + DISC[d], '',
             'Состояние на %s. Сводка по всем видам источников базы: для каждого из %d вопросов перечня показано, сколько источников каждого вида к нему привязано. '
             'Файл ничего не подбирает заново — он сводит три готовые привязки: `Нормативные правовые акты по вопросам.md`, `2. Судебная практика/Судебная практика по вопросам.md` и `Учебные и научные материалы по вопросам.md`. Сами названия источников и страницы — в этих файлах.' % (TODAY, tot), '',
             '## Как читать', '',
             '- «Акты» — число нормативных правовых актов, названных под вопросом; в скобках — у скольких из них текста в базе нет.',
             '- «Суд» — число актов Конституционного Суда и Верховного Суда РФ. Судебная практика привязывалась только к вопросам, в которых она прямо спрашивается (последний раздел перечня и отдельные вопросы других разделов); прочерк в остальных разделах не означает, что практики по теме нет.',
             '- «2020–2022» — издания, лекции и статьи 2020–2022 годов из папки «Издания 2020–2022 годов (сверить с действующими актами)»: по ним удобно учить строение темы, но нормы в них могли устареть.',
             '- «Учебн.», «Научн.», «Статьи», «Эмпир.» — число строк в привязке учебных и научных материалов: разделы учебных изданий, разделы научных изданий, статьи, статистические и аналитические материалы. Эта привязка сделана программой по заголовкам и названиям; она находит не всё, что есть в изданиях. '
             'Прочерк означает, что раздела с подходящим заголовком программа не нашла, а не что ответа в базе нет: по таким вопросам смотрите издания своего раздела в файлах `3. Учебная литература/Литература по разделам перечня.md` и `4. Научные материалы (с 2023 года)/Научные материалы по разделам перечня.md`.',
             '- Числа показывают, сколько источников привязано, а не полноту ответа: тексты источников при привязке целиком не читались.', '',
             '## Итог', '',
             '| Показатель | Вопросов | Доля |', '|---|---|---|']
        def line(name, k): o.append('| %s | %d | %s |' % (name, k, ('%.0f %%' % (100.0 * k / tot))))
        line('Всего вопросов', tot)
        line('Есть нормативный акт с текстом в базе', cnt(lambda r: r['npa'] - r['miss'] > 0))
        line('Есть судебные акты', cnt(lambda r: r['sp'] > 0))
        line('Есть раздел учебного издания', cnt(lambda r: r['lit'] > 0))
        line('Есть раздел научного издания или статья', cnt(lambda r: r['sci'] + r['art'] > 0))
        line('Есть эмпирический материал', cnt(lambda r: r['emp'] > 0))
        if cnt(lambda r: r['old'] > 0):
            line('Есть издание, лекция или статья 2020–2022 годов (сверить с действующими актами)', cnt(lambda r: r['old'] > 0))
            line('Есть учебное или научное издание, лекция (любого года) — без учёта статей', cnt(lambda r: r['lit'] + r['sci'] > 0 or r['olde'] > 0))
            line('Материал только 2020–2022 годов (новее программа не нашла)', cnt(lambda r: r['old'] > 0 and r['lit'] + r['sci'] + r['art'] + r['emp'] == 0))
        line('Есть и нормативный акт, и учебный или научный материал', cnt(lambda r: r['npa'] - r['miss'] > 0 and r['mat'] > 0))
        line('Только нормативные акты и судебная практика (учебных и научных материалов программа не нашла)', cnt(lambda r: r['mat'] == 0 and r['any'] > 0))
        line('Нет текста хотя бы одного нужного акта', cnt(lambda r: r['miss'] > 0))
        line('Не привязано ни одного источника', cnt(lambda r: r['any'] == 0))
        o += ['', '## По разделам перечня', '', '| Раздел | Вопросов | С актами | С судебными актами | С учебными изданиями | С научными изданиями и статьями | С материалами 2020–2022 годов | Без учебных и научных материалов |', '|---|---|---|---|---|---|---|---|']
        for p in sorted(parts):
            rs = [r for r in rows if r['part'] == p]
            o.append('| %d. %s | %d | %d | %d | %d | %d | %d | %d |' % (int(p), parts[p], len(rs), cnt(lambda r: r['npa'] - r['miss'] > 0, rs), cnt(lambda r: r['sp'] > 0, rs), cnt(lambda r: r['lit'] > 0, rs),
                                                                 cnt(lambda r: r['sci'] + r['art'] > 0, rs), cnt(lambda r: r['old'] > 0, rs), cnt(lambda r: r['mat'] == 0, rs)))
        none = [r for r in rows if r['any'] == 0]
        o += ['', '## Вопросы без единого привязанного источника', '']
        if none:
            o += ['Таких вопросов %d. Это вопросы, для которых нормативные акты не нужны (история службы) или текста нужного акта в базе нет, а учебных и научных материалов программа не нашла. Ответ на них ищите в учебных изданиях своего раздела.' % len(none), '']
            o += ['- %d. %s' % (r['n'], r['text']) for r in none]
        else: o.append('Таких вопросов нет.')
        o += ['', '## По вопросам', '']
        for p in sorted(parts):
            o += ['### Раздел %d. %s' % (int(p), parts[p]), '', '| № | Вопрос | Акты | Суд | Учебн. | Научн. | Статьи | Эмпир. | 2020–2022 |', '|---|---|---|---|---|---|---|---|---|']
            for r in rows:
                if r['part'] != p: continue
                t = r['text'].replace('|', '/'); t = t if len(t) <= 110 else t[:107].rsplit(' ', 1)[0] + '…'
                a = cell(r['npa']) + (' (без текста %d)' % r['miss'] if r['miss'] else '')
                o.append('| %d | %s | %s | %s | %s | %s | %s | %s | %s |' % (r['n'], t, a, cell(r['sp']), cell(r['lit']), cell(r['sci']), cell(r['art']), cell(r['emp']), cell(r['old'])))
            o.append('')
        base = os.path.join(ROOT, DISC[d], '2. Источники')
        open(os.path.join(base, OUT), 'w', encoding='utf-8').write('\n'.join(o))
        # --- блок в реестре
        k_all = cnt(lambda r: r['npa'] - r['miss'] > 0 and r['mat'] > 0); k_norm = cnt(lambda r: r['mat'] == 0 and r['any'] > 0)
        block = '\n'.join(['<!-- COV-BEGIN -->', '## Обеспеченность вопросов источниками', '',
                           'Состояние на %s. Сводка по всем видам источников — файл `%s`: по каждому вопросу показано, сколько к нему привязано нормативных актов, судебных актов, разделов учебных и научных изданий, статей и эмпирических материалов. '
                           'Из %d вопросов: нормативный акт с текстом в базе есть для %d; и акт, и учебный или научный материал — для %d; только акты и судебная практика — для %d; ни одного привязанного источника — у %d. '
                           'Привязка учебных и научных материалов сделана программой по заголовкам и находит не всё: по вопросам без такой привязки смотрите издания своего раздела в файлах «…по разделам перечня».'
                           % (TODAY, OUT, tot, cnt(lambda r: r['npa'] - r['miss'] > 0), k_all, k_norm, len(none)), '<!-- COV-END -->'])
        rp = os.path.join(base, 'Реестр источников.md'); txt = open(rp, encoding='utf-8').read()
        if '<!-- COV-BEGIN -->' in txt: txt = re.sub(r'<!-- COV-BEGIN -->.*?<!-- COV-END -->', lambda _: block, txt, flags=re.S)
        else: assert txt.count('<!-- BYQ-END -->') == 1; txt = txt.replace('<!-- BYQ-END -->', '<!-- BYQ-END -->\n\n' + block)
        open(rp, 'w', encoding='utf-8').write(txt)
        # --- контрольные суммы: только строки двух изменённых md
        cp = os.path.join(base, 'Контрольные суммы SHA-256.txt'); L = [l for l in open(cp, encoding='utf-8').read().split('\n') if l]
        L = [l for l in L if l.split('  ', 1)[1] not in (OUT, 'Реестр источников.md')]
        for f in (OUT, 'Реестр источников.md'): L.append('%s  %s' % (hashlib.sha256(open(os.path.join(base, f), 'rb').read()).hexdigest(), f))
        L.sort(key=lambda l: l.split('  ', 1)[1])
        open(cp, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
        print(d, 'вопросов', tot, '| акт с текстом', cnt(lambda r: r['npa'] - r['miss'] > 0), '| суд', cnt(lambda r: r['sp'] > 0), '| учебн', cnt(lambda r: r['lit'] > 0), '| научн+статьи', cnt(lambda r: r['sci'] + r['art'] > 0),
              '| акт+материал', k_all, '| только акты/суд', k_norm, '| нет текста акта', cnt(lambda r: r['miss'] > 0), '| ничего', len(none), [r['n'] for r in none][:40])
if __name__ == '__main__': run()
