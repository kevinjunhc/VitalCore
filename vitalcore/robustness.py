"""Escenarios de estrés de priorización (T5) y análisis de sensibilidad (T6).

Ninguno recalibra: usan los parámetros congelados y semillas propias.
"""
from __future__ import annotations

import math

import numpy as np

from .config import SimConfig, SCHEMES, STRESS_SEEDS, SENS_SEEDS, sim_with
from .experiments import run_scenario, aggregate, paired_differences


def stress(det, P_values=(10, 20, 40), seeds=STRESS_SEEDS, schemes=SCHEMES):
    """Eventos simultáneos: 3 a 5 eventos que se solapan en la misma ventana."""
    out = {}
    for P in P_values:
        results = []
        for s in seeds:
            n_ev = 3 + (s % 3)                     # 3, 4 o 5 eventos
            n_evid = math.ceil(0.6 * n_ev)
            sim = SimConfig(P=P, n_evident=n_evid, n_subtle=n_ev - n_evid,
                            overlap_events=True)
            r, (scn, _, outs) = run_scenario(s, sim, det, schemes)
            # Pos <= número de eventos simultáneos (todos los pacientes con evento primero)
            for name in schemes:
                for e in r["schemes"][name]["events"]:
                    e["n_sim"] = n_ev
            results.append(r)
        agg = {}
        for name in schemes:
            a = aggregate(results, name)
            evs = [e for r in results for e in r["schemes"][name]["events"]]
            a["pos_le_nsim"] = sum(1 for e in evs if e["pos"] is not None and
                                   e["pos"] <= e["n_sim"]) / len(evs)
            a["pos_values"] = [e["pos"] for e in evs]
            agg[name] = a
        out[P] = dict(n_scenarios=len(seeds), n_events=sum(len(r["schemes"]["VC"]["events"]) for r in results),
                      schemes=agg)
    return out


SENS_GRID = [
    ("noise_scale", "Amplitud del ruido", (0.5, 1.0, 2.0)),
    ("phi", "Coeficiente AR(1) φ", (0.6, 0.8, 0.9)),
    ("loss_rate", "Pérdidas de señal por paciente", (0.0, 1.5, 3.0)),
    ("act_recall", "Precisión del indicador de actividad", (0.7, 0.9, 1.0)),
    ("subtle_scale", "Magnitud de eventos sutiles", (0.75, 1.0, 1.25)),
]


def sensitivity(det, seeds=SENS_SEEDS, n_boot=10000):
    base = SimConfig()
    rows = []
    cache = {}
    for param, label, values in SENS_GRID:
        for val in values:
            sim = sim_with(base, **{param: val})
            key = repr(sim)
            if key not in cache:
                results = [run_scenario(s, sim, det, ("R1", "R2", "VC"))[0] for s in seeds]
                cache[key] = results
            results = cache[key]
            a_vc = aggregate(results, "VC")
            a_r1 = aggregate(results, "R1")
            d = paired_differences(results, "R1", n_boot=n_boot)
            rows.append(dict(param=param, label=label, value=val,
                             is_base=(getattr(base, param) == val),
                             Sev_VC=a_vc["Sev"][0], Sev_R1=a_r1["Sev"][0],
                             FA_VC=a_vc["FA_mean"], FA_R1=a_r1["FA_mean"],
                             R_VC=a_vc["delay"][0], R_R1=a_r1["delay"][0],
                             Sev_VC_subtle=a_vc["by_class"]["sutil"]["Sev"][0],
                             dFA=d["dFA"], dSev=d["dSev"], dR=d["dR"]))
    return rows
