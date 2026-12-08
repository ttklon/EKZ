#!/usr/bin/env python3
import re,sys
from pathlib import Path
src=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
raw=src.read_text()
raw=re.sub(r'=== СТРАНИЦА \d+ ===','',raw)
raw=re.sub(r'(?m)^\s*\d{1,3}\s*$','',raw)
# points at original line starts
lines=raw.splitlines(); points={}; cur=None
for line in lines:
 m=re.match(r'^(\d{1,2})\.\s+(.*)',line)
 if m and 1<=int(m.group(1))<=86:
  cur=int(m.group(1)); points.setdefault(cur,[]).append(m.group(2))
 elif cur is not None:
  points[cur].append(line)
for n,parts in points.items():
 t=' '.join(parts)
 t=re.sub(r'\s+',' ',t).strip()
 (out/f'order736_p{n}.txt').write_text(t)
 print(n,len(t))
