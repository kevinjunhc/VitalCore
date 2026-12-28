"""Pipeline reproducible de VitalCore.

    python -m vitalcore.run_all --dev 1-10 --test 101-130

1. Reproducibilidad (OE1): cada semilla se genera dos veces y se comparan hashes.
2. Calibración de (k, w, S_min) con las semillas de desarrollo y congelado en
   config/frozen_params.json.
3. Evaluación única sobre las semillas de prueba: R1, R2, variantes y VC.
4. Calidad (OE2), métricas de OE3-OE5, diferencias pareadas, criterios.
5. Auditoría de OE4 (T4), estrés de priorización (T5), sensibilidad (T6).
6. Tablas LaTeX y JSON/CSV en results/.

Las salidas no llevan marcas de tiempo: dos ejecuciones dan archivos idénticos.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy

from .config import (SimConfig, DetConfig, SCHEMES, SCHEME_LABEL, CALIB_KW,
                     CALIB_SMIN, det_with, load_frozen)
from .simulator import generate
from .experiments import (run_scenario, aggregate, paired_differences, calibrate)
from .evaluation import wilson
from . import report, audit, robustness

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
CONF = ROOT / "config"
DOCS = ROOT / "docs"


def _parse_range(s: str):
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return tuple(out)


def _default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o))


def _clean(o):
    """Convierte NaN en None para que el JSON sea estándar."""
    if isinstance(o, float) and np.isnan(o):
        return None
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.floating):
        return None if np.isnan(o) else float(o)
    return o


def dump(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(_clean(obj), fh, ensure_ascii=False, indent=1, default=_default)


def write_csv(path: Path, rows: list):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)


def code_hash() -> str:
    h = hashlib.sha256()
    for p in sorted((ROOT / "vitalcore").glob("*.py")):
        h.update(p.name.encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
def step_reproducibility(seeds, sim):
    rows = []
    fps = {}
    for s in seeds:
        a = generate(s, sim).fingerprint()
        b = generate(s, sim).fingerprint()
        rows.append(dict(seed=s, run1=a[:16], run2=b[:16], identical=a == b))
        fps[s] = a
    distinct = len(set(fps.values())) == len(fps)
    n_id = sum(r["identical"] for r in rows)
    return dict(N_sem=len(rows), N_id=n_id, R=n_id / len(rows),
                distinct_seeds_distinct_series=distinct, seeds=rows)


def quality_aggregate(results):
    keys = ("invalida", "duplicada", "retrasada", "ruidosa", "artefacto")
    q = {k: dict(injected=0, detected=0) for k in keys}
    clean_n = clean_f = n_read = 0
    loss = dict(injected=0, covered=0, declarations=0, false_declarations=0,
                minutes_after_grace=0, minutes_covered=0)
    for r in results:
        qm = r["quality"]
        for k in keys:
            q[k]["injected"] += qm[k]["injected"]
            q[k]["detected"] += qm[k]["detected"]
        clean_n += qm["clean"]["n"]
        clean_f += qm["clean"]["flagged"]
        n_read += qm["n_readings"]
        for k in loss:
            loss[k] += qm["perdida"][k]
    for k in keys:
        q[k]["S_cal"] = wilson(q[k]["detected"], q[k]["injected"])
    loss["S_cal"] = wilson(loss["covered"], loss["injected"])
    q["perdida"] = loss
    q["FP_cal"] = dict(flagged=clean_f, clean=clean_n, rate=wilson(clean_f, clean_n))
    q["readings_total"] = n_read
    q["readings_per_scenario"] = n_read / len(results)
    q["clean_fraction"] = clean_n / n_read
    return q


def criteria(diffs, det):
    out = {}
    for ref in ("R1", "R2"):
        d = diffs[ref]
        out[ref] = {
            "i_dFA_excluye_0": d["dFA"]["lo"] > 0,
            "ii_dR_sup_le_w": d["dR"]["hi"] <= det.w * 1.0,
            "iii_dSev_inf_ge_-0.10": d["dSev"]["lo"] >= -0.10,
        }
        out[ref]["todos"] = all(out[ref].values())
    return out


def oe4_summary(results, agg):
    coh = [c for r in results for c in r["schemes"]["VC"]["coherence"]]
    cm = [r["schemes"]["VC"]["C_mot"] for r in results]
    a_tot = sum(c["alerts"] for c in cm)
    a_mot = sum(c["with_motive"] for c in cm)
    by_cls = {}
    for cls in ("evidente", "sutil"):
        sub = [c for c in coh if c["cls"] == cls]
        by_cls[cls] = dict(n=len(sub), coherent=sum(c["coherent"] for c in sub))
    return dict(C_mot=dict(A_mot=a_mot, A_tot=a_tot, value=a_mot / a_tot if a_tot else None),
                coherence=dict(n=len(coh), coherent=sum(c["coherent"] for c in coh),
                               rate=wilson(sum(c["coherent"] for c in coh), len(coh)),
                               var_ok=sum(c["var_ok"] for c in coh),
                               cls_ok=sum(c["cls_ok"] for c in coh), by_class=by_cls),
                Pos={s: dict(median=agg[s]["pos_median"], le3=agg[s]["pos_le3"])
                     for s in SCHEMES})


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dev", default="1-10")
    ap.add_argument("--test", default="101-130")
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--skip-audit", action="store_true")
    ap.add_argument("--skip-stress", action="store_true")
    ap.add_argument("--skip-sens", action="store_true")
    ap.add_argument("--skip-risa", action="store_true", help="omitir la verificación externa con datos RISA")
    args = ap.parse_args(argv)
    t0 = time.time()
    dev, test = _parse_range(args.dev), _parse_range(args.test)
    sim = SimConfig()
    det0 = DetConfig()
    RES.mkdir(exist_ok=True)
    CONF.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)

    manifest = dict(code_hash=code_hash(), python=platform.python_version(),
                    numpy=np.__version__, scipy=scipy.__version__,
                    dev_seeds=list(dev), test_seeds=list(test), n_boot=args.n_boot,
                    sim_config=asdict(sim))

    log("[1/7] Reproducibilidad (OE1)")
    rep = step_reproducibility(test, sim)
    rep_dev = step_reproducibility(dev, sim)
    dump(RES / "reproducibilidad.json", dict(test=rep, dev=rep_dev))
    log(f"      R = {rep['N_id']}/{rep['N_sem']}")

    log("[2/7] Calibración con semillas de desarrollo")
    rows, best = calibrate(dev, sim, det0, CALIB_KW, CALIB_SMIN)
    write_csv(RES / "calibracion.csv", rows)
    det = det_with(det0, k=best["k"], w=best["w"], S_min=best["S_min"])
    frozen = dict(det_config=det.to_json(), calibration_choice=best,
                  rule="menor FA entre combinaciones con Sev >= 0,9; desempate por menor retraso mediano",
                  grid=dict(kw=CALIB_KW, S_min=CALIB_SMIN), dev_seeds=list(dev),
                  code_hash=manifest["code_hash"])
    dump(CONF / "frozen_params.json", frozen)
    det = load_frozen(CONF / "frozen_params.json")   # la prueba lee lo congelado
    n_ok = sum(r["Sev"] >= 0.9 for r in rows)
    log(f"      {n_ok}/24 con Sev>=0,9 -> k={det.k}, w={det.w}, S_min={det.S_min:g}")

    log("[3/7] Evaluación sobre semillas de prueba (una sola vez)")
    results = [run_scenario(s, sim, det, SCHEMES, with_quality=True, with_trace=True)[0]
               for s in test]
    dump(RES / "prueba_por_escenario.json", results)
    agg = {s: aggregate(results, s) for s in SCHEMES}
    dump(RES / "esquemas.json", agg)
    write_csv(RES / "esquemas.csv", [dict(
        esquema=SCHEME_LABEL[s], Sev=a["Sev"][0], Sev_lo=a["Sev"][1], Sev_hi=a["Sev"][2],
        detectados=a["detected"], eventos=a["n_events"], FA=a["FA_mean"],
        R_mediana=a["delay"][0], R_q1=a["delay"][1], R_q3=a["delay"][2],
        Pos_mediana=a["pos_median"], Pos_le3=a["pos_le3"],
        evidentes=f"{a['by_class']['evidente']['detected']}/{a['by_class']['evidente']['n']}",
        sutiles=f"{a['by_class']['sutil']['detected']}/{a['by_class']['sutil']['n']}")
        for s, a in agg.items()])

    qagg = quality_aggregate(results)
    dump(RES / "calidad.json", qagg)
    diffs = {ref: paired_differences(results, ref, n_boot=args.n_boot) for ref in ("R1", "R2")}
    dump(RES / "diferencias.json", diffs)
    crit = criteria(diffs, det)
    dump(RES / "criterios.json", crit)
    oe4 = oe4_summary(results, agg)
    oe4["Sev_restricted"] = {s: dict(value=agg[s]["Sev_restricted"], detected=agg[s]["detected_restricted"])
                             for s in ("R1", "VC")}
    dump(RES / "oe4.json", oe4)
    (RES / "tab_calidad.tex").write_text(report.tab_calidad(qagg), encoding="utf-8")
    (RES / "tab_esquemas.tex").write_text(report.tab_esquemas(agg), encoding="utf-8")
    (RES / "tab_diferencias.tex").write_text(report.tab_diferencias(diffs), encoding="utf-8")
    log(f"      VC: Sev={agg['VC']['Sev'][0]:.3f} FA={agg['VC']['FA_mean']:.3f} | "
        f"R1: Sev={agg['R1']['Sev'][0]:.3f} FA={agg['R1']['FA_mean']:.3f}")
    log(f"      criterios: R1={crit['R1']} R2={crit['R2']}")

    if not args.skip_audit:
        log("[4/7] Auditoría OE4")
        rows_a, traces, summ = audit.run_audit(test, sim, det)
        audit.write_outputs(rows_a, traces, summ, RES, DOCS)
        log(f"      recálculo S {summ['recompute_S_ok']}/{summ['n_sample']}, "
            f"motivos {summ['motives_ok']}/{summ['n_sample']}")

    if not args.skip_stress:
        log("[5/7] Estrés de priorización (semillas 201-230)")
        st = robustness.stress(det)
        dump(RES / "estres.json", st)
        (RES / "tab_estres.tex").write_text(report.tab_estres(st), encoding="utf-8")

    if not args.skip_sens:
        log("[6/7] Sensibilidad a parámetros del simulador (semillas 301-330)")
        sens = robustness.sensitivity(det, n_boot=args.n_boot)
        dump(RES / "sensibilidad.json", sens)
        write_csv(RES / "sensibilidad.csv", [dict(
            parametro=r["param"], valor=r["value"], Sev_VC=r["Sev_VC"], Sev_R1=r["Sev_R1"],
            FA_VC=r["FA_VC"], FA_R1=r["FA_R1"], dFA=r["dFA"]["mean"], dFA_lo=r["dFA"]["lo"],
            dFA_hi=r["dFA"]["hi"], dSev=r["dSev"]["mean"], dSev_lo=r["dSev"]["lo"],
            dSev_hi=r["dSev"]["hi"], dR=r["dR"]["mean"], dR_lo=r["dR"]["lo"], dR_hi=r["dR"]["hi"])
            for r in sens])
        (RES / "tab_sensibilidad.tex").write_text(report.tab_sensibilidad(sens), encoding="utf-8")
        from .figures import fig_sensibilidad
        fig_sensibilidad(sens, RES / "fig_sensibilidad.pdf")

    if not args.skip_risa and (ROOT / "data" / "03_monitoring" / "vital_signs.csv").exists():
        log("[7/7] Verificación externa con datos RISA")
        from .risa import run_risa
        rs = run_risa(det, ROOT / "data", RES)
        (RES / "tab_risa.tex").write_text(report.tab_risa(rs), encoding="utf-8")

    dump(RES / "manifest.json", dict(manifest, det_config=det.to_json()))
    # copia de las tablas junto al artículo (carpeta portable del entregable)
    tex_dir = ROOT / "entregables" / "2do_entregable" / "tablas"
    if tex_dir.parent.exists():
        tex_dir.mkdir(exist_ok=True)
        for f in RES.glob("tab_*.tex"):
            (tex_dir / f.name).write_bytes(f.read_bytes())
    log(f"Listo en {time.time() - t0:.0f} s. Resultados en {RES}")


if __name__ == "__main__":
    main()
