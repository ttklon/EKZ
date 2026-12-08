#!/usr/bin/env python3
import sqlite3,sys
from pathlib import Path
con=sqlite3.connect('.work/corpus.sqlite')
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
for i in map(int,sys.argv[2:]):
 row=con.execute('select s.text,p.path,p.source_id from sources s join paths p on p.source_id=s.id where p.id=?',(i,)).fetchone()
 if not row: print('NO PATH',i); continue
 p=out/(str(i)+'.txt'); p.write_text(row[0]); print(i,row[2],len(row[0]),row[1].split('/')[-1])
