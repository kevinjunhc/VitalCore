import sys,json
ROOT=str(__import__('pathlib').Path(__file__).resolve().parents[2]); sys.path.insert(0,ROOT); sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from vitalcore.config import *
from vitalcore.simulator import generate
from vitalcore.detector import *
from vitalcore.detector import _rolling_count
from vitalcore.evaluation import evaluate, priority_ranks, median_iqr
det=load_frozen(ROOT+'/config/frozen_params.json')
def alt_r1(prep,mode):
    g=prep.g_valid; has=(g>=0)&~prep.absent; gi=np.clip(g,0,None)
    s3=(prep.v_s==3)
    if mode=='R1+cal': a=(has&s3[gi]).any(1)
    if mode=='R1+cal+4/5': a=(has&(_rolling_count(s3,prep.v_gstart,5)>=4)[gi]).any(1)
    return SchemeOut(mode,a,a*3.)
def summ(rows):
    ev=[e for r in rows for e in r['events']]
    f=lambda c:[e['detected'] for e in ev if c in('*',e['cls'])]
    d=median_iqr([e['delay'] for e in ev if e['detected']])
    return f"Sev {np.mean(f('*')):.3f} evid {np.mean(f('evidente') or [np.nan]):.3f} sutil {np.mean(f('sutil') or [np.nan]):.3f} FA {np.mean([r['FA'] for r in rows]):.4f} R {d[0]:.0f} ({d[1]:.0f}-{d[2]:.0f})"
scen={
 'base':{}, 
 'rampa lenta 60 (ev 180-240)':dict(ramp_min=60,ev_dur=(180,240)),
 'rampa lenta 120 (ev 300-360)':dict(ramp_min=120,ev_dur=(300,360)),
 'inicio brusco 1 min':dict(ramp_min=1),
 'EPOC SpO2 basal 88-92':dict(base_lo=(55.,88.,13.),base_hi=(85.,92.,19.),evident_spo2=(78.,83.)),
 'FC basal 90-110':dict(base_lo=(90.,96.,13.),base_hi=(110.,99.,19.)),
 'mala calidad x5':dict(p_noisy=.02,p_delay=.05,artifact_rate=15.),
 'artefactos largos 5-12':dict(artifact_dur=(5,12)),
 'actividad x3':dict(act_rate=6.),
}
if __name__=='__main__':
    seeds=range(1001,1031)
    for n,kw in scen.items():
        sim=sim_with(SimConfig(),**kw); R={}
        for s in seeds:
            scn=generate(s,sim); prep=prepare(scn.stream,det)
            outs=[run_scheme(prep,x,det) for x in('R1','R2','VC')]
            outs+=[alt_r1(prep,'R1+cal'),alt_r1(prep,'R1+cal+4/5')]
            for o in outs: R.setdefault(o.name,[]).append(evaluate(scn,o))
        print('##',n)
        for k,v in R.items(): print(f'  {k:12}',summ(v),flush=True)
