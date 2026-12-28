from variantes import *
from variantes import _orig
import vitalcore.detector as D
from vitalcore.detector import _rolling_count
from vitalcore.experiments import _inversions
from vitalcore.evaluation import bootstrap_mean_ci
BASE=(120,30); _ns=D.news_score
def ns2(var,x):
    s=_ns(var,x); x=np.asarray(x,float); m=np.broadcast_to(np.asarray(var),x.shape)==1
    s[m]=np.select([x[m]<=83,x[m]<=85,x[m]<=87],[3,2,1],0); return s
def final(prep):
    g=prep.g_valid; has=(g>=0)&~prep.absent; gi=np.clip(g,0,None); s=np.where(has,prep.v_s[gi],0)
    cand=(prep.v_s>=2)|prep.v_devc
    per=has&(_rolling_count(cand,prep.v_gstart,5)>=4)[gi]
    lon=has&(_rolling_count(cand,prep.v_gstart,10)>=9)[gi]
    dev=np.nan_to_num(np.where(has,prep.v_dev[gi],np.nan),nan=np.inf)
    ok=prep.activity&(dev[:,0]<=40)&(dev[:,2]<=8)&~per[:,1]
    s3=per&(s==3)
    a=s3[:,1]|((s3[:,0]|s3[:,2])&~ok)|(per[:,1]&(per[:,0]|per[:,2]))|(lon[:,0]&lon[:,2]&~ok)
    sc=20+10*np.where(per,s,0).max(1)+15*np.minimum(np.maximum(per.sum(1)-1,0),2)
    return SchemeOut('v2',a,np.where(a,sc,0.))
scen['oficial']={}
scen['5 eventos simultaneos']=dict(overlap_events=True)
def job(a):
    s,sn=a; scn=generate(s,sim_with(SimConfig(),**scen[sn])); st=scn.stream; o={}
    D._robust_baseline=_orig; D.news_score=_ns; p=prepare(st,det)
    L=[run_scheme(p,'R1',det),alt_r1(p,'R1+cal'),run_scheme(p,'VC',det)]
    D._robust_baseline=lagged(*BASE); p2=prepare(st,det); L.append(final(p2))
    if sn.startswith('EPOC'):
        D.news_score=ns2; p3=prepare(st,det); x=final(p3); x.name='v2+escala2'; L.append(x)
    for x in L:
        r,_=priority_ranks(x.alert,x.score); e=evaluate(scn,x,r); e['inv']=_inversions(scn,x,r); o[x.name]=e
    # deteccion de R1 solo con lecturas genuinas
    d=scn.labels.defect; m=(p.raw_s==3)&np.isin(d,(0,DEF_DELAY,DEF_DUP))&(st.t_avail<st.T); h=np.zeros((st.P,st.T),bool); h[st.pid[m],st.t_avail[m]]=1
    o['R1 solo genuinas']=evaluate(scn,SchemeOut('g',h,h*3.)); o['R1 solo genuinas']['inv']=dict(listed_minutes=1,inverted_minutes=0)
    return s,sn,o
if __name__=='__main__':
    J=[(s,'base') for s in range(2001,2061)]+[(s,n) for n in scen if n not in('base','oficial') for s in range(2001,2016)]+[(s,'oficial') for s in range(101,131)]
    J=[j for j in J if (j[1]=='base')==(sys.argv[1]=='base')]
    R={}
    with Pool(5) as p:
        for s,sn,o in p.imap_unordered(job,J,chunksize=2):
            for k,v in o.items(): R.setdefault(sn,{}).setdefault(k,{})[s]=v
    for sn in R:
        print('##',sn,len(R[sn]['VC']))
        for k,v in R[sn].items():
            if sn=='oficial' and k=='v2': continue
            L=[v[s] for s in sorted(v)]; inv=sum(x['inv']['inverted_minutes'] for x in L)/max(1,sum(x['inv']['listed_minutes'] for x in L))
            print(f'  {k:17}',summ(L),f'Inv {inv:.2f}')
    if sys.argv[1]!='base': sys.exit()
    f=lambda k:np.array([np.mean([e['detected'] for e in R['base'][k][s]['events']]) for s in sorted(R['base'][k])])
    for a,b in(('v2','R1'),('VC','R1'),('v2','VC'),('v2','R1+cal'),('VC','R1+cal')): print('dSev',a,'-',b,np.round(bootstrap_mean_ci(f(a)-f(b)),3))
