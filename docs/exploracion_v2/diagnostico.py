from base_comun import *
from multiprocessing import Pool
import os
from vitalcore.evaluation import event_windows
def diag(s):
    scn=generate(s,SimConfig()); st=scn.stream; prep=prepare(st,det); L=scn.labels
    d=L.defect; genuine=np.isin(d,(DEF_NONE,DEF_DELAY,DEF_DUP))
    hit=np.zeros((st.P,st.T),bool); m=(prep.raw_s==3)&genuine&(st.t_avail<st.T); hit[st.pid[m],st.t_avail[m]]=True
    r1=run_scheme(prep,'R1',det); vc=run_scheme(prep,'VC',det,True); tr=vc.trace
    out={'r1':[],'r1gen':[],'vc':[],'chance':[],'icalsup':[0,0],'devage':np.zeros((110,2)),'evact':[]}
    evp={e['pid'] for e in L.events}; free=[i for i in range(st.P) if i not in evp]
    for e in L.events:
        lo,hi=e['start'],min(st.T,e['end']+11); i=e['pid']
        out['r1'].append((e['cls'],r1.alert[i,lo:hi].any())); out['r1gen'].append((e['cls'],hit[i,lo:hi].any())); out['vc'].append((e['cls'],vc.alert[i,lo:hi].any()))
        out['chance'].append(np.mean([r1.alert[j,lo:hi].any() for j in free]))
        if e['cls']=='evidente':
            z=slice(e['start']+15,e['end']-10); s3=(tr['s_max'][i,z]==3)
            out['icalsup'][0]+=int(s3.sum()); out['icalsup'][1]+=int((s3&(tr['S'][i,z]<50)).sum())
        else:
            for a in range(110):
                t=e['start']+a
                if t<e['end']-10:
                    out['devage'][a]+= [1,(tr['devc_now'][i,e['vars'],t]).any()]
    return out
if __name__=='__main__':
    print('cpu',os.cpu_count())
    with Pool(max(2,os.cpu_count()//2)) as p: R=p.map(diag,range(1001,1031))
    for k in('r1','r1gen','vc'):
        x=[y for r in R for y in r[k]]
        print(k,'total',np.mean([b for _,b in x]),'evid',np.mean([b for c,b in x if c=='evidente']),'sutil',np.mean([b for c,b in x if c!='evidente']))
    print('azar R1 en pacientes SIN evento, misma ventana',np.mean([c for r in R for c in r['chance']]))
    a=sum(np.array(r['icalsup']) for r in R); print('minutos evidentes s=3 persistente silenciados',a,a[1]/a[0])
    g=sum(r['devage'] for r in R)
    for lo in range(0,100,10): print('min',lo,'frac con desviacion candidata',round(g[lo:lo+10,1].sum()/max(1,g[lo:lo+10,0].sum()),2))
