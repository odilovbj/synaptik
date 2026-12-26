# Decorative fibre paths that stay inside the brain. An illustration: they are not tractography.
import numpy as np
rng=np.random.default_rng(11);V=np.fromfile('solid.bin',np.uint8).reshape(352,312,292);O=np.array([-.073,.752,-.090]);H=.0005
P=np.fromfile('hi.v',np.float32).reshape(-1,3);N=np.fromfile('hi.n',np.float32).reshape(-1,3);A=np.fromfile('hi.ao',np.uint8).reshape(-1,2)
inside=lambda p:V[tuple(np.clip(((p-O)/H).astype(int),0,[291,311,351]).T[::-1])]
keep=(A[:,1]>90)&~((P[:,1]<.806)&(P[:,2]<-.015))&(np.abs(P[:,0])>.006)&(P[:,1]>.785);S=(P-N*.003)[keep];S=S[inside(S)==1];print(len(S))
def curve(c,n=36):
    c=np.array(c);t=np.linspace(0,1,n)[:,None]
    if len(c)==4:return (1-t)**3*c[0]+3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[2]+t**3*c[3]
    return (1-t)**4*c[0]+4*(1-t)**3*t*c[1]+6*(1-t)**2*t*t*c[2]+4*(1-t)*t**3*c[3]+t**4*c[4]
out=[];ty=[];cnt=[0,0,0];want=[1000,260,340]
from scipy.spatial import cKDTree
T=cKDTree(S)
while sum(cnt)<sum(want):
    k=int(np.argmax([(w-c)/w for w,c in zip(want,cnt)]));a=S[rng.integers(len(S))];s=np.sign(a[0]);j=lambda q:rng.normal(0,q,3)
    core=lambda p:np.array([s*.021,.838+.25*(p[1]-.84),np.clip(p[2],-.045,.045)])
    if k==0:
        b=S[rng.integers(len(S))]
        if np.sign(b[0])!=s or not .025<np.linalg.norm(a-b)<.115:continue
        m=.35+.3*np.linalg.norm(a-b)/.1;c=curve([a,a*(1-m)+core(a)*m+j(.002),b*(1-m)+core(b)*m+j(.002),b])
    elif k==1:
        if a[1]<.835:continue
        b=S[T.query(a*[-1,1,1]+j(.003))[1]];z=np.clip(a[2]*.55,-.030,.034);h=.846-.004*(z/.03)**2;c=curve([a,[s*.026,h+.004,z*1.2],[0,h+.002,z],[-s*.026,h+.004,z*1.2],b])
    else:
        if a[1]<.835:continue
        c=curve([a,[s*.024,.846,a[2]*.45],[s*.019,.826,-.004+a[2]*.1],[s*.008,.800,-.014],[s*.004+rng.normal(0,.0015),.768,-.024+rng.normal(0,.002)]])
    if inside(c).mean()<.985:continue
    out.append(c);ty.append(k);cnt[k]+=1
out=np.array(out);ty=np.array(ty);o=rng.permutation(len(out));np.save('fib.npy',out[o]);np.save('fibt.npy',ty[o]);print(out.shape,cnt)
