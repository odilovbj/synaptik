# smooth surface directions, read from the solid itself instead of from the reduced triangles
import numpy as np
from scipy import ndimage as nd
V=np.fromfile('solid.bin',np.uint8).reshape(352,312,292).astype(np.float32);G=nd.gaussian_filter(V,1.9)
g=[-nd.sobel(G,a) for a in (2,1,0)]
for n in ('hi','lo'):
    P=np.fromfile(n+'.v',np.float32).reshape(-1,3);c=(P-np.array([-.073,.752,-.090])-.00025)/.0005;C=c[:,::-1].T
    N=np.stack([nd.map_coordinates(x,C,order=1) for x in g],1);O=np.fromfile(n+'.n',np.float32).reshape(-1,3);O=O*(1 if (O*N).sum()>0 else -1);l=np.linalg.norm(N,axis=1,keepdims=True);N=np.where(l>1e-4,N/np.maximum(l,1e-9),O);print(n,'agreement',(N*O).sum(1).mean(),((N*O).sum(1)<0).mean())
    N/=np.abs(N).sum(1,keepdims=True);s=np.where(N[:,:2]>=0,1,-1);E=np.where(N[:,2:]>=0,N[:,:2],(1-np.abs(N[:,1::-1]))*s);np.round((E*.5+.5)*255).clip(0,255).astype(np.uint8).tofile(n+'.oct')
