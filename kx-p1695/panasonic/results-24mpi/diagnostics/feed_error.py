"""Diagnostic only: per-band displacement of a physical scan against the known raster."""
import sys, numpy as np, cv2
from PIL import Image
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from printer import MARKS, render
from codec import frames, traffic
from scan import transform
g=np.asarray(Image.open(sys.argv[1]).convert("L"))
if len(sys.argv)>2: k=5100/1800; M=cv2.getPerspectiveTransform(np.float32(MARKS),np.float32([(68*k,150.5*k),(1700*k,156*k),(1701.5*k,2320*k),(70.5*k,2317*k)]))
else: M=transform(g)
S=8  # px per 1/72 in
r=cv2.warpPerspective(g,M@np.array([[1/S,0,(.5/S)-.5],[0,1/S,(.5/S)-.5],[0,0,1]]),(576*S,760*S),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderValue=255)
ink=(255-cv2.blur(r,(5,5)).astype(np.float32)); ink-=ink.mean()
raw=traffic()[:3*7072]; ref=render(list(frames(raw,24,screening=True))[0],raw)[:, ::2].astype(np.float32)
ref=ref.repeat(S,0).repeat(S,1)
names=["left","mid","right"]; cols=[(45,207),(207,369),(369,531)]; out={}
for n,(a,b) in zip(names,cols):
    v=[]
    for band in range(7,88):
        y=band*8*S; t=ref[y:y+8*S,a*S:b*S]; t=t-t.mean()
        if t.std()<.1: v.append((np.nan,np.nan)); continue
        P=4*S; reg=ink[y-P:y+8*S+P, a*S-S*2:b*S+S*2]
        c=cv2.matchTemplate(reg,t,cv2.TM_CCOEFF_NORMED); j=np.unravel_index(c.argmax(),c.shape); v.append(((j[0]-P)/S,(j[1]-2*S)/S))
    v=np.array(v); out[n]=v
    print(f"{n:5s} vertical offset, 1/72 in: min {np.nanmin(v[:,0]):+.2f} max {np.nanmax(v[:,0]):+.2f} | horizontal min {np.nanmin(v[:,1]):+.2f} max {np.nanmax(v[:,1]):+.2f} | band step sd {np.nanstd(np.diff(v[:,0])):.2f} worst {np.nanmax(np.abs(np.diff(v[:,0]))):.2f}")
print("band  left mid right (vertical, 1/72 in; one module = 3)")
for i in range(0,81,4): print(i+7,*[f"{out[n][i,0]:+.2f}" for n in names])
