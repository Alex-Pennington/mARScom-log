"""Diagnostic experiment on a copy in memory. Does not change the kit's reader."""
import sys, numpy as np, cv2, zxingcpp
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from scan import transform, layout
from codec import parse, frames, traffic, symbol
g=np.asarray(Image.open(sys.argv[1]).convert("L")); M=transform(g)
fr=list(frames(traffic()[:3*7072],24,screening=True))[int(sys.argv[2])-1]
S=12 # px per 1/72in => module 36px
def cut(c):
    x,y,s=c; u=1/S; P=2*S
    return cv2.warpPerspective(g,M@np.array([[u,0,x-P*u+.5*u],[0,u,y-P*u+.5*u],[0,0,1]]),(s*S+2*P,s*S+2*P),flags=cv2.INTER_AREA|cv2.WARP_INVERSE_MAP,borderValue=255).astype(np.float32),P
def border(b):
    b=b.copy()
    for r in (0,26):
        for c in (0,26):
            b[r,c:c+26]=np.arange(26)%2==0; b[r:r+26,c+25]=np.arange(26)%2==1
            b[r+25,c:c+26]=True; b[r:r+26,c]=True
    return b
assert (border(symbol(fr[0])>0)==(symbol(fr[0])>0)).all()
def try_bits(b):
    b=border(b)
    im=np.where(np.pad(b,2),0,255).astype(np.uint8).repeat(4,0).repeat(4,1)
    r=zxingcpp.read_barcode(im,formats=zxingcpp.DataMatrix,is_pure=True)
    if r and r.valid:
        try: return parse(r.bytes)
        except ValueError: return None
hits=[]; m=3*S; res={k:[] for k in "global local track".split()}
for p,c in enumerate(layout(24)):
    t,P=cut(c); ink=255-t; n=54; truth=np.pad(symbol(fr[p]),1)>0
    blur=cv2.boxFilter(ink,-1,(m//2,m//2+6))      # average inside a module
    dxs=range(-6,13,3); rng=np.arange(-20,21,2)
    ctr=P+m//2+np.arange(n)*m
    info=[]
    # global: one offset, one Otsu threshold; score contrast blindly
    def score(dx,d): 
        v=blur[np.ix_(np.clip(ctr+d,0,ink.shape[0]-1),ctr+dx)]; return v
    best=max(((dx,d) for dx in dxs for d in rng),key=lambda q:score(*q).var()); v=score(*best)
    th,_=cv2.threshold(v.astype(np.uint8),0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU); bg=v>th
    hit=None
    for q in sorted(((dx,d) for dx in dxs for d in rng),key=lambda q:-score(*q).var())[:60]:
        w=score(*q); tt,_=cv2.threshold(w.astype(np.uint8),0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU); r=try_bits((w>tt)[1:-1,1:-1])
        if r and r[1]==p: hit=(q,int(((w>tt)!=truth).sum())); break
    hits.append(hit)
    # local threshold per row
    def rowbits(v):
        o=np.empty(v.shape,bool)
        for i,r in enumerate(v):
            lo,hi=np.percentile(r,10),np.percentile(r,90)
            if hi-lo<12: o[i]=r>th
            else: o[i]=r>(lo+hi)/2 if lo<th*.8 or hi>th else r>th
        return o
    bl=rowbits(v)
    # track: row offset follows the paper, by dynamic programming on row contrast (no truth used)
    dx=best[0]; V=np.stack([score(dx,d) for d in rng]); C=V.var(2)  # offsets x rows
    cost=C[:,0].copy(); back=[]
    pen=np.abs(rng[:,None]-rng[None])*C.mean()*.04
    for i in range(1,n):
        q=cost[None]-pen; k=q.argmax(1); back.append(k); cost=q.max(1)+C[:,i]
    k=int(cost.argmax()); path=[k]
    for b in back[::-1]: k=int(b[k]); path.append(k)
    path=path[::-1]; vt=np.stack([V[path[i],i] for i in range(n)]); bt=rowbits(vt)
    for name,b in zip(res,(bg,bl,bt)):
        r=try_bits(b[1:-1,1:-1]); res[name].append((int((b!=truth).sum()), bool(r and r[1]==p)))
for k,v in res.items(): print(f"{k:7s} read {sum(x[1] for x in v)}/12  wrong modules of 2916 per symbol:",[x[0] for x in v])

print("offset search: read %d/12"%sum(h is not None for h in hits),"missing",[i for i,h in enumerate(hits) if h is None],"wrong modules",[h and h[1] for h in hits])
