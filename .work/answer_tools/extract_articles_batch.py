#!/usr/bin/env python3
import sys,re,unicodedata
from pathlib import Path
import fitz
src=Path(sys.argv[1]); nums=sys.argv[2].split(','); outdir=Path(sys.argv[3]); outdir.mkdir(parents=True,exist_ok=True)
d=fitz.open(src); pages=[]
for p in d:
    t=p.get_text('text',sort=True)
    t=re.sub(r'^\s*Стр\. \d+ из \d+\s*$','',t,flags=re.M)
    pages.append(t)
t=unicodedata.normalize('NFKC','\n'.join(pages)).replace('\u00ad','')
t=re.sub(r'\s+',' ',t)
(outdir/(src.stem+'.normalized.txt')).write_text(t)
ms=list(re.finditer(r'(?<!\S)Статья\s+(\d+(?:\.\d+)?)\.\s+',t))
found={}
for i,m in enumerate(ms):
    num=m.group(1)
    if num in nums and num not in found:
        found[num]=t[m.start():ms[i+1].start() if i+1<len(ms) else len(t)].strip()
for num in nums:
    if num not in found:
        print('NOT FOUND',num); continue
    p=outdir/f'{src.stem}.article_{num}.txt'; p.write_text(found[num]); print(num,len(found[num]))
