#!/usr/bin/env python3
"""Извлечение и очистка статей из PDF-источников репозитория."""
import fitz,re,sys,unicodedata
from pathlib import Path

def pdf_text(path):
    d=fitz.open(path)
    pages=[]
    for i,p in enumerate(d):
        t=p.get_text('text',sort=True)
        t=re.sub(r'^\s*Стр\. \d+ из \d+\s*$','',t,flags=re.M)
        pages.append(t)
    return '\n'.join(pages)

def norm(t):
    t=unicodedata.normalize('NFKC',t).replace('\u00ad','')
    t=re.sub(r'\s+',' ',t)
    return t.strip()

def article(t,num):
    ms=list(re.finditer(r'(?<!\S)Статья\s+(\d+(?:\.\d+)?)\.\s+',t))
    for i,m in enumerate(ms):
        if m.group(1)==str(num):
            return norm(t[m.start():ms[i+1].start() if i+1<len(ms) else len(t)])
    raise KeyError(num)

if __name__=='__main__':
    src,num,out=sys.argv[1:4]
    t=pdf_text(src)
    a=article(t,num)
    Path(out).write_text(a)
    print(len(a),a[:400])
