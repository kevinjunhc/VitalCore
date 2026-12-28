"""Control de calidad causal (OE2, Sección III-C).

Procesa las lecturas en orden de llegada (hora de disponibilidad) y asigna a
cada una un estado: válida, dudosa o inválida. El estado *ausente* se evalúa
por minuto en `absence()`.

  * inválida: fuera de rango plausible, o duplica (paciente, variable, hora de
    medición) de una lectura ya recibida;
  * dudosa: demora (disponibilidad - medición) > tau_ret, o salto > L_v
    respecto a la última lectura válida medida hace a lo sumo 3 min;
  * válida: el resto.

Solo usa información disponible en el momento de llegada (causal).
"""
from __future__ import annotations

import numpy as np

from .config import DetConfig, Q_VALID, Q_DOUBTFUL, Q_INVALID
from .simulator import Stream


def assess(stream: Stream, det: DetConfig) -> np.ndarray:
    """Devuelve el estado de calidad de cada lectura del stream (mismo orden)."""
    n = len(stream)
    q = np.empty(n, dtype=np.int8)
    lo = np.array([r[0] for r in det.valid_range])
    hi = np.array([r[1] for r in det.valid_range])
    L = np.array(det.jump_L)
    seen = set()
    last_valid_t = {}   # (pid, var) -> t_meas de la última válida
    last_valid_x = {}
    pid, var, tm, tav, val = (stream.pid, stream.var, stream.t_meas,
                              stream.t_avail, stream.value)
    out_rng = (val < lo[var]) | (val > hi[var])
    late = (tav - tm) > det.tau_ret
    lb = det.jump_lookback
    for j in range(n):
        key = (int(pid[j]), int(var[j]))
        kt = (key[0], key[1], int(tm[j]))
        if out_rng[j]:
            q[j] = Q_INVALID
            seen.add(kt)
            continue
        if kt in seen:
            q[j] = Q_INVALID
            continue
        seen.add(kt)
        if late[j]:
            q[j] = Q_DOUBTFUL
            continue
        lt = last_valid_t.get(key)
        if lt is not None and 0 < tm[j] - lt <= lb and \
                abs(val[j] - last_valid_x[key]) > L[var[j]]:
            q[j] = Q_DOUBTFUL
            continue
        q[j] = Q_VALID
        if lt is None or tm[j] > lt:
            last_valid_t[key] = int(tm[j])
            last_valid_x[key] = float(val[j])
    return q


def absence(stream: Stream, q: np.ndarray, det: DetConfig) -> np.ndarray:
    """absent[i, v, t] = True si en el minuto t el tiempo desde la última lectura
    válida (disponible en t) de la variable v supera absent_factor * intervalo."""
    P, T = stream.P, stream.T
    absent = np.ones((P, 3, T), dtype=bool)
    lim = det.absent_factor * det.expected_interval
    tgrid = np.arange(T)
    ok = q == Q_VALID
    for i in range(P):
        for v in range(3):
            m = ok & (stream.pid == i) & (stream.var == v)
            ta = stream.t_avail[m]
            tmv = stream.t_meas[m]
            if len(ta) == 0:
                continue
            # última medición válida disponible en t (máximo acumulado)
            o = np.argsort(ta, kind="stable")
            ta, tmv = ta[o], np.maximum.accumulate(tmv[o])
            idx = np.searchsorted(ta, tgrid, side="right") - 1
            has = idx >= 0
            last = np.where(has, tmv[np.clip(idx, 0, None)], -10 ** 6)
            absent[i, v] = (tgrid - last) > lim
            # al inicio del registro no hay hueco que declarar
            absent[i, v, :lim + 1] &= has[:lim + 1]
    return absent


def declarations(absent: np.ndarray) -> list:
    """Declaraciones de información insuficiente (alertas técnicas) por paciente:
    intervalos maximales en que alguna variable está ausente. (pid, start, end)."""
    P, _, T = absent.shape
    out = []
    any_abs = absent.any(axis=1)
    for i in range(P):
        a = any_abs[i].astype(np.int8)
        d = np.diff(np.concatenate([[0], a, [0]]))
        starts = np.nonzero(d == 1)[0]
        ends = np.nonzero(d == -1)[0]
        out.extend((i, int(s), int(e)) for s, e in zip(starts, ends))
    return out
