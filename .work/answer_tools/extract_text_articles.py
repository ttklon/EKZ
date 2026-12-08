#!/usr/bin/env python3
import re,sys
from pathlib import Path
src=Path(sys.argv[1]); nums=sys.argv[2].split(','); out=Path(sys.argv[3]); out.mkdir(parents=True,exist_ok=True)
t=src.read_text()
t=re.sub(r'\s+',' ',t)
ms=list(re.finditer(r'Статья\s+(\d+(?:\.\d+)?)\.\s+',t))
for num in nums:
 a=None
 for i,m in enumerate(ms):
  if m.group(1)==num:
   a=t[m.start():ms[i+1].start() if i+1<len(ms) else len(t)].strip(); break
 if a is None: print('NOT FOUND',num); continue
 p=out/(src.stem+f'.article_{num}.txt'); p.write_text(a); print(num,len(a))
