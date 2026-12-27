from pathlib import Path
import subprocess as s,os,sys,sqlite3,hashlib,shutil,re,json,time
L=Path(__file__).resolve().parent
R=L.parent
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(args,log,env=None,ok=True):
 r=s.run(args,env=env,capture_output=True,text=True)
 log.write_text(str(args)+'\n'+r.stdout+'\n'+r.stderr+'\nexit='+str(r.returncode))
 if ok and r.returncode:raise Exception(log,r.returncode)
 return r
def toc(img,log):
 r=run(['xorriso','-no_rc','-indev','stdio:'+str(img),'-toc','-end'],log)
 return [int(x) for x in re.findall(r'ISO session\s*:\s*\d+\s*,\s*(\d+)',r.stdout)]
def weekly(P,db,img,log,extra={}):
 env=dict(os.environ,MARSCOM_PROFILE=P,MARSCOM_COMPRESSION='zstd',MARSCOM_MODE='image',MARSCOM_DATABASE=str(db),MARSCOM_TARGET=str(img),MARSCOM_NOTIFY='journal',RUNTIME_DIRECTORY=str(img.parent))
 env.pop('MARSCOM_IMAGE_SECTORS',None)
 env.update(extra)
 return run([R/'mARScom-backup','--scheduled'],log,env,not extra)
def update(P,c,w):
 if P=='general':
  c.execute('CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY,body BLOB)')
  c.executemany('INSERT INTO log(body) VALUES(?)',[(bytes([i])*(80 if i<50 else 128),) for i in range(74)]*7)
 else:
  if w==1:
   c.executescript('CREATE TABLE t(id INTEGER PRIMARY KEY,kind TEXT,body BLOB); CREATE INDEX idx ON t(kind);')
   for n,k,b in [(838048,'MSG',328),(8736,'TEL',128)]:
    c.execute('WITH RECURSIVE n(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<?) INSERT INTO t(kind,body) SELECT ?,zeroblob(?) FROM n',(n,k,b))
  else:
   c.execute("UPDATE t SET id=? WHERE id=?", (846784+w-1,w-1))
 c.commit()
def listing(img,lba,log,base='/mARScom',ok=True):
 return run(['xorriso','-no_rc','-load','sbsector',str(lba),'-indev','stdio:'+str(img),'-ls',base,'-end'],log,ok=ok)
def build(P):
 D=L/P; D.mkdir()
 img=D/'master.iso'; db=D/'station.db'
 c=sqlite3.connect(db); c.execute('PRAGMA journal_mode=WAL')
 ids=[]
 for w in range(1,26):
  update(P,c,w)
  r=weekly(P,db,img,D/f'w{w}.log')
  ids.append(re.search(r'Recorded and verified (\S+)',r.stdout)[1])
  a=toc(img,D/f'toc{w}')
  assert len(a)==w and len(set(ids))==w
  print(P,w,ids[-1],a[-1],img.stat().st_size,flush=True)
  if w==3:
   old=listing(img,a[1],D/'pilot2').stdout
   new=listing(img,a[2],D/'pilot3').stdout
   assert ids[1] in old and ids[2] not in old and ids[2] in new
   listing(img,99999999,D/'pilot-invalid',ok=False)
 img.chmod(0o400)
 raw=D/'independent.db'
 run([R/'mARScom-backup',db,raw],D/'snapshot.log')
 other=D/'from25.db'
 run([R/'mARScom-restore','--image',img,ids[-1],other],D/'restore25.log')
 assert sha(raw)==sha(other)
 count=sqlite3.connect('file:'+str(raw)+'?immutable=1',uri=True).execute('select count(*) from '+('log' if P=='general' else 't')).fetchone()[0]
 assert count==(12950 if P=='general' else 846784)
 manifest=dict(profile=P,ids=ids,lbas=a,size=raw.stat().st_size,rows=count,sha=sha(raw),master=sha(img))
 (D/'manifest.json').write_text(json.dumps(manifest,indent=2))
 update(P,c,26); c.close()
 print(P,manifest['sha'],count,flush=True)
if __name__=='__main__':build(sys.argv[1])
