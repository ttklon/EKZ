#!/usr/bin/env python3
import sqlite3,sys,re
from pathlib import Path
DB=Path(__file__).resolve().parents[1]/'corpus.sqlite'
sid=int(sys.argv[1]); phrase=sys.argv[2]; span=int(sys.argv[3]) if len(sys.argv)>3 else 6000
con=sqlite3.connect(DB); text=con.execute('select text from sources where id=?',(sid,)).fetchone()[0]
for m in re.finditer(re.escape(phrase),text,re.I):
    s=max(0,m.start()-span//3); e=min(len(text),m.end()+span)
    print(f'--- OFFSET {m.start()} ---\n{text[s:e]}')
    break
else: print('NOT FOUND')
