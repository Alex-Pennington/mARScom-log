from build import *
def get(p):return json.loads(p.read_text())
lines=['# Week 25 recovery on Munin','', 'Both recovery paths reproduced both week 25 databases at every interruption tested. The historical LBA worked. Ordinary restore also worked, so these trials do not establish an advantage over normal recovery. A later control with a damaged main volume descriptor did separate them. See [Follow-up controls](#follow-up-controls).','', '## Results','', 'Bytes are cumulative successful write returns for the week 26 ISO target. The two path columns refer to the explicit week 25 ID. Hash and SQLite results cover both paths except where the wrong-address control deliberately blocks extraction.','', '| Profile | Interruption | Bytes | Normal recovery | LBA recovery | SHA-256 | SQLite integrity |','|---|---|---:|---|---|---|---|']
detail=[]
for P in ('general','aggregate'):
 D=L/P
 m=get(D/'manifest.json')
 assert sha(D/'master.iso')==m['master']
 assert sha(D/'independent.db')==m['sha']==sha(D/'from25.db')
 assert len(set(m['ids']))==25
 for i in range(1,26):
  assert 'Recorded and verified '+m['ids'][i-1] in (D/f'w{i}.log').read_text()
 a=[int(x) for x in re.findall(r'ISO session\s*:\s*\d+\s*,\s*(\d+)',(D/'clean/toc').read_text())]
 assert a[:-1]==m['lbas'] and len(a)==26
 total=int((D/'clean/trace').read_text().split()[-1])
 q=get(D/'clean/result.json')
 assert q['sha']==sha(D/'clean/case.iso') and q['status']==0
 detail.extend(['','### '+P.title(),'',
 f"- Week 25 ID `{m['ids'][-1]}`. Raw database {m['size']:,} bytes, {m['rows']:,} rows. SHA-256 `{m['sha']}`.",
 f"- ISO session starts (LBA 1st through 26th, units of 2,048 bytes) {', '.join(map(str,a))}.",
 f"- Clean week 26 ID `{q['output'].split()[3]}`. Accepted {total:,} bytes. Image grew from {q['original']:,} to {q['bytes']:,} bytes. Master SHA-256 `{m['master']}`.",
 f"- Corruption control flipped bit 0 at byte {get(D/'corrupt/mutation.json')['offset']:,}."])
 for c in ['10','50','90','payload','meta']+(['header1'] if P=='aggregate' else [])+['header2','wrong','outside','corrupt']:
  F=D/c; n,b=[get(F/(x+'.json')) for x in ['normal','lba']]
  assert n['image']==b['image']==sha((D/'50' if c in ('wrong','outside') else F)/'case.iso')
  if c in ('wrong','outside'):
   assert n['passed'] and not b['listed'] and b['extract']!=0
   row=[P,'LBA '+str(b['lba']),'—','Pass','Rejected','Normal only','Normal only']
  elif c=='corrupt':
   assert b['extract']==0 and b['status']==n['status']==1
   for k in ['normal','lba']:assert 'Compressed snapshot checksum mismatch' in (F/(k+'-restore.log')).read_text()
   row=[P,'Corrupted week 25','—','Rejected','Rejected','Compressed mismatch','Skipped']
  else:
   tr=(F/'trace').read_text().splitlines()
   assert tr[-1].startswith('exit 9 total ') and get(F/'result.json')['status']==137
   assert get(F/'result.json')['sha']==b['image']
   count=int(tr[-1].split()[-1])
   assert sum(int(t.split()[5]) for t in tr if t.startswith('io '))==count
   assert n['passed'] and b['passed'] and b['selected'] and b['ids']==25 and b['listed']
   assert n['sha']==b['sha']==m['sha']
   label={'payload':'Inside compressed payload','meta':'Before header','header1':'Between header writes','header2':'Before final fsync'}.get(c,c+'% target')
   if c=='90' and P=='general':label+=' / between header writes'
   row=[P,label,f'{count:,} ({count/total:.2%})',f"Pass ({n['ids']} IDs)",'Pass (25 IDs)','Match','ok']
  lines.append('| '+' | '.join(row)+' |')
lines+=['','## Independent anchors']+detail+['',(L/'notes.md').read_text(),'## Local versions and script hashes','','```text',(L/'versions').read_text().strip(),'```','']
(L/'REPORT.md').write_text('\n'.join(lines))
