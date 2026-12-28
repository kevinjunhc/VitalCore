"""Auditoría de alertas de VC (OE4, tarea T4).

1. Muestra estratificada con semilla fija: ~25 alertas verdaderas y ~25 falsas
   (primer minuto de cada episodio de alerta) de las semillas de prueba.
2. Exporta la traza completa de cada alerta: lecturas de la ventana, estados de
   calidad, s_v, mediana/MAD, z, candidatos, I_per, c, I_act, I_cal, S, motivos.
3. Recalcula S y la decisión *desde la traza* con una implementación
   independiente (Python puro, sin numpy) y verifica la consistencia de motivos.
"""
from __future__ import annotations

import csv
import json
import statistics

import numpy as np

from .config import VARS, VAR_LABEL, TOL_MIN, EPISODE_GAP, Q_NAMES
from .detector import motives_at, primary_var
from .evaluation import event_windows


# ---------------------------------------------------------------------------
# Re-implementación independiente para el recálculo
# ---------------------------------------------------------------------------
def _news_py(v: int, x: float) -> int:
    if v == 0:
        for lim, sc in ((40, 3), (50, 1), (90, 0), (110, 1), (130, 2)):
            if x <= lim:
                return sc
        return 3
    if v == 1:
        for lim, sc in ((91, 3), (93, 2), (95, 1)):
            if x <= lim:
                return sc
        return 0
    for lim, sc in ((8, 3), (11, 1), (20, 0), (24, 2)):
        if x <= lim:
            return sc
    return 3


def _devc_py(v, x, hist, det):
    if len(hist) < det.W_min:
        return False, None, None, None
    m = statistics.median(hist)
    mad = statistics.median([abs(h - m) for h in hist])
    dev = abs(x - m)
    if mad == 0:
        z = float("inf") if dev > 0 else 0.0
    else:
        z = 0.6745 * (x - m) / mad
    return (abs(z) > det.z_c and dev > det.delta[v]), m, mad, z


def recompute(trace: dict, det) -> dict:
    """Recalcula I_per, c, I_act, I_cal, s_max y S solo con la traza exportada."""
    per, s_now, devc_now, dev_now = {}, {}, {}, {}
    for vt in trace["vars"]:
        v = vt["v"]
        if not vt["available"]:
            per[v] = False
            continue
        cands = []
        for rd in vt["window"]:
            s = _news_py(v, rd["x"])
            dc, *_ = _devc_py(v, rd["x"], rd["history"], det)
            cands.append(s >= det.s_c or dc)
        per[v] = sum(cands) >= det.k
        cur = vt["window"][-1]
        s_now[v] = _news_py(v, cur["x"])
        dc, m, mad, z = _devc_py(v, cur["x"], cur["history"], det)
        devc_now[v] = dc
        dev_now[v] = abs(cur["x"] - m) if m is not None else float("inf")
    pset = [v for v in per if per[v]]
    I_per = len(pset) > 0
    s_max = max([s_now[v] for v in pset], default=0)
    c = max(len(pset) - 1, 0)
    hr_rr = [v for v in pset if v in (0, 2)]
    I_act = bool(trace["activity"]) and len(hr_rr) > 0 and 1 not in pset and \
        all(dev_now[v] <= det.M[v] for v in hr_rr)
    I_cal = any(trace["vars"][v]["doubtful_in_last_w_received"] for v in pset)
    w1, w2, w3, w4, w5 = det.weights
    S = w1 * s_max + w2 * I_per + w3 * min(c, 2) - w4 * I_act - w5 * I_cal
    return dict(per=[v for v in pset], I_per=I_per, s_max=s_max, c=c, I_act=I_act,
                I_cal=I_cal, S=S, alert=bool(I_per and S >= det.S_min),
                thr=any(s_now[v] >= det.s_c for v in pset),
                dev=any(devc_now[v] for v in pset))


# ---------------------------------------------------------------------------
# Extracción de la traza desde el motor
# ---------------------------------------------------------------------------
def extract_trace(scn, prep, out, i, t, det) -> dict:
    tr = out.trace
    st = scn.stream
    vars_tr = []
    for v in range(3):
        g = int(prep.g_valid[i, v, t])
        available = bool(tr["has"][i, v, t])
        window = []
        if g >= 0 and available:
            gs = int(prep.v_gstart[g])
            for j in range(max(gs, g - det.w + 1), g + 1):
                hist = prep.v_x[max(gs, j - det.W):j].tolist()
                window.append(dict(t_meas=int(prep.v_tm[j]), x=float(prep.v_x[j]),
                                   s=int(prep.v_s[j]),
                                   z=None if not np.isfinite(prep.v_z[j]) else float(prep.v_z[j]),
                                   m=None if np.isnan(prep.v_m[j]) else float(prep.v_m[j]),
                                   devc=bool(prep.v_devc[j]), history=hist))
        # últimas w lecturas recibidas (válidas o dudosas) y su estado
        m = (st.pid == i) & (st.var == v) & (st.t_avail <= t) & (prep.q != 2)
        idx = np.nonzero(m)[0][-det.w:]
        recv = [dict(t_meas=int(st.t_meas[j]), t_avail=int(st.t_avail[j]),
                     x=float(st.value[j]), estado=Q_NAMES[int(prep.q[j])]) for j in idx]
        vars_tr.append(dict(v=v, var=VAR_LABEL[VARS[v]], available=available,
                            window=window, last_received=recv,
                            doubtful_in_last_w_received=any(r["estado"] == "dudosa" for r in recv),
                            per=bool(tr["per"][i, v, t]), cand_count=int(tr["cnt"][i, v, t])))
    return dict(vars=vars_tr, activity=int(prep.activity[i, t]),
                engine=dict(I_per=bool(tr["I_per"][i, t]), s_max=float(tr["s_max"][i, t]),
                            c=int(tr["c"][i, t]), I_act=bool(tr["I_act"][i, t]),
                            I_cal=bool(tr["I_cal"][i, t]), S=float(tr["S"][i, t]),
                            alert=bool(out.alert[i, t])),
                motives=motives_at(tr, i, t),
                primary=VAR_LABEL[VARS[primary_var(tr, i, t)]])


def alert_units(scn, out):
    """Primer minuto de cada episodio de alerta, clasificado verdadero/falso."""
    P, T = out.alert.shape
    win = event_windows(scn.labels, P, T)
    units = []
    for i in range(P):
        mins = np.nonzero(out.alert[i])[0]
        if not len(mins):
            continue
        starts = [mins[0]] + [mins[j] for j in range(1, len(mins)) if mins[j] - mins[j - 1] >= EPISODE_GAP]
        for t in starts:
            ev = next((e for e in scn.labels.events if e["pid"] == i and
                       e["start"] <= t <= e["end"] + TOL_MIN), None)
            units.append(dict(pid=int(i), t=int(t), true=bool(win[i, t]),
                              event=ev["id"] if ev else None,
                              event_cls=ev["cls"] if ev else None))
    return units


def run_audit(seeds, sim, det, n_true=25, n_false=25, sample_seed=2026):
    from .simulator import generate
    from .detector import prepare, run_scheme
    pool = []
    cache = {}
    for s in seeds:
        scn = generate(s, sim)
        prep = prepare(scn.stream, det)
        out = run_scheme(prep, "VC", det, keep_trace=True)
        cache[s] = (scn, prep, out)
        for u in alert_units(scn, out):
            u["seed"] = s
            pool.append(u)
    causes = _false_alert_causes(pool, cache)
    rng = np.random.default_rng(sample_seed)
    trues = [u for u in pool if u["true"]]
    falses = [u for u in pool if not u["true"]]
    pick_t = rng.choice(len(trues), size=min(n_true, len(trues)), replace=False)
    pick_f = rng.choice(len(falses), size=min(n_false, len(falses)), replace=False)
    sample = [trues[j] for j in sorted(pick_t)] + [falses[j] for j in sorted(pick_f)]
    rows, traces = [], []
    n_ok_S = n_ok_alert = n_ok_mot = 0
    issues = []
    for k, u in enumerate(sample, 1):
        scn, prep, out = cache[u["seed"]]
        trc = extract_trace(scn, prep, out, u["pid"], u["t"], det)
        rc = recompute(trc, det)
        eng = trc["engine"]
        ok_S = abs(rc["S"] - eng["S"]) < 1e-9
        ok_alert = rc["alert"] == eng["alert"] == True
        mot = set(trc["motives"])
        ok_mot = (("persistencia" in mot) == rc["I_per"] and
                  ("corroboracion" in mot) == (rc["c"] >= 1) and
                  ("actividad" in mot) == rc["I_act"] and
                  ("calidad" in mot) == rc["I_cal"] and
                  ("umbral" in mot) == rc["thr"] and
                  ("desviacion" in mot) == rc["dev"])
        n_ok_S += ok_S
        n_ok_alert += ok_alert
        n_ok_mot += ok_mot
        if not (ok_S and ok_alert and ok_mot):
            issues.append(dict(n=k, seed=u["seed"], pid=u["pid"], t=u["t"],
                               engine=eng, recomputed=rc, motives=trc["motives"]))
        aid = f"A{k:02d}"
        traces.append(dict(id=aid, **u, trace=trc, recomputed=rc,
                           check=dict(S=ok_S, alert=ok_alert, motives=ok_mot)))
        vals = {f"x_{vt['var']}": (vt["window"][-1]["x"] if vt["window"] else None)
                for vt in trc["vars"]}
        sv = {f"s_{vt['var']}": (vt["window"][-1]["s"] if vt["window"] else None)
              for vt in trc["vars"]}
        zv = {f"z_{vt['var']}": (round(vt["window"][-1]["z"], 2) if vt["window"] and vt["window"][-1]["z"] is not None else None)
              for vt in trc["vars"]}
        pv = {f"per_{vt['var']}": f"{vt['cand_count']}/{det.w}" for vt in trc["vars"]}
        rows.append(dict(id=aid, semilla=u["seed"], paciente=u["pid"], minuto=u["t"],
                         tipo="verdadera" if u["true"] else "falsa",
                         evento=u["event"] or "", clase_evento=u["event_cls"] or "",
                         variable_principal=trc["primary"], **vals, **sv, **zv, **pv,
                         a_t=trc["activity"], I_per=int(eng["I_per"]), c=eng["c"],
                         I_act=int(eng["I_act"]), I_cal=int(eng["I_cal"]),
                         s_max=int(eng["s_max"]), S_motor=eng["S"], S_recalculado=rc["S"],
                         motivos="|".join(trc["motives"]),
                         recalculo_S_ok=int(ok_S), decision_ok=int(ok_alert),
                         motivos_ok=int(ok_mot)))
    n = len(sample)
    summary = dict(pool_true=len(trues), pool_false=len(falses), n_sample=n,
                   n_true=len(pick_t), n_false=len(pick_f), sample_seed=sample_seed,
                   recompute_S_ok=n_ok_S, decision_ok=n_ok_alert, motives_ok=n_ok_mot,
                   all_ok=(n_ok_S == n_ok_alert == n_ok_mot == n), issues=issues,
                   false_alert_profile=_profile([r for r in rows if r["tipo"] == "falsa"]),
                   true_alert_profile=_profile([r for r in rows if r["tipo"] == "verdadera"]),
                   false_alert_causes_all=causes)
    return rows, traces, summary


def _false_alert_causes(pool, cache):
    """Causa de cada episodio de falsa alerta de VC (lado del evaluador: usa etiquetas)."""
    from collections import Counter
    c = Counter()
    for u in pool:
        if u["true"]:
            continue
        scn, prep, _ = cache[u["seed"]]
        i, t = u["pid"], u["t"]
        lab = scn.labels
        ep = [e for e in lab.activity_episodes if e[0] == i and e[1] <= t < e[2] + 6]
        if ep:
            if not any(e[3] for e in ep):
                c["actividad no reconocida por el indicador"] += 1
            elif prep.activity[i, t]:
                c["actividad reconocida en curso"] += 1
            else:
                c["minutos tras apagarse el indicador (recuperación)"] += 1
        elif any(a[0] == i and a[2] - 2 <= t <= a[3] + 5 for a in lab.artifacts):
            c["artefacto de movimiento"] += 1
        else:
            c["otra"] += 1
    return dict(c.most_common())


def _profile(rows):
    from collections import Counter
    c = Counter(r["motivos"] for r in rows)
    pv = Counter(r["variable_principal"] for r in rows)
    return dict(motive_sets=dict(c.most_common()), primary=dict(pv.most_common()))


def write_outputs(rows, traces, summary, results_dir, docs_dir):
    with open(results_dir / "auditoria_oe4.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    with open(results_dir / "auditoria_oe4_trazas.json", "w", encoding="utf-8") as fh:
        json.dump(traces, fh, ensure_ascii=False, indent=1)
    with open(results_dir / "auditoria_oe4_resumen.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    with open(docs_dir / "plantilla_revision_oe4.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["id", "semilla", "paciente", "minuto", "tipo", "variable_principal",
                     "motivos", "S", "revisor", "lecturas_respaldan_alerta (S/N)",
                     "motivo_coherente_con_lecturas (S/N)",
                     "falsa_alerta_explicable (actividad/artefacto/ruido/otro)",
                     "comentario"])
        for r in rows:
            wr.writerow([r["id"], r["semilla"], r["paciente"], r["minuto"], r["tipo"],
                         r["variable_principal"], r["motivos"], r["S_motor"],
                         "", "", "", "", ""])
