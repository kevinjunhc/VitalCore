"""Exporta escenarios y resultados a JSON para el módulo de visualización.

    python -m vitalcore.export_dashboard

El tablero (dashboard/) solo lee estos archivos: no interviene en la detección
ni en la evaluación. Las etiquetas del escenario se exportan aparte (`labels`)
y el tablero solo las muestra si se activa el "modo evaluador".
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np

from .config import SimConfig, VARS, VAR_LABEL, load_frozen, Q_VALID, SCHEMES
from .simulator import generate
from .detector import prepare, run_scheme, motives_at, primary_var
from .evaluation import priority_ranks

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dashboard" / "public" / "data"


def _runs(mask_row):
    """[[inicio, fin)] de los tramos True."""
    d = np.diff(np.concatenate([[0], mask_row.astype(np.int8), [0]]))
    return [[int(a), int(b)] for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0])]


def export_scenario(seed, sim, det, sid, title, description):
    scn = generate(seed, sim)
    st = scn.stream
    prep = prepare(st, det)
    P, T = st.P, st.T
    # serie por minuto de medición (primera copia), con su estado de calidad y llegada
    val = np.full((P, 3, T), np.nan)
    qst = np.full((P, 3, T), -1, dtype=np.int8)
    late = np.zeros((P, 3, T), dtype=np.int16)
    for j in range(len(st) - 1, -1, -1):          # de atrás hacia adelante: queda la primera copia
        i, v, t = st.pid[j], st.var[j], st.t_meas[j]
        val[i, v, t] = st.value[j]
        qst[i, v, t] = prep.q[j]
        late[i, v, t] = st.t_avail[j] - t
    patients = []
    for i in range(P):
        patients.append(dict(
            pid=i, bed=f"Cama {i + 1:02d}",
            series={VAR_LABEL[VARS[v]]: [None if math.isnan(x) else int(x) for x in val[i, v]]
                    for v in range(3)},
            quality={VAR_LABEL[VARS[v]]: qst[i, v].tolist() for v in range(3)},
            delay={VAR_LABEL[VARS[v]]: {str(t): int(late[i, v, t]) for t in np.nonzero(late[i, v] > 0)[0]}
                   for v in range(3)},
            activity=_runs(prep.activity[i]),
            absent=_runs(prep.absent[i].any(axis=0)),
        ))
    schemes = {}
    for name in ("R1", "R2", "VC"):
        out = run_scheme(prep, name, det, keep_trace=(name == "VC"))
        rank, actS = priority_ranks(out.alert, out.score, det.active_window)
        entry = dict(alerts=[_runs(out.alert[i]) for i in range(P)],
                     rank=rank.tolist(),
                     score=[[round(float(x), 1) for x in actS[i]] for i in range(P)],
                     n_alert_minutes=int(out.alert.sum()))
        if name == "VC":
            tr = out.trace
            details = {}
            for i in range(P):
                for t in np.nonzero(out.alert[i])[0]:
                    pv = primary_var(tr, i, t)
                    g = prep.g_valid[i, pv, t]
                    details[f"{i}:{t}"] = dict(
                        S=float(tr["S"][i, t]), s_max=int(tr["s_max"][i, t]),
                        I_per=int(tr["I_per"][i, t]), c=int(tr["c"][i, t]),
                        I_act=int(tr["I_act"][i, t]), I_cal=int(tr["I_cal"][i, t]),
                        primary=VAR_LABEL[VARS[pv]], value=float(prep.v_x[g]),
                        per={VAR_LABEL[VARS[v]]: f"{int(tr['cnt'][i, v, t])}/{det.w}"
                             for v in range(3) if tr["has"][i, v, t]},
                        corroborating=[VAR_LABEL[VARS[v]] for v in range(3)
                                       if tr["per"][i, v, t] and v != pv],
                        z={VAR_LABEL[VARS[v]]: (None if not np.isfinite(tr_z := prep.v_z[prep.g_valid[i, v, t]])
                                                else round(float(tr_z), 1))
                           for v in range(3) if tr["has"][i, v, t]},
                        s={VAR_LABEL[VARS[v]]: int(tr["s_now"][i, v, t]) for v in range(3) if tr["has"][i, v, t]},
                        motives=motives_at(tr, i, t))
            entry["details"] = details
        schemes[name] = entry
    labels = dict(events=[dict(e, vars=[VAR_LABEL[VARS[v]] for v in e["vars"]],
                               deltas={VAR_LABEL[VARS[int(k)]]: round(d, 1) for k, d in e["deltas"].items()})
                          for e in scn.labels.events],
                  losses=[list(map(int, x)) for x in scn.labels.losses],
                  artifacts=[[int(a), VAR_LABEL[VARS[b]], int(c), int(d)] for a, b, c, d in scn.labels.artifacts])
    doc = dict(id=sid, title=title, description=description, seed=seed, P=P, T=T,
               det=dict(k=det.k, w=det.w, S_min=det.S_min, W=det.W),
               patients=patients, schemes=schemes, labels=labels)
    (OUT / "escenarios").mkdir(parents=True, exist_ok=True)
    with open(OUT / "escenarios" / f"{sid}.json", "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return dict(id=sid, title=title, description=description, seed=seed, P=P, T=T)


def main():
    det = load_frozen(ROOT / "config" / "frozen_params.json")
    OUT.mkdir(parents=True, exist_ok=True)
    index = [
        export_scenario(101, SimConfig(), det, "prueba-101",
                        "Escenario de prueba (semilla 101)",
                        "20 pacientes, 12 h, 5 eventos no simultáneos (3 evidentes y 2 sutiles)."),
        export_scenario(205, SimConfig(n_evident=3, n_subtle=1, overlap_events=True), det,
                        "estres-205", "Escenario de estrés (semilla 205)",
                        "20 pacientes, 12 h, 4 eventos simultáneos: pone a prueba el orden de la lista."),
        export_scenario(102, SimConfig(), det, "prueba-102",
                        "Escenario de prueba (semilla 102)",
                        "Segundo escenario del conjunto de prueba."),
    ]
    with open(OUT / "escenarios" / "index.json", "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    # resultados del pipeline
    rdir = OUT / "resultados"
    rdir.mkdir(parents=True, exist_ok=True)
    for name in ("esquemas.json", "calidad.json", "diferencias.json", "criterios.json",
                 "oe4.json", "estres.json", "sensibilidad.json", "risa.json",
                 "auditoria_oe4_resumen.json", "reproducibilidad.json", "manifest.json"):
        src = ROOT / "results" / name
        if src.exists():
            shutil.copyfile(src, rdir / name)
    src = ROOT / "results" / "calibracion.csv"
    if src.exists():
        import csv
        with open(src, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        with open(rdir / "calibracion.json", "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
    shutil.copyfile(ROOT / "config" / "frozen_params.json", rdir / "frozen_params.json")
    print(f"Exportado a {OUT}")


if __name__ == "__main__":
    main()
