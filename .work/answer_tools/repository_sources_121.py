from pathlib import Path
import re,json,collections,unicodedata
ROOT=Path(__file__).resolve().parents[2]
ADP=ROOT/'Административная деятельность полиции'
SRC=ADP/'2. Источники'

def normnum(s):
    s=s.strip().lower().replace('–','-').replace('—','-').replace(' ','')
    return str(int(s)) if s.isdigit() else s

def parse_name(name):
    ids=set()
    for m in re.finditer(r'№\s*([0-9]+(?:\.[0-9]+)?-(?:ФЗ|ФКЗ)|[0-9]+-[0-9]+)',name,re.I):
        ids.add(m.group(1).lower())
    pairs=set()
    for m in re.finditer(r'от\s*(\d{2}\.\d{2}\.\d{4})\s*№\s*([0-9]+(?:\.[0-9]+)?(?:-[А-Яа-яA-Za-z]+)?)',name):
        pairs.add((m.group(1),normnum(m.group(2))))
    return ids,pairs

# Repository files, prioritizing ADP sources.
records=[]
for p in ROOT.rglob('*'):
    if not p.is_file() or '.git' in p.parts or 'answers' in p.parts or '.work' in p.parts: continue
    if p.suffix.lower() not in {'.pdf','.txt','.docx','.html','.htm'}: continue
    if 'Исходные страницы' in p.parts: continue
    try: rel=p.relative_to(ROOT)
    except: continue
    ids,pairs=parse_name(p.name)
    in_adp=str(rel).startswith('Административная деятельность полиции/2. Источники/')
    kind='other'
    if in_adp:
        if '/1. Нормативные' in str(rel): kind='law'
        elif '/2. Судебная' in str(rel): kind='court'
        elif '/3. Учебная' in str(rel): kind='book'
        elif '/4. Научные' in str(rel): kind='science'
        elif '/5. Эмпирические' in str(rel): kind='empirical'
    records.append({'path':str(rel),'name':p.name,'stem':p.stem,'ids':ids,'pairs':pairs,'adp':in_adp,'kind':kind})
ididx=collections.defaultdict(list); pairidx=collections.defaultdict(list)
for r in records:
    for x in r['ids']: ididx[x].append(r)
    for x in r['pairs']: pairidx[x].append(r)

def rank(r):
    s=0
    if r['adp']: s+=100
    if r['kind'] in {'law','court'}: s+=20
    if 'утратил силу' in r['name'].lower(): s-=50
    if 'действующая редакция' in r['name'].lower(): s+=8
    if 'официальное опубликование' in r['name'].lower(): s-=2
    if 'исходные' in r['name'].lower(): s-=20
    if r['path'].endswith('.pdf'): s+=2
    return s

def best(candidates,context=''):
    if not candidates: return None
    cw=set(re.findall(r'[а-яёa-z]{4,}',context.lower()))
    def score(r):
        nw=set(re.findall(r'[а-яёa-z]{4,}',r['name'].lower()))
        return rank(r)+3*len(cw&nw)
    return sorted(candidates,key=score,reverse=True)[0]

AMBIGUOUS_IDS = {
    '3-фз': [('наркот', 'ФЗ от 08.01.1998 № 3-ФЗ'), ('полиц', 'ФЗ от 07.02.2011 № 3-ФЗ')],
    '114-фз': [('выезд', 'ФЗ от 15.08.1996 № 114-ФЗ'), ('въезд', 'ФЗ от 15.08.1996 № 114-ФЗ'), ('экстремист', 'ФЗ от 25.07.2002 № 114-ФЗ')],
    '52-фз': [('животн', 'ФЗ от 24.04.1995 № 52-ФЗ'), ('страхован', 'ФЗ от 28.03.1998 № 52-ФЗ'), ('санитар', 'ФЗ от 30.03.1999 № 52-ФЗ')],
    '248-фз': [('контрол', 'ФЗ от 31.07.2020 № 248-ФЗ'), ('надзор', 'ФЗ от 31.07.2020 № 248-ФЗ'), ('коап', 'ФЗ от 26.07.2026 № 248-ФЗ')],
    '294-фз': [('контрол', 'ФЗ от 26.12.2008 № 294-ФЗ'), ('защит', 'ФЗ от 26.12.2008 № 294-ФЗ'), ('коап', 'ФЗ от 04.08.2026 № 294-ФЗ')],
}

def find_by_id(x,context=''):
    key=x.lower()
    candidates=ididx.get(key,[])
    if len(candidates)>1 and key in AMBIGUOUS_IDS:
        low=context.lower().replace('ё','е')
        for token,filename in AMBIGUOUS_IDS[key]:
            if token in low:
                for r in candidates:
                    if r['name'].startswith(filename):
                        return r
        # В АДП краткая форма «Закон № 248-ФЗ» означает действующий
        # закон о государственном контроле, если прямо не названы изменения КоАП.
        if key == '248-фз':
            for r in candidates:
                if r['name'].startswith('ФЗ от 31.07.2020 № 248-ФЗ'):
                    return r
        if key == '294-фз':
            for r in candidates:
                if r['name'].startswith('ФЗ от 26.12.2008 № 294-ФЗ'):
                    return r
        return None
    return best(candidates,context)

def find_by_pair(date,num,context=''):
    candidates=pairidx.get((date,normnum(num)),[])
    # If the number includes -FZ, also try the bare number.
    if not candidates and '-' in num:
        candidates=pairidx.get((date,normnum(num.split('-')[0])),[])
    return best(candidates,context)

# Alias -> exact repository file predicate.
ALIASES=[
 ('конституция','Конституция РФ'),
 ('коап рф','195-ФЗ'),('кодекс российской федерации об административных правонарушениях','195-ФЗ'),
 ('упк рф','174-ФЗ'),('уголовно-процессуальный кодекс','174-ФЗ'),
 ('ук рф','63-ФЗ'),('уголовный кодекс','63-ФЗ'),
 ('кас рф','21-ФЗ'),
 ('гражданский кодекс','51-ФЗ'),('семейный кодекс','223-ФЗ'),
 ('водный кодекс','74-ФЗ'),('воздушный кодекс','60-ФЗ'),('лесной кодекс','200-ФЗ'),('земельный кодекс','136-ФЗ'),
 ('кодекс внутреннего водного транспорта','24-ФЗ'),
 ('закон о полиции','ФЗ от 07.02.2011 № 3-ФЗ'),
 ('закон о гражданстве','138-ФЗ'),
 ('закон о безопасности дорожного движения','196-ФЗ'),
 ('закон о службе','342-ФЗ'),('о службе в органах внутренних дел','342-ФЗ'),
 ('закон о собраниях','54-ФЗ'),('о собраниях, митингах','54-ФЗ'),
 ('закон о миграционном','109-ФЗ'),('закон о беженцах','4528-1'),
 ('закон о правовом положении иностранных','115-ФЗ'),
 ('закон о наркотических','ФЗ от 08.01.1998 № 3-ФЗ'),
 ('закон об оружии','150-ФЗ'),('федеральный закон «об оружии','150-ФЗ'),
 ('о государственной дактилоскопической','128-ФЗ'),
 ('о персональных данных','152-ФЗ'),('об информации, информационных технологиях','149-ФЗ'),
 ('о профилактике правонарушений','182-ФЗ'),
 ('о прокуратуре','2202-1'),('о защите прав потребителей','2300-1'),
 ('о государственной тайне','5485-1'),('о закрытом административно','3297-1'),
 ('о праве граждан','5242-1'),('о вынужденных переселенцах','4530-1'),
 ('о средствах массовой информации','2124-1'),
 ('об административном надзоре','64-ФЗ'),('об оперативно-розыскной','144-ФЗ'),
 ('о транспортной безопасности','16-ФЗ'),('о железнодорожном транспорте','17-ФЗ'),
 ('об исполнительном производстве','229-ФЗ'),('о содержании под стражей','103-ФЗ'),
 ('о государственном контроле','ФЗ от 31.07.2020 № 248-ФЗ'),
 ('о противодействии терроризму','35-ФЗ'),('о противодействии экстремистской','114-ФЗ'),
 ('об общественных объединениях','82-ФЗ'),
 ('об участии граждан в охране общественного порядка','44-ФЗ'),
 ('о полиции','ФЗ от 07.02.2011 № 3-ФЗ'),
]

def find_alias(needle):
    n=needle.lower()
    candidates=[]
    for r in records:
        if not r['adp'] or r['kind'] not in {'law','court'}: continue
        name=r['name'].lower()
        if n=='конституция' and 'конституция рф' in name: candidates.append(r)
        elif n.endswith('-фз') or re.match(r'^\d{3,4}-\d$',n):
            if n in name: candidates.append(r)
        elif n in name: candidates.append(r)
    return best(candidates,n)

# Resolve quoted titles of legal acts exactly against filenames.
def normalize_title(s):
    s=s.lower().replace('ё','е')
    s=re.sub(r'[^а-яa-z0-9]+',' ',s)
    return re.sub(r'\s+',' ',s).strip()
titleidx=collections.defaultdict(list)
for r in records:
    if not r['adp'] or r['kind'] not in {'law','court'}: continue
    n=normalize_title(r['stem'])
    # Remove the standard act prefix and date/number to get its title.
    n=re.sub(r'^(фз|фкз|закон рф|указ президента рф|постановление правительства рф|приказ мвд россии|постановление пленума вс рф|определение кс рф|постановление кс рф)\s+','',n)
    n=re.sub(r'^от\s+\d+\s+\d+\s+\d+\s+','',n)
    n=re.sub(r'^№?\s*[0-9]+(?:\s+[0-9]+)?(?:\s+[а-яa-z]+)?\s+','',n)
    if len(n)>=12: titleidx[n].append(r)

def find_quoted_titles(text):
    found=[]
    for m in re.finditer(r'«([^»]{8,150})»',text):
        phrase=m.group(1).strip()
        if not re.match(r'(?i)(о\s|об\s|правила|положение|инструкция|наставление|кодекс|административный регламент)',phrase): continue
        n=normalize_title(phrase)
        cand=titleidx.get(n,[])
        if not cand:
            for title,recs in titleidx.items():
                if (n in title or title in n) and min(len(n),len(title))>=15:
                    cand.extend(recs)
        r=best(cand,text[max(0,m.start()-150):m.end()+100])
        if r: found.append(r)
    return found

def extract_sources(text):
    found=[]; unmatched=[]
    # Full date + number citations.
    full_spans=[]
    for m in re.finditer(r'от\s*(\d{2}\.\d{2}\.\d{4})\s*г?\.?\s*№\s*([0-9]+(?:\.[0-9]+)?(?:-[А-Яа-яA-Za-z]+)?)',text):
        full_spans.append(m.span())
        context=text[max(0,m.start()-180):m.end()+180]
        r=find_by_pair(m.group(1),m.group(2),context)
        if r: found.append(r)
        else: unmatched.append(m.group(0))
    # Law numbers without full date. Do not remap a full citation whose exact
    # date is absent from the repository to another act with the same number.
    for m in re.finditer(r'№\s*([0-9]+(?:\.[0-9]+)?-(?:ФЗ|ФКЗ)|[0-9]{3,4}-\d)\b',text,re.I):
        if any(a <= m.start() < b for a,b in full_spans):
            continue
        context=text[max(0,m.start()-200):m.end()+200]
        r=find_by_id(m.group(1),context)
        if r: found.append(r)
        else: unmatched.append(m.group(0))
    # Short aliases.
    low=text.lower().replace('ё','е')
    for alias,key in ALIASES:
        if alias in low:
            r=find_alias(key)
            if r: found.append(r)
    found.extend(find_quoted_titles(text))
    # De-duplicate, preserving the best-ranked file per legal act.
    unique={}
    for r in found:
        key=r['path']
        unique[key]=r
    return sorted(unique.values(),key=lambda r:(r['kind'],r['name'])),unmatched

if __name__=='__main__':
    answers=json.load(open('/tmp/cleaned_answers.json'))
    report={}; all_unmatched={}
    for n,text in answers.items():
        src,un=extract_sources(text)
        report[n]=[r['path'] for r in src]
        if un: all_unmatched[n]=sorted(set(un))
        print(n,len(src),'; '.join(r['name'] for r in src))
        if un: print('  UNMATCHED',sorted(set(un)))
    Path('/tmp/law_sources.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    Path('/tmp/unmatched_sources.json').write_text(json.dumps(all_unmatched,ensure_ascii=False,indent=2))
