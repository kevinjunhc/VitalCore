"""Detección fisiológica (OE3) y esquemas de comparación (Secciones III-D y III-F).

Flujo por escenario:
  1. `prepare()` aplica el control de calidad y calcula, por lectura válida,
     el puntaje NEWS2 s_v, la línea base robusta (mediana/MAD de las W lecturas
     válidas previas) y la desviación candidata. Todo es causal.
  2. `run_scheme()` combina esas evidencias minuto a minuto según el esquema
     (R1, R2, variantes acumuladas o VC) y devuelve alertas, puntaje y traza.

El detector solo recibe el `Stream` (lecturas + indicador de actividad); nunca
las etiquetas del escenario.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .config import DetConfig, HR, SPO2, RR, Q_VALID, Q_DOUBTFUL
from . import quality


# ----------------------------------------------------------------------------
# Puntaje de umbral NEWS2 (Tabla II)
# ----------------------------------------------------------------------------
def news_score(var: np.ndarray | int, x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    var = np.broadcast_to(np.asarray(var), x.shape)
    s = np.zeros(x.shape, dtype=np.int8)
    # FC
    m = var == HR
    xh = x[m]
    s[m] = np.select([xh <= 40, xh <= 50, xh <= 90, xh <= 110, xh <= 130],
                     [3, 1, 0, 1, 2], 3)
    # SpO2 (escala 1)
    m = var == SPO2
    xs = x[m]
    s[m] = np.select([xs <= 91, xs <= 93, xs <= 95], [3, 2, 1], 0)
    # FR
    m = var == RR
    xr = x[m]
    s[m] = np.select([xr <= 8, xr <= 11, xr <= 20, xr <= 24], [3, 1, 0, 2], 3)
    return s


def _robust_baseline(x: np.ndarray, W: int, W_min: int):
    """Mediana y MAD de las W lecturas válidas *previas* (mínimo W_min)."""
    n = len(x)
    med = np.full(n, np.nan)
    mad = np.full(n, np.nan)
    for i in range(W_min, min(W, n)):
        h = x[:i]
        mm = np.median(h)
        med[i], mad[i] = mm, np.median(np.abs(h - mm))
    if n > W:
        win = sliding_window_view(x[:-1], W)          # win[j] = x[j:j+W] -> para i=j+W
        mm = np.median(win, axis=1)
        med[W:] = mm
        mad[W:] = np.median(np.abs(win - mm[:, None]), axis=1)
    return med, mad


# ----------------------------------------------------------------------------
# Preparación (independiente del esquema)
# ----------------------------------------------------------------------------
@dataclass
class Prepared:
    P: int
    T: int
    q: np.ndarray            # estado de calidad por lectura del stream
    absent: np.ndarray       # (P,3,T)
    decl: list               # declaraciones de información insuficiente
    # lecturas válidas, planas y agrupadas por (pid, var) contiguo
    v_x: np.ndarray
    v_tm: np.ndarray
    v_s: np.ndarray
    v_m: np.ndarray
    v_dev: np.ndarray        # |x - m|
    v_z: np.ndarray
    v_devc: np.ndarray       # desviación candidata
    v_gstart: np.ndarray     # índice de inicio del grupo de cada lectura
    v_stream_idx: np.ndarray # índice en el stream
    g_valid: np.ndarray      # (P,3,T) índice de la última válida disponible, -1
    # lecturas recibidas no inválidas (válidas + dudosas) para I_cal
    r_doubt: np.ndarray
    r_gstart: np.ndarray
    g_recv: np.ndarray       # (P,3,T)
    # lecturas crudas (para R1/R2)
    raw_s: np.ndarray        # por lectura del stream
    g_raw: np.ndarray        # (P,3,T) última lectura cruda llegada en (t-3, t]
    arrival: np.ndarray      # (P,T) llegó alguna lectura en t
    r1_hit: np.ndarray       # (P,T) llegó una lectura con s=3 en t
    r1_hit_v: np.ndarray     # (P,3,T) idem, por variable
    activity: np.ndarray     # (P,T)
    det: DetConfig


def _last_index_grid(ta: np.ndarray, T: int) -> np.ndarray:
    """Para cada minuto t, índice de la última lectura con t_avail <= t (-1 si no hay)."""
    return np.searchsorted(ta, np.arange(T), side="right") - 1


def prepare(stream, det: DetConfig) -> Prepared:
    P, T = stream.P, stream.T
    q = quality.assess(stream, det)
    absent = quality.absence(stream, q, det)
    decl = quality.declarations(absent)

    raw_s = news_score(stream.var, stream.value)

    vx, vtm, vs, vm, vdev, vz, vdevc, vg, vsi = ([] for _ in range(9))
    rdoubt, rg = [], []
    g_valid = np.full((P, 3, T), -1, dtype=np.int64)
    g_recv = np.full((P, 3, T), -1, dtype=np.int64)
    g_raw = np.full((P, 3, T), -1, dtype=np.int64)
    arrival = np.zeros((P, T), dtype=bool)
    r1_hit = np.zeros((P, T), dtype=bool)
    r1_hit_v = np.zeros((P, 3, T), dtype=bool)
    off_v = off_r = 0
    delta = np.array(det.delta)
    idx_all = np.arange(len(stream))
    tgrid = np.arange(T)
    for i in range(P):
        mp = stream.pid == i
        ta_p = stream.t_avail[mp]
        inT = ta_p < T
        arrival[i, ta_p[inT]] = True
        hit = (raw_s[mp] == 3) & inT
        r1_hit[i, ta_p[hit]] = True
        for v in range(3):
            m = mp & (stream.var == v)
            # crudas
            idx = idx_all[m]
            ta = stream.t_avail[m]
            hv = (raw_s[m] == 3) & (ta < T)
            r1_hit_v[i, v, ta[hv]] = True
            li = _last_index_grid(ta, T)
            fresh = (li >= 0) & (tgrid - ta[np.clip(li, 0, None)] <= det.absent_factor)
            g_raw[i, v] = np.where(fresh, idx[np.clip(li, 0, None)], -1)
            # válidas
            mv = m & (q == Q_VALID)
            x = stream.value[mv]
            n = len(x)
            med, mad = _robust_baseline(x, det.W, det.W_min)
            dev = np.abs(x - med)
            with np.errstate(divide="ignore", invalid="ignore"):
                z = 0.6745 * (x - med) / mad
            z = np.where(mad == 0, np.where(dev > 0, np.inf, 0.0), z)
            devc = np.nan_to_num(np.abs(z), nan=0.0) > det.z_c
            devc &= np.nan_to_num(dev, nan=0.0) > delta[v]
            vx.append(x); vtm.append(stream.t_meas[mv]); vs.append(news_score(v, x))
            vm.append(med); vdev.append(dev); vz.append(z); vdevc.append(devc)
            vg.append(np.full(n, off_v)); vsi.append(idx_all[mv])
            li = _last_index_grid(stream.t_avail[mv], T)
            g_valid[i, v] = np.where(li >= 0, li + off_v, -1)
            off_v += n
            # recibidas no inválidas (válidas + dudosas), en orden de llegada
            mr = m & ((q == Q_VALID) | (q == Q_DOUBTFUL))
            nr = int(mr.sum())
            rdoubt.append(q[mr] == Q_DOUBTFUL)
            rg.append(np.full(nr, off_r))
            li = _last_index_grid(stream.t_avail[mr], T)
            g_recv[i, v] = np.where(li >= 0, li + off_r, -1)
            off_r += nr

    cat = np.concatenate
    return Prepared(P=P, T=T, q=q, absent=absent, decl=decl,
                    v_x=cat(vx), v_tm=cat(vtm), v_s=cat(vs), v_m=cat(vm),
                    v_dev=cat(vdev), v_z=cat(vz), v_devc=cat(vdevc),
                    v_gstart=cat(vg), v_stream_idx=cat(vsi), g_valid=g_valid,
                    r_doubt=cat(rdoubt), r_gstart=cat(rg), g_recv=g_recv,
                    raw_s=raw_s, g_raw=g_raw, arrival=arrival, r1_hit=r1_hit,
                    r1_hit_v=r1_hit_v,
                    activity=stream.activity.astype(bool), det=det)


def _rolling_count(flags: np.ndarray, gstart: np.ndarray, w: int) -> np.ndarray:
    """Número de flags en las últimas w posiciones del grupo (incluida la actual)."""
    cs = np.concatenate([[0], np.cumsum(flags.astype(np.int64))])
    j = np.arange(len(flags))
    lo = np.maximum(j - w + 1, gstart)
    return cs[j + 1] - cs[lo]


# ----------------------------------------------------------------------------
# Esquemas
# ----------------------------------------------------------------------------
SCHEME_COMPONENTS = {
    #               calidad persist historial corrob actividad
    "+Calidad":       (True, False, False, False, False),
    "+Persistencia":  (True, True, False, False, False),
    "+Historial":     (True, True, True, False, False),
    "+Corroboracion": (True, True, True, True, False),
    "VC":             (True, True, True, True, True),
}

MOTIVES = ("umbral", "desviacion", "persistencia", "corroboracion", "actividad", "calidad")


@dataclass
class SchemeOut:
    name: str
    alert: np.ndarray        # (P,T) bool
    score: np.ndarray        # (P,T) float (para ordenar la lista)
    trace: dict | None = None


def run_scheme(prep: Prepared, name: str, det: DetConfig | None = None,
               keep_trace: bool = False) -> SchemeOut:
    det = det or prep.det
    P, T = prep.P, prep.T

    if name == "R1":
        alert = prep.r1_hit.copy()
        return SchemeOut(name, alert, np.where(alert, 3.0, 0.0))

    if name == "R2":
        g = prep.g_raw
        s = np.where(g >= 0, prep.raw_s[np.clip(g, 0, None)], 0).astype(float)
        tot = s.sum(axis=1)
        alert = prep.arrival & (tot >= 5)
        return SchemeOut(name, alert, np.where(alert, tot, 0.0))

    use_q, use_per, use_hist, use_cor, use_act = SCHEME_COMPONENTS[name]
    g = prep.g_valid
    has = (g >= 0) & ~prep.absent                      # variable disponible en t
    gi = np.clip(g, 0, None)
    s_now = np.where(has, prep.v_s[gi], 0)

    if not use_per:
        # Regla de R2 sobre las lecturas válidas disponibles
        tot = s_now.sum(axis=1).astype(float)
        alert = (tot >= 5) & has.any(axis=1)
        return SchemeOut(name, alert, np.where(alert, tot, 0.0))

    w1, w2, w3, w4, w5 = det.weights
    cand = prep.v_s >= det.s_c
    if use_hist:
        cand = cand | prep.v_devc
    cnt = _rolling_count(cand, prep.v_gstart, det.w)
    per_r = cnt >= det.k
    per = has & per_r[gi]                               # (P,3,T)
    I_per = per.any(axis=1)
    s_max = np.where(per, s_now, 0).max(axis=1).astype(float)
    n_per = per.sum(axis=1)
    c = np.maximum(n_per - 1, 0) if use_cor else np.zeros_like(n_per)

    # I_cal: alguna dudosa entre las w últimas lecturas recibidas de una variable
    # con candidatos persistentes
    gr = prep.g_recv
    dcnt = _rolling_count(prep.r_doubt, prep.r_gstart, det.w)
    ical_v = (gr >= 0) & (dcnt[np.clip(gr, 0, None)] > 0)
    I_cal = (per & ical_v).any(axis=1)

    dev_now = np.where(has, prep.v_dev[gi], np.nan)
    if use_act:
        hr_rr = per[:, HR] | per[:, RR]
        ok_hr = ~per[:, HR] | (np.nan_to_num(dev_now[:, HR], nan=np.inf) <= det.M[HR])
        ok_rr = ~per[:, RR] | (np.nan_to_num(dev_now[:, RR], nan=np.inf) <= det.M[RR])
        I_act = prep.activity & hr_rr & ok_hr & ok_rr & ~per[:, SPO2]
    else:
        I_act = np.zeros((P, T), dtype=bool)

    S = (w1 * s_max + w2 * I_per + w3 * np.minimum(c, 2)
         - w4 * I_act - w5 * I_cal)
    alert = I_per & (S >= det.S_min)
    out = SchemeOut(name, alert, np.where(alert, S, 0.0))
    if keep_trace:
        devc_now = has & prep.v_devc[gi] if use_hist else np.zeros_like(has)
        thr_now = has & (s_now >= det.s_c)
        out.trace = dict(per=per, s_now=s_now, s_max=s_max, I_per=I_per, c=c,
                         I_act=I_act, I_cal=I_cal, S=S, has=has, g_valid=g,
                         dev_now=dev_now, devc_now=devc_now, thr_now=thr_now,
                         cnt=np.where(has, cnt[gi], 0))
    return out


def motives_at(trace: dict, i: int, t: int) -> list:
    per = trace["per"][i, :, t]
    m = []
    if (trace["thr_now"][i, :, t] & per).any():
        m.append("umbral")
    if (trace["devc_now"][i, :, t] & per).any():
        m.append("desviacion")
    if trace["I_per"][i, t]:
        m.append("persistencia")
    if trace["c"][i, t] >= 1:
        m.append("corroboracion")
    if trace["I_act"][i, t]:
        m.append("actividad")
    if trace["I_cal"][i, t]:
        m.append("calidad")
    return m


def primary_var(trace: dict, i: int, t: int) -> int:
    """Variable principal de la alerta: mayor s_v entre las persistentes, luego mayor |z|."""
    per = trace["per"][i, :, t]
    best, key = -1, (-1, -1.0)
    for v in range(3):
        if per[v]:
            k = (int(trace["s_now"][i, v, t]),
                 float(np.nan_to_num(trace["dev_now"][i, v, t], nan=0.0)))
            if k > key:
                best, key = v, k
    return best
