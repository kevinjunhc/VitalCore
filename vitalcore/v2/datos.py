"""Fase de datos: señales reales abiertas y temperatura/presión de RISA.

    python -m vitalcore.v2.datos reales   # descarga (una vez) y analiza MIMIC-III
    python -m vitalcore.v2.datos risa     # temperatura y presión de RISA
    python -m vitalcore.v2.datos informe  # docs/resultados_datos.md

Protocolo fijado antes de ejecutar: docs/protocolo_datos.md. El detector no cambia.
"""
from __future__ import annotations

import argparse
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from ..config import Q_DOUBTFUL, Q_INVALID, Q_VALID
from ..detector import news_score, prepare as prepare_v1, run_scheme
from ..risa import _episodes, _read_csv, _ts
from ..run_all import ROOT, dump
from ..simulator import Stream
from .detector import explain, load_config, rebase, run_r1c, run_v2
from .run import FROZEN, OUT, v1_frozen

URL = "https://physionet.org/files/mimic3wdb/1.0/"
CACHE = ROOT / "data" / "externos" / "mimic3wdb"      # no se versiona
STEP, N_REC, MIN_H, MAX_H, MAX_BYTES, MIN_COVER, GAP = 397, 40, 8, 24, 4_000_000, 0.5, 3
NAMES = {"HR": 0, "SpO2": 1, "%SpO2": 1, "RESP": 2, "RR": 2}


def _get(rel: str) -> bytes:
    f = CACHE / rel
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL + rel, timeout=60) as r:
            f.write_bytes(r.read())
    return f.read_bytes()


def parse_header(text: str) -> dict:
    """Encabezado WFDB de un solo segmento en formato 16."""
    ls = [x for x in text.splitlines() if x.strip() and not x.startswith("#")]
    h = ls[0].split()
    if "/" in h[0]:
        raise ValueError("registro multisegmento")
    n, fs, length = int(h[1]), float(h[2].split("/")[0].split("(")[0]), int(h[3])
    sig = []
    for x in ls[1:n + 1]:
        f = x.split(None, 8)
        m = re.match(r"([-\d.eE+]+)(?:\((-?\d+)\))?", f[2])
        zero = int(f[4]) if len(f) > 4 else 0
        sig.append(dict(file=f[0], fmt=f[1], gain=float(m[1]) or 200.0,
                        base=int(m[2]) if m[2] else zero, name=f[8].strip() if len(f) > 8 else ""))
    return dict(n=n, fs=fs, length=length, sig=sig)


def channels(h: dict):
    """Columna de FC, SpO2 y FR, o None si falta alguna."""
    col = {}
    for j, s in enumerate(h["sig"]):
        v = NAMES.get(s["name"])
        if v is not None:
            col.setdefault(v, j)
    return [col[v] for v in range(3)] if len(col) == 3 else None


def per_minute(raw: bytes, h: dict, cols) -> np.ndarray:
    """(3, minutos): último valor de cada minuto; NaN si no hay lectura."""
    a = np.frombuffer(raw[:len(raw) // (2 * h["n"]) * 2 * h["n"]], dtype="<i2").reshape(-1, h["n"])
    a = a[:int(MAX_H * 3600 * h["fs"]) + 1]
    minute = np.floor(np.arange(len(a)) / h["fs"] / 60 + 1e-6).astype(int)
    T = min(int(minute[-1]) + 1, MAX_H * 60)
    x = np.full((3, T), np.nan)
    for v, c in enumerate(cols):
        s = h["sig"][c]
        val = np.rint((a[:, c].astype(float) - s["base"]) / s["gain"])
        ok = (a[:, c] != -32768) & (val > 0) & (minute < T)
        x[v, minute[ok]] = val[ok]                    # el último del minuto prevalece
    return x


def to_stream(x: np.ndarray) -> Stream:
    t, v = np.nonzero(~np.isnan(x.T))
    n = len(t)
    return Stream(P=1, T=x.shape[1], pid=np.zeros(n, dtype=np.int16), var=v.astype(np.int8),
                  t_meas=t.astype(np.int32), t_avail=t.astype(np.int32), value=x[v, t],
                  activity=np.zeros((1, x.shape[1]), dtype=np.uint8))


def select():
    adults = {l.strip().strip("/") for l in _get("RECORDS-adults").decode().splitlines()}
    nums = [l.strip() for l in _get("RECORDS-numerics").decode().splitlines()]
    nums = [r for r in nums if r.rsplit("/", 1)[0] in adults]
    # Paso fijo; al agotar la lista se repite desplazado un lugar
    order = [r for off in range(STEP) for r in nums[off::STEP]]

    def head(r):
        try:
            h = parse_header(_get(r + ".hea").decode("latin1"))
        except (ValueError, IndexError, TypeError, OSError) as e:
            return r, None, type(e).__name__
        if channels(h) is None:
            return r, None, "faltan variables"
        if any(s["fmt"] != "16" for s in h["sig"]):
            return r, None, "formato"
        if h["length"] / h["fs"] / 3600 < MIN_H:
            return r, None, "menos de 8 h"
        if h["length"] * h["n"] * 2 > MAX_BYTES:
            return r, None, "tamaño"
        return r, h, None
    chosen, why, seen = [], {}, 0
    for i in range(0, 1200, 24):
        with ThreadPoolExecutor(6) as ex:
            for r, h, w in ex.map(head, order[i:i + 24]):
                if len(chosen) == N_REC:
                    break
                seen += 1
                if h:
                    chosen.append((r, h))
                else:
                    why[w] = why.get(w, 0) + 1
        if len(chosen) == N_REC:
            break
    return chosen, dict(adultos=len(nums), revisados=seen, descartados=why)


def reales():
    det, d1 = load_config(FROZEN), v1_frozen()
    chosen, sel = select()
    with ThreadPoolExecutor(6) as ex:
        raws = list(ex.map(lambda c: _get(c[0].rsplit("/", 1)[0] + "/" + c[1]["sig"][0]["file"]), chosen))
    S = ("R1", "R1c", "R2", "V1", "V2")
    ep = {s: [] for s in S}
    q = {"valida": 0, "dudosa": 0, "invalida": 0}
    hours, used, low, rules, conf, absent, base_spo2 = [], [], [], {}, {}, 0, []
    for (r, h), raw in zip(chosen, raws):
        x = per_minute(raw, h, channels(h))
        if (~np.isnan(x)).mean(axis=1).min() < MIN_COVER:
            low.append(r)
            continue
        st = to_stream(x)
        p1 = prepare_v1(st, d1)
        p2 = rebase(p1, st, det)
        o2 = run_v2(p2, det)
        outs = dict(R1=run_scheme(p1, "R1", d1), R2=run_scheme(p1, "R2", d1), V1=run_scheme(p1, "VC", d1),
                    R1c=run_r1c(p1, det.k, det.w), V2=o2)
        used.append(r)
        hours.append(st.T / 60)
        base_spo2.append(float(np.nanmedian(x[1])))
        for s in S:
            ep[s].append(_episodes(outs[s].alert[0], GAP))
        for c, k in ((Q_VALID, "valida"), (Q_DOUBTFUL, "dudosa"), (Q_INVALID, "invalida")):
            q[k] += int((p1.q == c).sum())
        absent += int(p1.absent[0].any(axis=0).sum())
        m = np.nonzero(o2.alert[0])[0]
        for j, t in enumerate(m):
            if j == 0 or t - m[j - 1] >= GAP:
                e = explain(o2.trace, 0, int(t))
                conf[e["confianza"]] = conf.get(e["confianza"], 0) + 1
                for k in e["reglas"]:
                    rules[k] = rules.get(k, 0) + 1
    H = np.array(hours)
    rate = {s: 24 * np.array(ep[s]) / H for s in S}
    rng = np.random.default_rng(20261227)
    B = rng.integers(0, len(H), (10000, len(H)))
    d = (24 * (np.array(ep["R1"]) - np.array(ep["V2"]))[B].sum(1) / H[B].sum(1))
    res = dict(
        fuente="MIMIC-III Waveform Database v1.0, PhysioNet (UCI, adultos, desidentificados)",
        seleccion=dict(sel, elegidos=len(chosen), excluidos_por_cobertura=low, usados=used),
        paciente_horas=float(H.sum()), calidad=q, horas_sin_informacion=absent / 60,
        spo2_mediana=dict(min=min(base_spo2), max=max(base_spo2), hasta_92=int(sum(b <= 92 for b in base_spo2))),
        reglas_v2=rules, confianza_v2=conf,
        esquemas={s: dict(episodios=int(sum(ep[s])), registros_con_alerta=int(sum(e > 0 for e in ep[s])),
                          por_paciente_dia=float(24 * sum(ep[s]) / H.sum()),
                          mediana_por_dia=float(np.median(rate[s]))) for s in S},
        R1_menos_V2_por_dia=dict(media=float(24 * (sum(ep["R1"]) - sum(ep["V2"])) / H.sum()),
                                 lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5))))
    dump(OUT / "reales.json", res)
    print({k: v for k, v in res.items() if k != "seleccion"}, {k: v for k, v in res["seleccion"].items() if k != "usados"})


def temp_score(x):
    x = np.round(np.asarray(x, float), 1)
    return np.select([x <= 35.0, x <= 36.0, x <= 38.0, x <= 39.0], [3, 1, 0, 1], 2)


def sbp_score(x):
    x = np.rint(np.asarray(x, float))
    return np.select([x <= 90, x <= 100, x <= 110, x <= 219], [3, 2, 1, 0], 3)


def risa_extendido(max_age=60, care="HOSPITAL_OBSERVATION"):
    """Compara 3 y 5 variables en cada medición de presión (protocolo B)."""
    data = ROOT / "data"
    enc = {r["encounter_id"] for r in _read_csv(data / "01_master" / "encounters.csv") if r["encounter_type"] == care}
    code = {"HR": 0, "SpO2": 1, "RR": 2, "TEMP": 3, "SBP": 4}
    obs = {}
    for r in _read_csv(data / "03_monitoring" / "vital_signs.csv"):
        if r["encounter_id"] in enc and r["variable_code"] in code and r["quality_flag"] == "OK" and r["value"]:
            obs.setdefault(r["encounter_id"], [[] for _ in range(5)])[code[r["variable_code"]]].append(
                (_ts(r["timestamp"]), float(r["value"])))
    n = both = only5 = only3 = 0
    pts = dict(temp3=0, temp_pos=0, sbp3=0, sbp_pos=0)
    pat3, pat5, seen = set(), set(), 0
    for e, vs in obs.items():
        if any(not v for v in vs):
            continue
        seen += 1
        arr = []
        for v in vs:
            v.sort(key=lambda a: a[0])
            arr.append((np.array([a[0] for a in v]), np.array([a[1] for a in v])))
        t = arr[4][0]
        ok, sc = np.ones(len(t), bool), np.zeros((5, len(t)), int)
        for j, (tv, xv) in enumerate(arr):
            i = np.searchsorted(tv, t, side="right") - 1
            age = (t - tv[np.clip(i, 0, None)]) / np.timedelta64(1, "m")
            ok &= (i >= 0) & (age <= max_age)
            x = xv[np.clip(i, 0, None)]
            sc[j] = news_score(j, np.rint(x)) if j < 3 else temp_score(x) if j == 3 else sbp_score(x)
        sc = sc[:, ok]
        a3 = (sc[:3].sum(0) >= 5) | (sc[:3] == 3).any(0)
        a5 = (sc.sum(0) >= 5) | (sc == 3).any(0)
        n += sc.shape[1]
        both += int((a3 & a5).sum()); only5 += int((a5 & ~a3).sum()); only3 += int((a3 & ~a5).sum())
        pts["temp3"] += int((sc[3] == 3).sum()); pts["temp_pos"] += int((sc[3] > 0).sum())
        pts["sbp3"] += int((sc[4] == 3).sum()); pts["sbp_pos"] += int((sc[4] > 0).sum())
        if a3.any(): pat3.add(e)
        if a5.any(): pat5.add(e)
    res = dict(atenciones=seen, momentos=n, criterio="total >= 5 o alguna variable con 3 puntos",
               con_3_variables=both + only3, con_5_variables=both + only5, solo_con_5=only5,
               atenciones_con_3=len(pat3), atenciones_con_5=len(pat5), puntos=pts)
    dump(OUT / "risa_extendido.json", res)
    print(res)


def informe():
    """docs/resultados_datos.md a partir de results/v2/."""
    import json
    R = json.load(open(OUT / "reales.json", encoding="utf-8"))
    X = json.load(open(OUT / "risa_extendido.json", encoding="utf-8"))
    P = json.load(open(OUT / "prueba.json", encoding="utf-8"))

    def f(x, d=1):
        return f"{x:.{d}f}".replace(".", ",")
    q, n = R["calidad"], sum(R["calidad"].values())
    lab = dict(R1="R1", R1c="R1 con calidad y persistencia", R2="R2", V1="VitalCore v1", V2="VitalCore v2")
    d, E, sel = R["R1_menos_V2_por_dia"], R["esquemas"], R["seleccion"]
    L = ["# Resultados de la fase de datos", "",
         "Generado por `python -m vitalcore.v2.datos informe`. Protocolo: `docs/protocolo_datos.md`.", "",
         "## A. Señales reales abiertas (MIMIC-III, UCI, adultos)", "",
         f"{len(sel['usados'])} registros, {f(R['paciente_horas'], 0)} paciente-horas. "
         f"Se eligieron {sel['elegidos']} y se excluyeron {len(sel['excluidos_por_cobertura'])} por poca cobertura.",
         "Sin etiquetas: es **carga de alertas**, no aciertos ni falsas alertas.", "",
         "| Esquema | Episodios | Registros con alerta | Por paciente-día | Mediana por día |", "|---|---|---|---|---|"]
    L += [f"| {lab[s]} | {E[s]['episodios']} | {E[s]['registros_con_alerta']} | {f(E[s]['por_paciente_dia'])} | "
          f"{f(E[s]['mediana_por_dia'])} |" for s in lab]
    L += ["", f"R1 menos v2: {f(d['media'])} alertas por paciente-día (IC 95 % {f(d['lo'])}; {f(d['hi'])}), "
          f"{f(100 * (1 - E['V2']['por_paciente_dia'] / E['R1']['por_paciente_dia']), 0)} % menos.",
          f"Lecturas: {f(100 * q['valida'] / n)} % válidas, {f(100 * q['dudosa'] / n)} % dudosas, "
          f"{f(100 * q['invalida'] / n, 2)} % inválidas. Horas con alguna variable ausente: {f(R['horas_sin_informacion'])}.",
          f"Reglas que iniciaron episodios de la v2: {', '.join(f'{k} {v}' for k, v in R['reglas_v2'].items())}.", "",
          f"**Lectura honesta.** La v2 alerta {f(E['V2']['por_paciente_dia'])} veces por paciente-día; en la simulación, "
          f"{f(24 * P['esquemas']['V2']['FA_mean'], 2)} falsas. La cifra simulada **no se traslada** a pacientes reales de UCI: "
          "están graves, muchos viven con valores de 3 puntos y hacen falta límites por paciente, silencio tras atender y etiquetas clínicas.",
          "", "## B. Temperatura y presión de RISA (sintético)", "",
          f"{X['momentos']} momentos evaluables en {X['atenciones']} atenciones. Criterio: {X['criterio'].replace('>=', '≥')}.", "",
          "| Variables | Momentos | Atenciones |", "|---|---|---|",
          f"| FC, SpO2, FR | {X['con_3_variables']} | {X['atenciones_con_3']} |",
          f"| Más temperatura y presión | {X['con_5_variables']} | {X['atenciones_con_5']} |", "",
          f"{X['solo_con_5']} momentos solo se ven con cinco variables; {X['puntos']['sbp3']} tienen presión sistólica de 3 puntos "
          f"y {X['puntos']['temp3']} temperatura de 3 puntos.",
          "Conclusión: con FC, SpO2 y FR, R1 y R2 son referencias parciales. Agregar la presión es la primera ampliación recomendada.", "",
          "## C. Artefactos largos", "", "Sin resolver: limitación declarada y trabajo futuro (ver el protocolo)."]
    (ROOT / "docs" / "resultados_datos.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etapa", choices=("reales", "risa", "informe"))
    {"reales": reales, "risa": risa_extendido, "informe": informe}[ap.parse_args().etapa]()
