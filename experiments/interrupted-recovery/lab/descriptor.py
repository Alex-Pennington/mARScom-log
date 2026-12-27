"""Controls run after the interruption trials. Usage: descriptor.py PROFILE"""
from recover import *

# Synthetic damage: zero the main volume descriptor (LBA 16) on a separate copy
# of the header2 image. Both paths then run in the usual isolated box.
C=D/'descriptor';C.mkdir()
img=C/'case.iso';shutil.copyfile(D/'header2/case.iso',img)
img.chmod(0o600)
before=sha(img)
with img.open('r+b') as f:
 f.seek(16*2048);original=f.read(2048)
 assert original[:6]==b'\x01CD001'
 f.seek(16*2048);f.write(bytes(2048))
img.chmod(0o400)
(C/'mutation.json').write_text(json.dumps(dict(before=before,after=sha(img),offset=16*2048,size=2048,source='header2')))
for method in ['normal','lba']:recover('descriptor',method,address)
n,b=[json.loads((C/(x+'.json')).read_text()) for x in ['normal','lba']]
assert n['status']!=0 and 'passed' not in n
assert b['passed'] and b['selected']

# Week 26 from the killed writer. Listing and restore succeed without acknowledgement.
r=json.loads((D/'header2/result.json').read_text())
assert r['status']==137 and 'Recorded and verified' not in r['output']
week26=re.search(r'backup (\S+)',r['output'])[1]
F=D/'followup';F.mkdir()
def restore(image,ID,name):
 out=F/(name+'.db')
 q=run([R/'mARScom-restore','--image',image,ID,out],F/(name+'.log'),ok=False)
 digest=sha(out) if q.returncode==0 else None
 out.unlink(missing_ok=True)
 return dict(status=q.returncode,sha=digest)
info=dict(profile=P,unacknowledged=dict(id=week26,writer=r['status'],**restore(D/'header2/case.iso',week26,'week26')),next={})
source=F/'week26-source.db'
run([R/'mARScom-backup',D/'station.db',source],F/'source.log')
info['unacknowledged']['expected']=sha(source);source.unlink()
assert info['unacknowledged']['sha']==info['unacknowledged']['expected']

# Run the next scheduled backup on a disposable copy of every interrupted image.
for case in ['10','50','90','payload','meta','header1','header2']:
 if not (D/case/'case.iso').exists():continue
 image=F/(case+'.iso');shutil.copyfile(D/case/'case.iso',image);image.chmod(0o600)
 q=weekly(P,D/'station.db',image,F/(case+'-backup.log'))
 assert 'Recorded and verified' in q.stdout
 info['next'][case]=dict(backup=q.returncode,sessions=len(toc(image,F/(case+'-toc'))),week25=restore(image,ID,case))
 assert info['next'][case]['week25']['sha']==m['sha']
 image.unlink()
(F/'result.json').write_text(json.dumps(info,indent=2));print(json.dumps(info,indent=2))
