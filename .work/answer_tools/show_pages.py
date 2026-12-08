#!/usr/bin/env python3
import re,sys
from pathlib import Path
p=Path(sys.argv[1]); a=int(sys.argv[2]); b=int(sys.argv[3]) if len(sys.argv)>3 else a
t=p.read_text(encoding='utf-8')
for m in re.finditer(r'=== СТРАНИЦА (\d+) ===\n(.*?)(?==== СТРАНИЦА \d+ ===|\Z)',t,re.S):
 n=int(m.group(1))
 if a<=n<=b:
  print(f'=== СТРАНИЦА {n} ===')
  print(m.group(2).strip())
