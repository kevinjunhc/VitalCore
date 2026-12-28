"""Ejecución de esquemas sobre conjuntos de semillas y agregación de métricas."""
from __future__ import annotations

import numpy as np

from .config import SimConfig, DetConfig, SCHEMES, VARS
from .simulator import generate
from .detector import prepare, run_scheme
from .evaluation import (evaluate, priority_ranks, first_alert_coherence,
                         quality_metrics, wilson, median_iqr, bootstrap_mean_ci,
                         wilcoxon_p, motives_at)


def run_scenario(seed: int, sim: SimConfig, det: DetConfig, schemes=SCHEMES,
                 with_quality: bool = False, with_trace: bool = False):
    """Genera un escenario, ejecuta los esquemas y devuelve métricas por esquema."""
    scn = generate(seed, sim)
    prep = prepare(scn.stream, det)
    res = {"seed": seed, "P": sim.P, "T_h": sim.T_hours, "schemes": {}}
    if with_quality:
        res["quality"] = quality_metrics(scn, prep)
    outs = {}
    for name in schemes:
        keep = with_trace and name == "VC"
        out = run_scheme(prep, name, det, keep_trace=keep)
        rank, _ = priority_ranks(out.alert, out.score, det.active_window)
        ev = evaluate(scn, out, rank)
        ev["inversions"] = _inversions(scn, out, rank)
        if keep:
            ev["coherence"] = first_alert_coherence(scn, out, ev["events"])
            n_alert = int(out.alert.sum())
            ii, tt = np.nonzero(out.alert)
            with_mot = sum(1 for i, t in zip(ii, tt) if motives_at(out.trace, i, t))
            ev["C_mot"] = dict(alerts=n_alert, with_motive=with_mot)
            # VC restringido a alertas atribuibles a una variable afectada
            ev["events_restricted"] = evaluate(
                scn, out, rank, restrict_alert_v=out.trace["per"])["events"]
        if name == "R1":
            ev["events_restricted"] = evaluate(
                scn, out, rank, restrict_alert_v=prep.r1_hit_v)["events"]
        res["schemes"][name] = ev
        outs[name] = (out, rank)
    return res, (scn, prep, outs)


def _inversions(scn, out, rank):
    """Minutos-evento en que el paciente con evento está en la lista por debajo
    de un paciente sin evento activo en ese minuto."""
    P, T = rank.shape
    from .config import TOL_MIN
    ev_active = np.zeros((P, T), dtype=bool)
    for e in scn.labels.events:
        ev_active[e["pid"], e["start"]:min(T, e["end"] + TOL_MIN + 1)] = True
    listed_min = inv_min = 0
    for e in scn.labels.events:
        i = e["pid"]
        for t in range(e["start"], min(T, e["end"] + TOL_MIN + 1)):
            r = rank[i, t]
            if r == 0:
                continue
            listed_min += 1
            above = (rank[:, t] > 0) & (rank[:, t] < r) & ~ev_active[:, t]
            if above.any():
                inv_min += 1
    return dict(listed_minutes=listed_min, inverted_minutes=inv_min)


def aggregate(results: list, scheme: str) -> dict:
    """Agrega un esquema sobre escenarios."""
    evs = [e for r in results for e in r["schemes"][scheme]["events"]]
    n = len(evs)
    k = sum(e["detected"] for e in evs)
    sev = wilson(k, n)
    fa = [r["schemes"][scheme]["FA"] for r in results]
    delays = [e["delay"] for e in evs if e["detected"]]
    pos = [e["pos"] for e in evs]
    pos_ok = [p for p in pos if p is not None]
    by_cls = {}
    for cls in ("evidente", "sutil"):
        sub = [e for e in evs if e["cls"] == cls]
        kk = sum(e["detected"] for e in sub)
        by_cls[cls] = dict(n=len(sub), detected=kk, Sev=wilson(kk, len(sub)))
    inv = [r["schemes"][scheme]["inversions"] for r in results]
    lm = sum(x["listed_minutes"] for x in inv)
    im = sum(x["inverted_minutes"] for x in inv)
    out = dict(scheme=scheme, n_events=n, detected=k, Sev=sev,
               FA_mean=float(np.mean(fa)), FA_per_scenario=fa,
               delay=median_iqr(delays), n_delays=len(delays),
               pos_median=float(np.median(pos_ok)) if pos_ok else None,
               pos_le3=sum(1 for p in pos_ok if p <= 3) / n if n else None,
               by_class=by_cls,
               inversion_rate=(im / lm) if lm else None,
               listed_minutes=lm, inverted_minutes=im)
    if "events_restricted" in results[0]["schemes"][scheme]:
        er = [e for r in results for e in r["schemes"][scheme]["events_restricted"]]
        kr = sum(e["detected"] for e in er)
        out["Sev_restricted"] = wilson(kr, len(er))
        out["detected_restricted"] = kr
    return out


def per_scenario_metrics(results: list, scheme: str):
    sev, fa, rmed = [], [], []
    for r in results:
        ev = r["schemes"][scheme]["events"]
        sev.append(sum(e["detected"] for e in ev) / len(ev))
        fa.append(r["schemes"][scheme]["FA"])
        d = [e["delay"] for e in ev if e["detected"]]
        rmed.append(float(np.median(d)) if d else np.nan)
    return np.array(sev), np.array(fa), np.array(rmed)


def paired_differences(results: list, ref: str, vc: str = "VC", n_boot=10000, seed=12345):
    s_vc, f_vc, r_vc = per_scenario_metrics(results, vc)
    s_rf, f_rf, r_rf = per_scenario_metrics(results, ref)
    dFA = f_rf - f_vc
    dSev = s_vc - s_rf
    dR = r_vc - r_rf
    out = {}
    for name, x in (("dFA", dFA), ("dSev", dSev), ("dR", dR)):
        m, lo, hi = bootstrap_mean_ci(x, n_boot=n_boot, seed=seed)
        out[name] = dict(mean=m, lo=lo, hi=hi, p_wilcoxon=wilcoxon_p(x),
                         n=int(np.sum(~np.isnan(x))), per_scenario=[None if np.isnan(v) else float(v) for v in x])
    return out


def calibrate(seeds, sim: SimConfig, det: DetConfig, grid_kw, grid_smin):
    """Explora (k, w, S_min) con el esquema VC sobre las semillas de desarrollo."""
    from .config import det_with
    preps = []
    for s in seeds:
        scn = generate(s, sim)
        preps.append((scn, prepare(scn.stream, det)))
    rows = []
    for (k, w) in grid_kw:
        for smin in grid_smin:
            d = det_with(det, k=k, w=w, S_min=smin)
            evs, fas = [], []
            for scn, prep in preps:
                out = run_scheme(prep, "VC", d)
                rank, _ = priority_ranks(out.alert, out.score, d.active_window)
                ev = evaluate(scn, out, rank)
                evs += ev["events"]
                fas.append(ev["FA"])
            k_det = sum(e["detected"] for e in evs)
            delays = [e["delay"] for e in evs if e["detected"]]
            rows.append(dict(k=k, w=w, S_min=smin, Sev=k_det / len(evs),
                             detected=k_det, n_events=len(evs),
                             FA=float(np.mean(fas)),
                             delay_median=float(np.median(delays)) if delays else None))
    eligible = [r for r in rows if r["Sev"] >= 0.9]
    if eligible:
        best = min(eligible, key=lambda r: (round(r["FA"], 6), r["delay_median"]))
    else:
        best = max(rows, key=lambda r: r["Sev"])
    return rows, best
