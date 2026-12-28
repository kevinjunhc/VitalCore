from base_comun import *
from multiprocessing import Pool
import os,itertools
import vitalcore.detector as D
from vitalcore.detector import _rolling_count
from numpy.lib.stride_tricks import sliding_window_view as swv
_orig=D._robust_baseline
def lagged(W,lag):
    def f(x,_W,Wm):
        n=len(x); med=np.full(n,np.nan); mad=np.full(n,np.nan)
        L=lag+W
        if n>L:
            w=swv(x[:n-lag-1],W)[:n-L]; mm=np.median(w,axis=1); med[L:L+len(mm)]=mm; mad[L:L+len(mm)]=np.median(np.abs(w-mm[:,None]),axis=1)
        for i in range(Wm,min(n,L)):
            hi=i-lag if i-lag>=Wm else min(i,Wm if i<lag+Wm else i)
            h=x[max(0,hi-W):hi]; mm=np.median(h); med[i]=mm; mad[i]=np.median(np.abs(h-mm))
        return med,mad
    return f
def v2(prep,kL,wL,act=True):
    g=prep.g_valid; has=(g>=0)&~prep.absent; gi=np.clip(g,0,None); s=np.where(has,prep.v_s[gi],0)
    cand=(prep.v_s>=2)|prep.v_devc
    per=has&(_rolling_count(cand,prep.v_gstart,5)>=4)[gi]
    lon=has&(_rolling_count(cand,prep.v_gstart,wL)>=kL)[gi]
    s3=has&(_rolling_count(prep.v_s==3,prep.v_gstart,5)>=4)[gi]
    dev=np.nan_to_num(np.where(has,prep.v_dev[gi],np.nan),nan=np.inf)
    okact=prep.activity&(dev[:,0]<=40)&(dev[:,2]<=8)&~per[:,1]
    a_s3=s3[:,1]|((s3[:,0]|s3[:,2])&~okact)
    a_sp=per[:,1]&(per[:,0]|per[:,2])
    a_long=lon[:,0]&lon[:,2]&~okact
    a=a_s3|a_sp|a_long
    sc=20*per.any(1)+10*np.where(per,s,0).max(1)+15*np.minimum(np.maximum(per.sum(1)-1,0),2)
    return SchemeOut('v2',a,np.where(a,sc,0.))
bases={'W30 (actual)':None,'W60 lag30':(60,30),'W120 lag30':(120,30),'W120 lag60':(120,60)}
longs=[(4,5),(9,10),(13,15),(18,20)]
def job(a):
    s,b,sn=a; sim=sim_with(SimConfig(),**scen[sn]); scn=generate(s,sim)
    D._robust_baseline=_orig if bases[b] is None else lagged(*bases[b])
    prep=prepare(scn.stream,det); o={}
    if bases[b] is None: o['VC']=evaluate(scn,run_scheme(prep,'VC',det))
    for kl in longs: o[f'v2 {b} FC+FR {kl[0]}/{kl[1]}']=evaluate(scn,v2(prep,*kl))
    return sn,o
if __name__=='__main__':
    sns=['base','rampa lenta 60 (ev 180-240)']
    J=[(s,b,n) for n in sns for b in bases for s in range(1001,1031)]
    R={}
    with Pool(max(2,os.cpu_count()//2)) as p:
        for sn,o in p.imap_unordered(job,J,chunksize=4):
            for k,v in o.items(): R.setdefault((sn,k),[]).append(v)
    for sn in sns:
        print('##',sn)
        for (q,k),v in sorted(R.items()):
            if q==sn: print(f'  {k:34}',summ(v))
