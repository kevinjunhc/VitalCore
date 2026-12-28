"""Evaluación de la v2 según docs/protocolo_v2.md.

    python -m vitalcore.v2.run calibrar      # elige y congela parámetros
    python -m vitalcore.v2.run prueba        # evaluación principal
    python -m vitalcore.v2.run robustez      # escenarios difíciles y simultáneos
    python -m vitalcore.v2.run sensibilidad  # malla del simulador y RISA
    python -m vitalcore.v2.run informe       # matriz por objetivo y figuras

Escribe en results/v2/. No toca los resultados de la v1.
"""
from __future__ import annotations

import argparse
import math
import os
from dataclasses import asdict, replace
from multiprocessing import Pool

import numpy as np

from ..config import (DEF_DELAY, DEF_DUP, DEF_NONE, DetConfig, SimConfig, det_with, load_frozen)
from ..detector import SchemeOut, prepare as prepare_v1, run_scheme
from ..evaluation import (bootstrap_mean_ci, evaluate, event_windows, median_iqr, priority_ranks, quality_metrics)
from ..experiments import _inversions, aggregate, paired_differences
from ..robustness import SENS_GRID
from ..run_all import CONF, RES, ROOT, dump, quality_aggregate, write_csv
from ..simulator import generate
from . import protocol as pr
from .audit import decide
from .detector import DetConfigV2, explain, load_config, rebase, run_r1c, run_v2, save_config

OUT = RES / "v2"
FROZEN = CONF / "frozen_params_v2.json"
NO_QUALITY = dict(valid_range=((-1e9, 1e9),) * 3, tau_ret=10 ** 9, jump_L=(1e9,) * 3)
ABLATIONS = {
    "sin línea base retardada": dict(W=30, lag=0),
    "sin regla SpO2 corroborada": dict(use_spo2_rule=False),
    "sin regla FC+FR": dict(use_hr_rr_rule=False),
    "sin contexto de actividad": dict(use_activity=False),
}


def pmap(fn, jobs):
    with Pool(int(os.environ.get("VC_WORKERS", min(8, max(1, (os.cpu_count() or 2) - 2))))) as p:
        return p.map(fn, jobs, chunksize=1)


def v1_frozen():
    return load_frozen(CONF / "frozen_params.json")


def measure(scn, out):
    rank, _ = priority_ranks(out.alert, out.score)
    ev = evaluate(scn, out, rank)
    ev["inversions"] = _inversions(scn, out, rank)
    return ev


def genuine_r1(scn, prep):
    """R1 si solo pudiera sonar con lecturas sin valor alterado (usa etiquetas)."""
    st = scn.stream
    m = (prep.raw_s == 3) & np.isin(scn.labels.defect, (DEF_NONE, DEF_DELAY, DEF_DUP)) & (st.t_avail < st.T)
    a = np.zeros((st.P, st.T), dtype=bool)
    a[st.pid[m], st.t_avail[m]] = True
    return SchemeOut("R1 genuinas", a, a * 3.0)


# --------------------------------------------------------------- calibración
def _calib_job(job):
    kind, seed = job
    scn = generate(seed, SimConfig(**(pr.SLOW if kind == "lento" else {})))
    base = prepare_v1(scn.stream, v1_frozen())
    dummy = np.zeros((scn.stream.P, scn.stream.T), dtype=np.int16)
    res = {}
    for W, lag in pr.GRID_BASE:
        d0 = DetConfigV2(W=W, lag=lag)
        prep = rebase(base, scn.stream, d0)
        for k, w in pr.GRID_KW:
            for kl, wl in pr.GRID_LONG:
                d = replace(d0, k=k, w=w, k_long=kl, w_long=wl)
                e = evaluate(scn, run_v2(prep, d), dummy)
                res[(k, w, kl, wl, W, lag)] = ([x["delay"] for x in e["events"]], e["FA"])
    for k, w in ((1, 1), (2, 3), (3, 4), (4, 5), (8, 10)):
        e = evaluate(scn, run_r1c(base, k, w), dummy)
        res[("R1c", k, w)] = ([x["delay"] for x in e["events"]], e["FA"])
    return kind, res


def calibrar():
    jobs = [(kind, s) for kind in ("estandar", "lento") for s in pr.CALIB_SEEDS]
    done = pmap(_calib_job, jobs)

    def stats(key, kind):
        delays = [d for kd, r in done if kd == kind for d in r[key][0]]
        hit = [d for d in delays if d is not None]
        return len(hit) / len(delays), float(np.mean([r[key][1] for kd, r in done if kd == kind])), median_iqr(hit)[0]
    rows, ref = [], []
    for key in done[0][1]:
        (s1, f1, d1), (s2, f2, _) = stats(key, "estandar"), stats(key, "lento")
        r = dict(Sev=s1, FA=f1, retraso=d1, Sev_lento=s2, FA_lento=f2, FA_media=(f1 + f2) / 2)
        if key[0] == "R1c":
            ref.append(dict(k=key[1], w=key[2], **r))
        else:
            rows.append(dict(zip(("k", "w", "k_long", "w_long", "W", "lag"), key), **r))
    ok = [r for r in rows if r["Sev"] >= pr.SEV_STD and r["Sev_lento"] >= pr.SEV_SLOW]
    if not ok:
        raise SystemExit("Ninguna combinación cumple la regla de calibración")
    best = min(ok, key=lambda r: (round(r["FA_media"], 6), r["retraso"]))
    write_csv(OUT / "calibracion.csv", rows)
    write_csv(OUT / "calibracion_r1c.csv", ref)
    det = DetConfigV2(**{k: best[k] for k in ("k", "w", "k_long", "w_long", "W", "lag")})
    save_config(det, FROZEN, eleccion=best, elegibles=len(ok), combinaciones=len(rows),
                semillas=[pr.CALIB_SEEDS[0], pr.CALIB_SEEDS[-1]])
    print("elegibles", len(ok), "de", len(rows), "->", best)


# -------------------------------------------------------------------- prueba
def _episode_rows(scn, out):
    win = event_windows(scn.labels, scn.stream.P, scn.stream.T)
    rows = []
    for i in range(scn.stream.P):
        m = np.nonzero(out.alert[i])[0]
        for j, t in enumerate(m):
            if j == 0 or t - m[j - 1] >= 10:
                rows.append(dict(pid=i, t=int(t), true=bool(win[i, t]),
                                 conf=explain(out.trace, i, int(t))["confianza"],
                                 rules=explain(out.trace, i, int(t))["reglas"]))
    return rows


def _test_job(seed):
    det, d1 = load_config(FROZEN), v1_frozen()
    scn = generate(seed, SimConfig())
    same = scn.fingerprint() == generate(seed, SimConfig()).fingerprint()
    p1 = prepare_v1(scn.stream, d1)
    p2 = rebase(p1, scn.stream, det)
    out2 = run_v2(p2, det)
    outs = {"R1": run_scheme(p1, "R1", d1), "R2": run_scheme(p1, "R2", d1),
            "R1c": run_r1c(p1, det.k, det.w), "R1 genuinas": genuine_r1(scn, p1),
            "V1": run_scheme(p1, "VC", d1), "V2": out2}
    for name, kw in ABLATIONS.items():
        d = replace(det, **kw)
        outs[name] = run_v2(rebase(p1, scn.stream, d) if "W" in kw else p2, d)
    pq = prepare_v1(scn.stream, det_with(d1, **NO_QUALITY))
    outs["sin control de calidad"] = run_v2(rebase(pq, scn.stream, det), det)
    res = dict(seed=seed, same=same, quality=quality_metrics(scn, p1),
               schemes={k: measure(scn, o) for k, o in outs.items()})
    # R1 por azar: ventanas de eventos aplicadas a pacientes sin evento
    evp = {e["pid"] for e in scn.labels.events}
    free = [i for i in range(scn.stream.P) if i not in evp]
    res["chance"] = {s: [float(outs[s].alert[free, e["start"]:e["end"] + 11].any(axis=1).mean())
                         for e in scn.labels.events] for s in ("R1", "V2")}
    eps = _episode_rows(scn, out2)
    ii, tt = np.nonzero(out2.alert)
    res["motives"] = (len(ii), sum(bool(explain(out2.trace, i, t)["reglas"]) and
                                   bool(explain(out2.trace, i, t)["evidencias"]) for i, t in zip(ii, tt)))
    # Auditoría: por semilla, un episodio verdadero, uno falso y un minuto sin alerta
    rng = np.random.default_rng([2026, seed])
    picks = []
    for label, pool in (("verdadero", [(e["pid"], e["t"]) for e in eps if e["true"]]),
                        ("falso", [(e["pid"], e["t"]) for e in eps if not e["true"]]),
                        ("sin alerta", np.argwhere(~out2.alert[:, 30:]) + [0, 30])):
        if len(pool):
            picks.append((label, *map(int, pool[int(rng.integers(len(pool)))])))
    st = scn.stream
    raw = {k: getattr(st, k).tolist() for k in ("pid", "var", "t_meas", "t_avail", "value", "activity")}
    q, cfg = p1.q.tolist(), asdict(det)
    res["audit"] = []
    for label, i, t in picks:
        rules, score = decide(raw, q, i, t, cfg)
        res["audit"].append(dict(seed=seed, tipo=label, pid=i, t=t,
                                 reglas_ok=list(rules) == out2.trace["rule"][:, i, t].tolist(),
                                 puntaje_ok=abs(score - float(out2.score[i, t])) < 1e-9))
    res["episodes"] = eps
    return res


def criteria(d, w):
    c = {"i_dFA": d["dFA"]["lo"] > 0, "ii_dR": d["dR"]["hi"] <= w, "iii_dSev": d["dSev"]["lo"] >= pr.MARGIN}
    return dict(c, todos=all(c.values()))


def prueba():
    det = load_config(FROZEN)
    R = pmap(_test_job, pr.TEST_SEEDS)
    agg = {s: aggregate(R, s) for s in R[0]["schemes"]}
    for a in agg.values():
        a["FA_dia"] = 24 * a["FA_mean"]
    dif = {ref: paired_differences(R, ref, vc="V2") for ref in ("R1", "R2", "R1c", "V1")}
    dif["V1 frente a R1"] = paired_differences(R, "R1", vc="V1")
    eps = [e for r in R for e in r["episodes"]]
    conf = {c: dict(verdaderos=sum(e["true"] and e["conf"] == c for e in eps),
                    falsos=sum(not e["true"] and e["conf"] == c for e in eps))
            for c in ("alta", "media", "verificar señal")}
    aud = [a for r in R for a in r["audit"]]
    dump(OUT / "prueba.json", dict(
        semillas=[pr.TEST_SEEDS[0], pr.TEST_SEEDS[-1]], reproducibles=sum(r["same"] for r in R), n=len(R),
        esquemas=agg, diferencias=dif, criterios={r: criteria(dif[r], det.w) for r in ("R1", "R2")},
        calidad=quality_aggregate(R),
        azar={s: float(np.mean([c for r in R for c in r["chance"][s]])) for s in ("R1", "V2")},
        motivos=dict(alertas=sum(r["motives"][0] for r in R), con_motivo=sum(r["motives"][1] for r in R)),
        confianza=conf,
        auditoria=dict(n=len(aud), reglas_ok=sum(a["reglas_ok"] for a in aud), puntaje_ok=sum(a["puntaje_ok"] for a in aud),
                       por_tipo={k: sum(a["tipo"] == k for a in aud) for k in ("verdadero", "falso", "sin alerta")})))
    write_csv(OUT / "auditoria.csv", aud)
    for s, a in agg.items():
        print(f"{s:28} Sev {a['Sev'][0]:.3f} sutil {a['by_class']['sutil']['Sev'][0]:.3f} FA {a['FA_mean']:.4f} "
              f"R {a['delay'][0]:.0f} Inv {a['inversion_rate']:.3f}")


# ------------------------------------------------------------------ robustez
def _robust_job(job):
    kind, key, seed = job
    det, d1 = load_config(FROZEN), v1_frozen()
    s2 = False
    if kind == "dificil":
        _, kw, s2 = pr.HARD[key]
        sim = SimConfig(**kw)
    elif kind == "simultaneos":
        n = 3 + seed % 3
        sim = SimConfig(P=key, n_evident=math.ceil(0.6 * n), n_subtle=n - math.ceil(0.6 * n), overlap_events=True)
    else:
        sim = SimConfig(**{key[0]: key[1]})
    scn = generate(seed, sim)
    p1 = prepare_v1(scn.stream, d1)
    p2 = rebase(p1, scn.stream, det, [True] * sim.P if s2 else None)
    outs = {"R1": run_scheme(p1, "R1", d1), "R1c": run_r1c(p2, det.k, det.w),
            "V1": run_scheme(p1, "VC", d1), "V2": run_v2(p2, det)}
    if kind == "simultaneos":
        outs["R2"] = run_scheme(p1, "R2", d1)
    return kind, key, dict(seed=seed, n_sim=sim.n_evident + sim.n_subtle, schemes={k: measure(scn, o) for k, o in outs.items()})


def _group(jobs):
    g = {}
    for kind, key, r in pmap(_robust_job, jobs):
        g.setdefault(key, []).append(r)
    return g


def _short(R, s):
    a = aggregate(R, s)
    return dict(Sev=a["Sev"], Sev_sutil=a["by_class"]["sutil"]["Sev"][0], FA=a["FA_mean"], retraso=a["delay"], Inv=a["inversion_rate"],
                Pos_n=float(np.mean([e["pos"] is not None and e["pos"] <= r["n_sim"] for r in R for e in r["schemes"][s]["events"]])))


def robustez():
    g = _group([("dificil", k, s) for k in pr.HARD for s in pr.HARD_SEEDS])
    out = {k: dict(etiqueta=pr.HARD[k][0], esquemas={s: _short(R, s) for s in R[0]["schemes"]},
                   dSev_R1=paired_differences(R, "R1", vc="V2")["dSev"]) for k, R in g.items()}
    dump(OUT / "dificiles.json", out)
    h = _group([("simultaneos", P, s) for P in (10, 20, 40) for s in pr.STRESS_SEEDS])
    sim = {str(P): {s: _short(R, s) for s in R[0]["schemes"]} for P, R in h.items()}
    dump(OUT / "simultaneos.json", sim)
    for k, v in out.items():
        print(k, {s: (round(x["Sev"][0], 3), round(x["FA"], 4)) for s, x in v["esquemas"].items()})
    for P, v in sim.items():
        print("P", P, {s: (round(x["Pos_n"], 3), round(x["Inv"], 3)) for s, x in v.items()})


# -------------------------------------------------------------- sensibilidad
def sensibilidad():
    base = SimConfig()
    keys = [("P", base.P)] + [(p, v) for p, _, vals in SENS_GRID for v in vals if getattr(base, p) != v]
    g = _group([("sens", k, s) for k in keys for s in pr.SENS_SEEDS])
    rows = []
    for k, R in g.items():
        d = paired_differences(R, "R1", vc="V2")
        rows.append(dict(param="base" if k[0] == "P" else k[0], valor=k[1], Sev=aggregate(R, "V2")["Sev"][0],
                         FA=aggregate(R, "V2")["FA_mean"], dFA_lo=d["dFA"]["lo"], dSev=d["dSev"]["mean"],
                         dSev_lo=d["dSev"]["lo"], dSev_hi=d["dSev"]["hi"], dR_hi=d["dR"]["hi"]))
        print({a: (round(b, 3) if isinstance(b, float) else b) for a, b in rows[-1].items()})
    write_csv(OUT / "sensibilidad.csv", rows)
    dump(OUT / "risa.json", risa())


def risa():
    from ..risa import INTERVAL, _episodes, _stream_for, load
    det, d1 = load_config(FROZEN), v1_frozen()
    dq = det_with(d1, expected_interval=INTERVAL, jump_lookback=3 * INTERVAL)
    enc, by, act = load(ROOT / "data")
    n = {s: [0, 0] for s in ("R1", "R1c", "V1", "V2")}
    hours = 0.0
    conf = {}
    for e, info in sorted(enc.items()):
        if not by[e]:
            continue
        st, _ = _stream_for(info, by[e], act.get(info["pid"], []))
        p1 = prepare_v1(st, dq)
        p2 = rebase(p1, st, det)
        o2 = run_v2(p2, det)
        for s, o in (("R1", run_scheme(p1, "R1", dq)), ("R1c", run_r1c(p1, det.k, det.w)),
                     ("V1", run_scheme(p1, "VC", dq)), ("V2", o2)):
            k = _episodes(o.alert[0], 3 * INTERVAL)
            n[s][0] += k
            n[s][1] += k > 0
        m = np.nonzero(o2.alert[0])[0]
        for j, t in enumerate(m):
            if j == 0 or t - m[j - 1] >= 3 * INTERVAL:
                for r in explain(o2.trace, 0, int(t))["reglas"]:
                    conf[r] = conf.get(r, 0) + 1
        hours += st.T / 60
    out = dict(paciente_horas=hours, reglas_v2=conf, esquemas={s: dict(episodios=a, pacientes=b, por_paciente_dia=24 * a / hours) for s, (a, b) in n.items()})
    print("RISA", out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etapa", choices=("calibrar", "prueba", "robustez", "sensibilidad", "informe", "todo"))
    et = ap.parse_args(argv).etapa
    OUT.mkdir(parents=True, exist_ok=True)

    def informe():
        from .report import build
        build(OUT, FROZEN)
    steps = dict(calibrar=calibrar, prueba=prueba, robustez=robustez, sensibilidad=sensibilidad, informe=informe)
    for name in (steps if et == "todo" else (et,)):
        steps[name]()


if __name__ == "__main__":
    main()
