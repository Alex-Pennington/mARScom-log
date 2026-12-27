from build import *
P=sys.argv[1]; D=L/P; m=json.loads((D/'manifest.json').read_text())
ID=m['ids'][-1]; address=m['lbas'][-1]; base='/mARScom/'+ID
def call(img,path,name,args):
 path.mkdir(exist_ok=True)
 r=run([L/'box',img,path,*args],path.parent/(path.name+'-'+name+'.log'),ok=False)
 return r
def select(lba):return ['xorriso','-no_rc','-load','sbsector',str(lba),'-indev','stdio:/case.iso']
def control():
 C=D/'corrupt';C.mkdir()
 img=C/'case.iso';shutil.copyfile(D/'50/case.iso',img)
 r=call(img,C/'map','extent',select(address)+['-find',base,'-type','f','-exec','report_lba','--','-end'])
 match=re.search(r"File data lba:\s*0\s*,\s*(\d+)\s*,\s*\d+\s*,\s*(\d+)\s*,\s*'[^']*/snapshot.zst'",r.stdout)
 start,size=map(int,match.groups());offset=start*2048+size//2
 before=sha(img)
 with img.open('r+b') as f:
  f.seek(offset); b=f.read(1);f.seek(offset);f.write(bytes([b[0]^1]))
 img.chmod(0o400)
 (C/'mutation.json').write_text(json.dumps(dict(before=before,after=sha(img),offset=offset,extent=start,size=size)))
def recover(case,method,lba):
 source='50' if case in ['wrong','outside'] else case
 img=D/source/'case.iso'
 C=D/case; C.mkdir(exist_ok=True);path=C/method
 assert not path.exists()
 digest=sha(img)
 def cmd(name,*args):return call(img,path,name,args)
 info=dict(profile=P,case=case,method=method,image=digest,lba=lba)
 if method=='normal':
  r=cmd('list','mARScom-restore','--image','/case.iso','--list')
  info.update(liststatus=r.returncode,ids=len(r.stdout.splitlines()),listed=ID in r.stdout)
  ret=cmd('restore','mARScom-restore','--image','/case.iso',ID,'out.db')
 else:
  a=select(lba)
  r=cmd('list',*a,'-ls',base,'-end')
  tree=cmd('tree',*a,'-ls','/mARScom','--','-end')
  info.update(liststatus=r.returncode,listed='snapshot.zst' in r.stdout,ids=len(re.findall(r"^'\d{8}T",tree.stdout,re.M)),selected=('from LBA '+str(lba)+'\n') in r.stderr)
  ret=cmd('extract',*a,'-osirrox','on','-overwrite','off','-extract_single',base+'/snapshot.zst','snapshot.zst','-extract_single',base+'/snapshot.zst.sha256','snapshot.zst.sha256','-end')
  info['extract']=ret.returncode
  if not ret.returncode:ret=cmd('restore','mARScom-restore','snapshot.zst','out.db')
 info['status']=ret.returncode
 if ret.returncode==0:
  sql='PRAGMA integrity_check;\n'
  if P=='general':
   sql+='select count(*) from log; select count(*) from log where id not between 1 and 12950 or body is not ('+'case ((id-1)%74) '+''.join("when %d then X'%s' "%(i,(bytes([i])*(80 if i<50 else 128)).hex()) for i in range(74))+'end);'
  else:
   sql+="select count(*) from t; select count(*) from t where id not between 25 and 846808 or kind is not (case when id between 838049 and 846784 then 'TEL' else 'MSG' end) or body is not zeroblob(case when kind='TEL' then 128 else 328 end);"
  r=cmd('check','sqlite3','-readonly','-bail','out.db',sql)
  h=cmd('hash','sha256sum','out.db').stdout.split()[0]
  info.update(sha=h,size=(path/'out.db').stat().st_size,sqlite=r.stdout.splitlines(),passed=(h==m['sha'] and (path/'out.db').stat().st_size==m['size'] and r.returncode==0 and r.stdout.splitlines()==['ok',str(m['rows']),'0']))
 assert sha(img)==digest
 (C/(method+'.json')).write_text(json.dumps(info,indent=2));print(case,method,info.get('ids'),info.get('selected'),info.get('extract'),info['status'],info.get('passed'),info.get('sqlite'),flush=True)
if __name__=='__main__':
 control()
 for case in ['50','10','90','meta','corrupt','wrong','outside']:
  for method in ['normal','lba']:
   recover(case,method,{'wrong':m['lbas'][-2],'outside':99999999}.get(case,address))
