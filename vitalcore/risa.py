"""Verificación externa con el conjunto sintético RISA (HealthSignal LATAM).

RISA Data V1.0 es un conjunto *sintético* publicado por los organizadores del
hackathon en el que el equipo desarrolló el prototipo previo. No contiene
pacientes reales ni etiquetas de eventos disponibles para los participantes
(su Gold Standard es oculto). Por eso aquí no se mide sensibilidad: se mide la
*carga de alertas* y el comportamiento del control de calidad sobre series
generadas por terceros, que no comparten los supuestos del simulador de VitalCore.

Adaptación (sin recalibrar): los parámetros expresados en lecturas (W, k, w)
se conservan; los expresados en minutos se escalan al intervalo nominal de RISA
(20 min): ausencia > 3 intervalos, salto respecto a una válida de hace <= 3
intervalos, episodio = alertas separadas por < 3 intervalos.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from .config import DetConfig, det_with, SCHEMES, Q_VALID, Q_DOUBTFUL, Q_INVALID
from .simulator import Stream
from .detector import prepare, run_scheme
from .quality import declarations

VAR_MAP = {"HR": 0, "SpO2": 1, "RR": 2}
INTERVAL = 20


def _read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        yield from csv.DictReader(fh)


def _ts(s):
    return np.datetime64(s.replace(" ", "T")[:19])


def load(data_dir: Path, care="HOSPITAL_OBSERVATION"):
    enc = {}
    for r in _read_csv(data_dir / "01_master" / "encounters.csv"):
        if r["encounter_type"] == care:
            enc[r["encounter_id"]] = dict(pid=r["patient_id"], start=_ts(r["start_datetime"]),
                                          end=_ts(r["end_datetime"]))
    by_enc = {e: [] for e in enc}
    for r in _read_csv(data_dir / "03_monitoring" / "vital_signs.csv"):
        e = r["encounter_id"]
        if e in by_enc and r["variable_code"] in VAR_MAP:
            try:
                val = float(r["value"])
            except ValueError:
                val = float("nan")
            by_enc[e].append((r["timestamp"], VAR_MAP[r["variable_code"]], val,
                              r["quality_flag"], r["source_system"]))
    act = {}
    for r in _read_csv(data_dir / "04_context" / "patient_context.csv"):
        if r["context_type"] == "PHYSICAL_ACTIVITY" and r["context_value"] in ("MODERATE", "HIGH"):
            act.setdefault(r["patient_id"], []).append((_ts(r["start_datetime"]), _ts(r["end_datetime"])))
    return enc, by_enc, act


def _stream_for(info, rows, acts):
    t0 = info["start"]
    T = int((info["end"] - t0) / np.timedelta64(1, "m")) + 1
    tm = np.array([int((_ts(r[0]) - t0) / np.timedelta64(1, "m")) for r in rows])
    keep = (tm >= 0) & (tm < T)
    rows = [r for r, k in zip(rows, keep) if k]
    tm = tm[keep]
    var = np.array([r[1] for r in rows], dtype=np.int8)
    val = np.rint(np.array([r[2] for r in rows]))          # el monitor muestra enteros
    val = np.where(np.isnan(val), -1.0, val)
    flags = np.array([r[3] for r in rows])
    src = np.array([r[4] for r in rows])
    order = np.lexsort((src == "MONITOR_RETRANSMIT", var, tm))
    a = np.zeros((1, T), dtype=np.uint8)
    for (s, e) in acts:
        si = max(0, int((s - t0) / np.timedelta64(1, "m")))
        ei = min(T, int((e - t0) / np.timedelta64(1, "m")))
        if ei > si:
            a[0, si:ei] = 1
    st = Stream(P=1, T=T, pid=np.zeros(len(order), dtype=np.int16), var=var[order],
                t_meas=tm[order].astype(np.int32), t_avail=tm[order].astype(np.int32),
                value=val[order], activity=a)
    return st, flags[order]


def _episodes(alert_row, gap):
    m = np.nonzero(alert_row)[0]
    if not len(m):
        return 0
    return int(1 + np.sum(np.diff(m) >= gap))


def run_risa(det: DetConfig, data_dir: Path, res_dir: Path, schemes=("R1", "R2", "+Calidad", "VC")):
    det_r = det_with(det, expected_interval=INTERVAL, jump_lookback=3 * INTERVAL)
    gap = 3 * INTERVAL
    enc, by_enc, act = load(data_dir)
    tot = {s: dict(episodes=0, patients_with_alert=0, alert_minutes=0) for s in schemes}
    per_pat = {s: [] for s in schemes}
    hours = 0.0
    q_count = {"valida": 0, "dudosa": 0, "invalida": 0}
    flag_vs_q = {}
    n_decl = decl_min = 0
    n_read = 0
    act_min = 0
    overlap_vc_r1 = [0, 0]
    for e, info in sorted(enc.items()):
        rows = by_enc[e]
        if not rows:
            continue
        st, flags = _stream_for(info, rows, act.get(info["pid"], []))
        prep = prepare(st, det_r)
        h = st.T / 60.0
        hours += h
        n_read += len(st)
        act_min += int(st.activity.sum())
        for code, name in ((Q_VALID, "valida"), (Q_DOUBTFUL, "dudosa"), (Q_INVALID, "invalida")):
            q_count[name] += int((prep.q == code).sum())
        for f in np.unique(flags):
            d = flag_vs_q.setdefault(str(f), {"n": 0, "no_valida": 0})
            m = flags == f
            d["n"] += int(m.sum())
            d["no_valida"] += int((prep.q[m] != Q_VALID).sum())
        dl = declarations(prep.absent)
        n_decl += len(dl)
        decl_min += sum(b - a for _, a, b in dl)
        outs = {}
        for s in schemes:
            out = run_scheme(prep, s, det_r)
            outs[s] = out.alert[0]
            ep = _episodes(out.alert[0], gap)
            tot[s]["episodes"] += ep
            tot[s]["patients_with_alert"] += int(ep > 0)
            tot[s]["alert_minutes"] += int(out.alert.sum())
            per_pat[s].append(ep / h)
        # ¿cuántos episodios de VC coinciden con alguna alerta de R1 (±1 intervalo)?
        vc_m = np.nonzero(outs["VC"])[0]
        if len(vc_m):
            starts = [vc_m[0]] + [vc_m[j] for j in range(1, len(vc_m)) if vc_m[j] - vc_m[j - 1] >= gap]
            r1 = outs["R1"]
            for t in starts:
                overlap_vc_r1[1] += 1
                overlap_vc_r1[0] += int(r1[max(0, t - INTERVAL):t + INTERVAL + 1].any())
    n_pat = len(per_pat["VC"])
    summary = dict(
        source="RISA Data V1.0 (sintético, HealthSignal LATAM)",
        care_setting="HOSPITAL_OBSERVATION", patients=n_pat,
        patient_hours=hours, readings=n_read, nominal_interval_min=INTERVAL,
        activity_hours=act_min / 60.0,
        det_adaptation=dict(expected_interval=INTERVAL, jump_lookback=3 * INTERVAL,
                            episode_gap=gap, W=det.W, k=det.k, w=det.w, S_min=det.S_min),
        quality_states=q_count, risa_flag_vs_vitalcore=flag_vs_q,
        technical_declarations=dict(n=n_decl, hours=decl_min / 60.0),
        schemes={s: dict(episodes=tot[s]["episodes"],
                         episodes_per_patient_hour=tot[s]["episodes"] / hours,
                         episodes_per_patient_day=24 * tot[s]["episodes"] / hours,
                         patients_with_alert=tot[s]["patients_with_alert"],
                         median_per_patient_hour=float(np.median(per_pat[s])))
                 for s in schemes},
        vc_episodes_with_r1_alert=dict(n=overlap_vc_r1[1], with_r1=overlap_vc_r1[0]))
    with open(res_dir / "risa.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
    return summary
