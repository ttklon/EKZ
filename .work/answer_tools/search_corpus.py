#!/usr/bin/env python3
import sqlite3,sys
con=sqlite3.connect('.work/corpus.sqlite')
q=sys.argv[1]; disc=sys.argv[2] if len(sys.argv)>2 else 'Административная деятельность полиции'; lim=int(sys.argv[3]) if len(sys.argv)>3 else 30
sql='''select p.id,p.kind,p.path,bm25(sources_fts) rank,snippet(sources_fts,0,'>>>','<<<',' … ',45) from sources_fts join paths p on p.source_id=sources_fts.rowid where sources_fts match ? and p.discipline=? order by rank limit ?'''
for row in con.execute(sql,(q,disc,lim)):
 print('\nID',row[0],row[1],'rank',row[3],'\n',row[2],'\n',row[4])
