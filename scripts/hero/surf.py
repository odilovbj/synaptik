import numpy as np
from scipy import ndimage as nd
from skimage import measure
V=np.fromfile('vol.bin',np.uint8).reshape(352,312,292)
lab,n=nd.label(V);s=np.bincount(lab.ravel());s[0]=0;V=(lab==s.argmax()).astype(np.float32);print('pieces',n,'kept',s.max()/s.sum())
np.packbits(V.astype(bool)).tofile('solid.bits')
G=nd.gaussian_filter(V,1.15);v,f,nm,_=measure.marching_cubes(G,.5,step_size=1);print(len(v),len(f))
v=v[:,::-1]*.0005+np.array([-.073,.752,-.090])+.00025;f=f[:,::-1] if False else f
v.astype(np.float32).tofile('s.v');f.astype(np.uint32).tofile('s.f');V.astype(np.uint8).tofile('solid.bin')
