#!/usr/bin/env python3
"""Чистка ответов 1–121 по пилоту, проверка источников репозитория и запись Markdown."""
from pathlib import Path
import re,json,sys,statistics
ROOT=Path(__file__).resolve().parents[2]
ANS=ROOT/'answers'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from repository_sources_121 import extract_sources

STOP=set('и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам ведь там потом себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы нее сейчас были куда зачем всех них никогда можно при наконец два об другой хоть после над больше тот через эти нас про всего них какая много разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда конечно всю между'.split())
DROP_HEAD=re.compile(r'^(?:типичные\s+ошибки(?:\s+при\s+ответе)?|вопросы\s+для\s+самопроверки(?:\s+.*)?)$',re.I)
EXAMPLE_HEAD=re.compile(r'^(?:примеры(?:\s+для\s+ответа)?|практические\s+примеры|пример)$',re.I)

# Утверждения, для которых точного акта нет в репозитории, удаляются, а не
# снабжаются внешней ссылкой. Формулировки ниже заменяются на проверяемые.
REPAIRS={
13:[
 ('Перечень менялся вместе с компетенцией полиции: пункты 8, 9 и 10 ч. 1 ст. 2 утратили силу (федеральные законы от 03.07.2016 № 227-ФЗ и от 05.12.2017 № 391-ФЗ). Поэтому называть их на экзамене как действующие направления — ошибка.\n\n',''),
 ('### Изменение перечня и участие в международной деятельности','### Участие в международной деятельности'),
],
34:[
 (' Федеральный закон от 08.03.2026 № 52-ФЗ добавил направляемых для участия в боевых действиях, контртеррористических и иных операциях военнослужащих по контракту и мобилизованных, лиц, проходящих службу в войсках национальной гвардии, сотрудников органов внутренних дел, гражданских служащих и работников Вооружённых Сил и войск национальной гвардии (кроме включённых в ведомственные перечни исключений), а также граждан, пребывающих в добровольческих формированиях (п. 6–10 ч. 1 ст. 7).',''),
],
63:[
 (re.compile(r'С 2026 года ч\. 1 ст\. 29\.9 называет ещё три вида постановлений.*?(?=Постановление о прекращении выносится в случае)',re.S),''),
 ('; с 2026 года — также о возвращении дела о ст. 12.24, если приложенное к нему второе дело ведётся в отношении другого лица или по другому факту (п. 4)',''),
],
64:[
 ('особые случаи, не связанные с деятельностью полиции: назначение наказания на месте за завышение регулируемых цен в Донецкой и Луганской Народных Республиках, Запорожской и Херсонской областях (ч. 1.2, применяется до 31.12.2026), правонарушения, зафиксированные информационной системой мониторинга (ч. 3.1, введена Федеральным законом от 02.05.2026 № 120-ФЗ), и проверка автоматизированной информационной системой налоговых органов (ч. 4).\n\nДля полиции значимы первые два.','особые случаи, не связанные с деятельностью полиции: назначение наказания на месте за завышение регулируемых цен в Донецкой и Луганской Народных Республиках, Запорожской и Херсонской областях (ч. 1.2, применяется до 31.12.2026), а также проверка автоматизированной информационной системой налоговых органов (ч. 4).\n\nДля полиции основное значение имеет общий порядок назначения наказания на месте.'),
],
65:[
 (re.compile(r'Куда: в кассационные суды общей юрисдикции, в Верховный Суд Российской Федерации \(ч\. 1 ст\. 30\.13\)\. Исключение введено Федеральным законом от 09\.04\.2026 № 80-ФЗ:.*?\n',re.S),'Куда: в кассационные суды общей юрисдикции, в Верховный Суд Российской Федерации (ч. 1 ст. 30.13).\n'),
],
69:[
 (re.compile(r' С 2025 года из этого правила есть изъятие \(ч\. 3 ст\. 2\.5, Федеральный закон от 31\.07\.2025 № 301-ФЗ\):.*?(?=\n\nКак это работает\.)',re.S),''),
],
81:[
 ('- Основной акт об организации работы дежурных частей — приказ МВД России от 12.04.2013 № 200дсп «О мерах по совершенствованию деятельности дежурных частей территориальных органов МВД России». Он имеет пометку «для служебного пользования», поэтому его текст в открытом доступе отсутствует. Задачи и функции ниже изложены по открытым актам и учебной литературе.','- Ведомственные правила организации работы дежурных частей, имеющие ограниченное распространение, не используются как проверяемый источник. Задачи и функции ниже изложены по открытым актам и учебной литературе.'),
],
97:[
 ('- Приказ МВД России от 07.03.2006 № 140дсп — наставление о служебной деятельности ИВС, подразделений охраны и конвоирования; имеет пометку «для служебного пользования», не опубликован.','- Закрытые ведомственные акты о служебной деятельности ИВС, подразделений охраны и конвоирования не используются как проверяемый источник; ниже применяются открытые акты и учебная литература.'),
],
99:[
 ('Оба определения учебные. Подробные правила содержатся в Наставлении по служебной деятельности изоляторов временного содержания, подразделений охраны и конвоирования, утв. приказом МВД России от 07.03.2006 № 140дсп. Этот акт имеет пометку «для служебного пользования» и не опубликован; на него ссылаются открытые приказы МВД России. Поэтому виды конвоя и способы конвоирования излагаются по учебной литературе, без номеров пунктов.','Оба определения учебные. Подробные ведомственные правила о служебной деятельности изоляторов временного содержания, подразделений охраны и конвоирования имеют ограниченное распространение, поэтому виды конвоя и способы конвоирования излагаются по учебной литературе без ссылок на закрытые пункты.'),
],
113:[
 ('- КВВТ; для морского транспорта — Кодекс торгового мореплавания Российской Федерации от 30.04.1999 № 81-ФЗ.','- Кодекс внутреннего водного транспорта Российской Федерации (далее — КВВТ).'),
],
}

HEADING_RENAMES={
    'Исходные положения: о какой сфере управления идёт речь':'Сфера управления и назначение полиции',
    'Пример: одна ситуация — разные виды деятельности':'Соотношение видов деятельности на практической ситуации',
    'Пример: одна ситуация — несколько форм и методов':'Сочетание форм и методов в практической ситуации',
    'Пример: система актов при охране порядка на массовом мероприятии':'Система актов при охране порядка на массовом мероприятии',
    'Пример: последовательность мер':'Последовательность мер на практической ситуации',
    'Пример разграничения':'Разграничение мер на практической ситуации',
    'Соотношение на практических примерах':'Соотношение прав в практических ситуациях',
    'Как оценивается правомерность: вопросы для самопроверки':'Критерии оценки правомерности',
    'Как запомнить: группы оснований':'Группы оснований применения специальных средств',
    'Алгоритм действий (краткая памятка)':'Алгоритм действий сотрудника',
    'Порядок действий сотрудника (памятка)':'Порядок действий при административном расследовании',
    'Типичные проявления (по учебной литературе и практике комиссий)':'Проявления нарушения обязанностей',
    'Типичные ошибки при ответе и на практике':'Особенности квалификации и предотвращение ошибок',
    'Условия успешного взаимодействия и типичные недостатки':'Условия успешного взаимодействия и недостатки в его организации',
}

SYNONYMS=[
    (re.compile(r'\b(?:мать|матери|матерью|отца|отец|родителей|родители|родителям|семья|семьи|семейный)\b',re.I),'родитель'),
    (re.compile(r'\b(?:продавец|продавца|продавцу|взрослых|взрослые|взрослый|совершеннолетних)\b',re.I),'взрослый'),
    (re.compile(r'\b(?:школа|школе|школы|школу|образовательной|образовательная)\b',re.I),'школа'),
    (re.compile(r'\b(?:доставляет|доставляют|доставление|доставления|доставлен)\b',re.I),'доставление'),
    (re.compile(r'\b(?:задерживают|задерживается|задержание|задержания)\b',re.I),'задержание'),
    (re.compile(r'\b(?:учёт|учет|учёта|учета|учёте|учете)\b',re.I),'учет'),
]
def words(text):
    low=text.lower().replace('ё','е')
    for pattern,replacement in SYNONYMS:
        low=pattern.sub(' '+replacement+' ',low)
    result=set()
    for w in re.findall(r'[а-яёa-z0-9-]{4,}',low):
        if w in STOP: continue
        # Небольшое отсечение окончаний связывает «доставляет/доставление»,
        # «родителей/родители» и подобные формы без внешней морфологии.
        result.add(w[:6] if len(w)>8 else w)
    return result

def split_sections(body):
    lines=body.splitlines(); preamble=[]; sections=[]; cur=None
    for line in lines:
        m=re.match(r'^###\s+(.+?)\s*$',line)
        if m:
            if cur: sections.append(cur)
            cur={'heading':m.group(1).strip(),'lines':[]}
        elif cur is None: preamble.append(line)
        else: cur['lines'].append(line)
    if cur: sections.append(cur)
    return preamble,sections

def strip_heading_number(h): return re.sub(r'^\d+[.)]\s*','',h).strip()

def clean_lines(lines):
    return [line for line in lines if not line.startswith('Главное для запоминания.')]

def chunks_from_example(lines):
    raw='\n'.join(lines).strip()
    if not raw: return []
    label=re.compile(r'Пример\s*\d+\s*(?:\([^)]*\))?\.\s*',re.I)
    has_labels=bool(label.search(raw))
    result=[]
    if has_labels:
        marked=label.sub('\n\n',raw)
        for block in re.split(r'\n\s*\n',marked):
            block=block.strip()
            if not block: continue
            if re.search(r'^-\s+',block,re.M):
                # Один размеченный пример может содержать перечисление.
                result.append(re.sub(r'[ \t]+',' ',block).strip())
            else:
                result.append(re.sub(r'\s+',' ',block).strip())
    elif re.match(r'^Пример\.\s*',raw,re.I):
        result.append(re.sub(r'\s+',' ',re.sub(r'^Пример\.\s*','',raw,flags=re.I)).strip())
    else:
        bullet=re.search(r'(?m)^-\s+',raw)
        intro=raw[:bullet.start()].strip() if bullet else ''
        if bullet and intro:
            # Вводная часть и пункты — этапы одной ситуации, их нельзя разносить.
            result.append(re.sub(r'[ \t]+',' ',raw).strip())
        elif bullet:
            for part in re.split(r'(?m)^-\s+',raw):
                part=re.sub(r'\s+',' ',part).strip()
                if part: result.append(part)
        else:
            paragraphs=[re.sub(r'\s+',' ',p.strip()) for p in re.split(r'\n\s*\n',raw) if p.strip()]
            labelled=[p for p in paragraphs if re.match(r'^[^.!?\n]{2,55}\.\s+\S',p)]
            if len(paragraphs)>1 and len(labelled)>=max(2,len(paragraphs)-1):
                result.extend(paragraphs)
            elif paragraphs:
                result.append('\n\n'.join(paragraphs))
    cleaned=[]
    for chunk in result:
        chunk=chunk.strip()
        chunk=re.sub(r'^[-–—]\s*','',chunk)
        if len(re.sub(r'\s+','',chunk))>=30: cleaned.append(chunk)
    return cleaned

ROUTES=[
    (re.compile(r'КВВТ|КТМ|ВК\s*РФ|устав\w*\s+(?:автомобильн|железнодорожн)|кодекс\w*\s+(?:торгов|внутренн|воздушн)',re.I),(r'транспорт',r'норматив',r'вид')),
    (re.compile(r'регистрац|уч[её]т|регистрационн|постановк',re.I),(r'регистрац',r'уч[её]т',r'постановк')),
    (re.compile(r'почтов|отправлен|корреспонденц|посыл|тамож|перевоз|багаж|вещ\w*\s+двойн',re.I),(r'почтов',r'тамож',r'специальн',r'досмотр')),
    (re.compile(r'личн\w*\s+досмотр|досмотр\w*\s+вещ|личн\w*\s+вещ|личн\w+\s+осмотр',re.I),(r'досмотр',r'осмотр',r'личн',r'вещ')),
    (re.compile(r'понят[а-яё]*',re.I),(r'личн',r'досмотр')),
    (re.compile(r'образец|образц|изъят|веществен',re.I),(r'образец',r'изъят',r'веществ')),
    (re.compile(r'протокол',re.I),(r'процессуальн',r'оформлен',r'протокол')),
    (re.compile(r'48\s*час|срок\w*\s+задержан|исчисл|вытрезвлен',re.I),(r'срок',r'исчисл',r'задержан',r'порядок')),
    (re.compile(r'санитар|охран\w*\s+здоров|медиц|вентиляц|освещен|кормлен|помещен',re.I),(r'санитарн',r'охран',r'здоров',r'помещен')),
    (re.compile(r'дисциплинар|подчиненн|ответственност|начальник|обжалова',re.I),(r'контрол',r'обжалован',r'ответственност',r'условия')),
    (re.compile(r'железнодорож|водн|морск|внутренн|воздушн|авиац|воздух|судн',re.I),(r'транспорт',r'кодекс',r'специальн')),
]
def route_section(chunk,sections):
    for pattern,targets in ROUTES:
        if not pattern.search(chunk): continue
        for i,sec in enumerate(sections):
            h=sec['heading'].lower().replace('ё','е')
            if any(re.search(target,h,re.I) for target in targets): return i
    return None

def distribute(chunks,sections):
    if not sections: return
    profiles=[words(s['heading']+'\n'+'\n'.join(s['lines'])) for s in sections]
    df={}
    for profile in profiles:
        for word in profile: df[word]=df.get(word,0)+1
    import math
    idf={word:math.log((len(sections)+1)/(count+0.5))+1 for word,count in df.items()}
    for chunk in chunks:
        cw=words(chunk); best=0; best_score=0
        routed=route_section(chunk,sections)
        if routed is not None:
            best=routed; best_score=1
        for i,profile in enumerate(profiles):
            if routed is not None: break
            if not profile or not cw: continue
            hw=words(sections[i]['heading'])
            score=sum(idf.get(w,1) for w in cw&profile)+7.0*sum(idf.get(w,1) for w in cw&hw)
            if score>best_score: best=i; best_score=score
        target=sections[best]['lines']
        while target and not target[-1].strip(): target.pop()
        if target: target.append('')
        target.extend([chunk,''])
        profiles[best]=words(sections[best]['heading']+'\n'+'\n'.join(target))
        for word in profiles[best]:
            if word not in df: df[word]=0

def clean(text):
    title=text.splitlines()[0]
    body=text.split('\n',1)[1]
    body=re.split(r'\n##\s+Источники\s*\n',body,maxsplit=1,flags=re.I)[0]
    pre,sections=split_sections(body); pre=clean_lines(pre)
    pre=[line for line in pre if not line.startswith('Сокращения в ответе:')]
    heading_map={}
    for sec in sections:
        m=re.match(r'^(\d+)[.)]\s*(.+)$',sec['heading'])
        if m: heading_map[m.group(1)]=strip_heading_number(sec['heading'])
    new_sections=[]; examples=[]
    for sec in sections:
        h=strip_heading_number(sec['heading']); lines=clean_lines(sec['lines'])
        if DROP_HEAD.match(h): continue
        if EXAMPLE_HEAD.match(h): examples.extend(chunks_from_example(lines)); continue
        h=HEADING_RENAMES.get(h,h)
        if h.lower()=='правовая основа': h='Нормативное регулирование'
        while lines and not lines[0].strip(): lines.pop(0)
        while lines and not lines[-1].strip(): lines.pop()
        if lines: new_sections.append({'heading':h,'lines':lines})
    distribute(examples,new_sections)
    out=list(pre)
    if out and out[-1].strip(): out.append('')
    for sec in new_sections:
        out.extend(['### '+sec['heading'],'']+sec['lines']+[''])
    body='\n'.join(out).strip()
    def repl(m):
        key=m.group(2)
        return m.group(1)+'«'+heading_map[key]+'»' if key in heading_map else m.group(0)
    body=re.sub(r'\b(раздел\s+)(\d+)\b',repl,body,flags=re.I)
    body=re.sub(r'\n{3,}','\n\n',body)
    return title,body

def apply_repairs(n,text):
    for old,new in REPAIRS.get(n,[]):
        if hasattr(old,'sub'): text=old.sub(new,text)
        else:
            if old not in text and new and new not in text:
                print(f'ВНИМАНИЕ: repair не найден для {n}: {str(old)[:90]}')
            text=text.replace(old,new)
    return re.sub(r'\n{3,}','\n\n',text).strip()

def source_label(path):
    stem=Path(path).stem
    return META_LABELS.get(stem,stem)

def format_source_list(entries):
    lines=[]
    groups=[('Нормативные правовые акты и судебная практика','law'),('Учебные издания','book'),('Карточки актов в материалах репозитория','meta')]
    num=1
    for title,kind in groups:
        items=[e for e in entries if e['group']==kind]
        if not items: continue
        lines.append(f'**{title}:**')
        lines.append('')
        for e in items:
            lines.append(f"{num}. {source_label(e['path'])}. Файл репозитория: `{e['path']}`.")
            num+=1
        lines.append('')
    return '\n'.join(lines).strip()

_lit_path=Path(__file__).resolve().with_name('literature_selection_121.json')
if not _lit_path.exists():
    _lit_path=Path('/tmp/literature_selection.json')
lit_selection={int(k):v for k,v in json.load(open(_lit_path)).items()}
META_SOURCES={
    99:['Административная деятельность полиции/2. Источники/1. Нормативные правовые акты/7. Приказы МВД России/Справки из архива пользователя (txt, не сверены)/18_Приказ_МВД_1266_от_31_12_2015_ИВС_МЕТАДАННЫЕ.txt'],
    112:['Административная деятельность полиции/2. Источники/1. Нормативные правовые акты/7. Приказы МВД России/Справки из архива пользователя (txt, не сверены)/17_Приказ_МВД_381_от_28_03_2015_Взаимодействие_транспорт_МЕТАДАННЫЕ.txt'],
    113:['Административная деятельность полиции/2. Источники/1. Нормативные правовые акты/7. Приказы МВД России/Справки из архива пользователя (txt, не сверены)/17_Приказ_МВД_381_от_28_03_2015_Взаимодействие_транспорт_МЕТАДАННЫЕ.txt'],
}
META_LABELS={
    '18_Приказ_МВД_1266_от_31_12_2015_ИВС_МЕТАДАННЫЕ':'Приказ МВД России от 31.12.2015 № 1266 — карточка акта в архиве пользователя (без текста)',
    '17_Приказ_МВД_381_от_28_03_2015_Взаимодействие_транспорт_МЕТАДАННЫЕ':'Приказ МВД России от 28.03.2015 № 381 — карточка акта в архиве пользователя (без текста)',
}
IGNORED_UNMATCHED={
    99:{'от 31.12.2015 № 1266'},
    112:{'от 28.03.2015 № 381'},
    113:{'от 28.03.2015 № 381'},
}

def main():
    stats={}; source_counts={}; problems=[]
    files=sorted(p for p in ANS.glob('[0-9][0-9][0-9]-*.md') if not p.name.endswith('-istochniki.md'))
    assert len(files)==121, len(files)
    for p in files:
        n=int(p.name[:3])
        title,body=clean(p.read_text())
        body=apply_repairs(n,body)
        laws,unmatched=extract_sources(body)
        entries=[{'path':r['path'],'group':'law'} for r in laws]
        entries.append({'path':lit_selection[n]['general']['path'],'group':'book'})
        specific=lit_selection[n]['specific']
        if specific: entries.append({'path':specific[0]['path'],'group':'book'})
        if n==28:
            entries.append({'path':'Административная деятельность полиции/2. Источники/3. Учебная литература/Административная деятельность полиции. Тема 10. Административно-юрисдикционная деятельность полиции (фрагмент….pdf','group':'book'})
        for path in META_SOURCES.get(n,[]): entries.append({'path':path,'group':'meta'})
        # De-duplicate and verify that every source is a real repository file.
        unique={}
        for e in entries:
            if not (ROOT/e['path']).is_file():
                problems.append((n,'missing file',e['path'])); continue
            unique[e['path']]=e
        entries=list(unique.values())
        unmatched=[u for u in unmatched if u not in IGNORED_UNMATCHED.get(n,set())]
        if unmatched: problems.append((n,'unmatched citations',sorted(set(unmatched))))
        source_text=format_source_list(entries)
        main_text=f"{title}\n\n{body}\n\n## Источники\n\n{source_text}\n"
        p.write_text(main_text,encoding='utf-8')
        src_file=p.with_name(p.stem+'-istochniki.md')
        src_file.write_text(f"# Источники к вопросу {n}\n\n{title.removeprefix(f'# Вопрос {n}. ')}\n\n{source_text}\n",encoding='utf-8')
        stats[n]={'chars':len(body),'words':len(re.findall(r'\b\w+[\w-]*\b',body,re.U)),'headings':len(re.findall(r'^### ',body,re.M)),'sources':len(entries),'law_sources':len(laws),'book_sources':sum(e['group']=='book' for e in entries)}
        source_counts[n]=len(entries)
    idx=ANS/'index.json'
    if idx.exists(): idx.unlink()
    Path('/tmp/final_stats.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
    Path('/tmp/final_problems.json').write_text(json.dumps(problems,ensure_ascii=False,indent=2))
    print('Ответов:',len(stats))
    print('Знаков: всего',sum(v['chars'] for v in stats.values()),'мин',min(v['chars'] for v in stats.values()),'медиана',statistics.median(v['chars'] for v in stats.values()),'макс',max(v['chars'] for v in stats.values()))
    print('Источников: мин',min(source_counts.values()),'медиана',statistics.median(source_counts.values()),'макс',max(source_counts.values()))
    print('Проблемы:',json.dumps(problems,ensure_ascii=False,indent=2))
    print('Меньше 5600 знаков:',[n for n,v in stats.items() if v['chars']<5600])

if __name__=='__main__': main()
