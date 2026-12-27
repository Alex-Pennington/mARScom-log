from build import *
P,case=sys.argv[1:]
D=L/P
m=json.loads((D/'manifest.json').read_text())
master=D/'master.iso'
assert sha(master)==m['master']
dest=D/case; dest.mkdir()
img=dest/'case.iso'
shutil.copyfile(master,img)
limit=0
if case!='clean':
 total=int((D/'clean/trace').read_text().split()[-1])
 limit={"meta":-1,"header1":total-32768,"header2":total}.get(case) if not case.isdigit() else round(total*int(case)/100)
 if case=="payload":
  start,span=map(int,re.search(r"File data lba: *0 *, *(\d+) *, *\d+ *, *(\d+)",(D/"clean/extents").read_text()).groups())
  offset=int((D/"clean/trace").read_text().split()[3])
  limit=32768*round((start*2048-offset+span/2)/32768)
env={'PATH':str(L/'trace')+':'+os.environ['PATH'],'LIMIT':str(limit),'TRACE':str(dest/'trace')}
r=weekly(P,D/'station.db',img,dest/'writer.log',env)
img.chmod(0o400)
info=dict(case=case,limit=limit,bytes=img.stat().st_size,original=master.stat().st_size,sha=sha(img),status=r.returncode,output=r.stdout)
(dest/'result.json').write_text(json.dumps(info,indent=2));print(info)
assert sha(master)==m['master']
if case=='clean':
 assert r.returncode==0
 a=toc(img,dest/'toc');assert len(a)==26
 old=listing(img,a[-2],dest/'selection').stdout
 assert m['ids'][-1] in old and re.search(r'Recorded and verified (\S+)',r.stdout)[1] not in old
else: assert r.returncode and 'exit 9 total' in (dest/'trace').read_text()
