import json,numpy as np
from scipy.integrate import solve_ivp
out={"adex":[],"cortex":[],"wc":[]}
base=dict(C=281,gL=30,EL=-70.6,VT=-50.4,D=2,a=4,b=.0805,tauw=144,Vr=-70.6,I=1)
for ch in [{},dict(I=.8),dict(I=.5),dict(tauw=20,b=.5,Vr=-47.4,I=.8),dict(a=2*281/144,b=0,I=1),dict(I=1.5,b=.2),dict(I=2,a=10)]:
    p={**base,**ch};cut=p['VT']+5*p['D'];y=np.array([p['EL'],0.]);t=0;sp=[]
    for end,I in [(20,0),(460,p['I']*1000),(500,0)]:
        while t<end-1e-12:
            f=lambda t,y:[(p['gL']*(p['EL']-y[0])+p['gL']*p['D']*np.exp(min((y[0]-p['VT'])/p['D'],30))+I-y[1])/p['C'],(p['a']*(y[0]-p['EL'])-y[1])/p['tauw']]
            ev=lambda t,y:y[0]-cut
            ev.terminal=True;ev.direction=1
            s=solve_ivp(f,(t,end),y,method='DOP853',rtol=1e-11,atol=1e-11,events=ev,max_step=1)
            t=s.t[-1];y=s.y[:,-1].copy()
            if s.status==1: sp.append(t);y=np.array([p['Vr'],y[1]+p['b']*1000])
    out["adex"].append(dict(p=p,spikes=sp))
base=dict(gNa=56,gKd=6,gM=.075,gL=.0205,EL=-70.3,VT=-56.2,taumax=608,I=1)
L=lambda x,y: x/np.expm1(x/y) if abs(x)>1e-9 else y
for ch in [{},dict(gM=0),dict(gM=.15),dict(I=.5),dict(I=.2),dict(gM=.03,I=2),dict(gNa=40)]:
    p={**base,**ch}
    def f(t,u,I):
        V,m,h,n,q=u;v=V-p['VT'];return [I-p['gL']*(V-p['EL'])-p['gNa']*m**3*h*(V-50)-p['gKd']*n**4*(V+90)-p['gM']*q*(V+90),.32*L(-(v-13),4)*(1-m)-.28*L(v-40,5)*m,.128*np.exp(-(v-17)/18)*(1-h)-4/(1+np.exp(-(v-40)/5))*h,.032*L(-(v-15),5)*(1-n)-.5*np.exp(-(v-10)/40)*n,(1/(1+np.exp(-(V+35)/10))-q)*(3.3*np.exp((V+35)/20)+np.exp(-(V+35)/20))/p['taumax']]
    y=[p['EL'],0,1,0,1/(1+np.exp(-(p['EL']+35)/10))];sp=[];rest=None
    for a,b,I in [(-400,0,0),(0,50,0),(50,650,p['I']),(650,700,0)]:
        ev=lambda t,u,I:u[0]
        ev.direction=1
        s=solve_ivp(f,(a,b),y,method='LSODA',rtol=1e-10,atol=1e-11,events=ev,args=(I,),max_step=.5);y=s.y[:,-1]
        if b==0:rest=y[0]
        else: sp+=list(s.t_events[0])
    out["cortex"].append(dict(p=p,spikes=[float(x) for x in sp],rest=float(rest)))
base=dict(wee=16,wei=12,wie=15,wii=3,P=1.25,Q=0,tauE=10,tauI=10)
S=lambda x,a,th:1/(1+np.exp(-a*(x-th)))-1/(1+np.exp(a*th))
for ch in [{},dict(P=0),dict(P=.8),dict(P=3),dict(tauI=20),dict(wei=6)]:
    p={**base,**ch}
    s=solve_ivp(lambda t,y:[(-y[0]+(1-y[0])*S(p['wee']*y[0]-p['wei']*y[1]+p['P'],1.3,4))/p['tauE'],(-y[1]+(1-y[1])*S(p['wie']*y[0]-p['wii']*y[1]+p['Q'],2,3.7))/p['tauI']],(0,600),[.1,.05],method='DOP853',rtol=1e-11,atol=1e-12,t_eval=np.arange(0,601,20.))
    out["wc"].append(dict(p=p,E=list(s.y[0]),I=list(s.y[1])))
json.dump(out,open('/home/claude/synaptik/tests/fixtures/more.json','w'))
for k in ('adex','cortex'): print(k,[(len(x['spikes']),[round(1000/d) for d in np.diff(x['spikes'])[[0,-1]]] if len(x['spikes'])>2 else '') for x in out[k]])
print([round(max(x['E'][15:])-min(x['E'][15:]),3) for x in out['wc']])
