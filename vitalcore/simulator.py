"""Generador de escenarios multipaciente (OE1, Sección III-B).

x_{v,i}(t) = b_{v,i} + eps_{v,i}(t) + alpha_v * a_i(t) + Delta_{v,k} * g_k(t)

El generador produce dos cosas separadas:
  * `Stream`: lo que ve el detector (lecturas con hora de medición y de
    disponibilidad, e indicador de actividad observado).
  * `Labels`: lo que solo ve el evaluador (eventos, pérdidas, artefactos,
    defecto inyectado en cada lectura, actividad real).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib

import numpy as np

from .config import (SimConfig, HR, SPO2, RR, DEF_NONE, DEF_INVALID, DEF_DUP,
                     DEF_DELAY, DEF_NOISY, DEF_ARTIFACT)


@dataclass
class Stream:
    """Entrada del detector. No contiene etiquetas."""
    P: int
    T: int
    pid: np.ndarray        # int16
    var: np.ndarray        # int8
    t_meas: np.ndarray     # int32, minuto de medición
    t_avail: np.ndarray    # int32, minuto de disponibilidad
    value: np.ndarray      # float64
    activity: np.ndarray   # (P, T) uint8, indicador de actividad observado

    def __len__(self):
        return len(self.value)


@dataclass
class Labels:
    """Verdad del generador. Solo la usa el evaluador."""
    defect: np.ndarray                 # por lectura del Stream
    events: list                       # dicts
    losses: list                       # (pid, start, end) end exclusivo
    artifacts: list                    # (pid, var, start, end)
    activity_true: np.ndarray          # (P, T) uint8
    activity_episodes: list            # (pid, start, end, recognized)
    clean: np.ndarray                  # (P, 3, T) serie sin defectos (antes de redondeo)
    baseline: np.ndarray               # (P, 3)


@dataclass
class Scenario:
    seed: int
    sim: SimConfig
    stream: Stream
    labels: Labels

    def fingerprint(self) -> str:
        """Hash de series y etiquetas, para el indicador de reproducibilidad R."""
        h = hashlib.sha256()
        s = self.stream
        for arr in (s.pid, s.var, s.t_meas, s.t_avail, s.value, s.activity,
                    self.labels.defect, self.labels.activity_true):
            h.update(np.ascontiguousarray(arr).tobytes())
        h.update(repr(self.labels.events).encode())
        h.update(repr(self.labels.losses).encode())
        h.update(repr(self.labels.artifacts).encode())
        return h.hexdigest()


def _envelope(T: int, start: int, end: int, ramp: int) -> np.ndarray:
    """g_k(t): rampa de subida, meseta y rampa de bajada, en [0, 1]."""
    g = np.zeros(T)
    t = np.arange(T, dtype=float)
    up = (t >= start) & (t < start + ramp)
    g[up] = (t[up] - start + 1) / ramp
    flat = (t >= start + ramp) & (t < end - ramp)
    g[flat] = 1.0
    down = (t >= end - ramp) & (t < end)
    g[down] = (end - t[down]) / ramp
    return np.clip(g, 0.0, 1.0)


def _poisson_intervals(rng, rate, dur_range, T, margin=0):
    n = rng.poisson(rate)
    out = []
    for _ in range(n):
        d = int(rng.integers(dur_range[0], dur_range[1] + 1))
        s = int(rng.integers(margin, max(margin + 1, T - d - margin)))
        out.append((s, s + d))
    return out


def generate(seed: int, sim: SimConfig | None = None) -> Scenario:
    sim = sim or SimConfig()
    P, T = sim.P, sim.T_min
    ss = np.random.SeedSequence(seed)
    (r_base, r_noise, r_ev, r_act, r_loss, r_art, r_def, r_dup) = [
        np.random.default_rng(s) for s in ss.spawn(8)]

    # ---- línea base y ruido AR(1) --------------------------------------
    lo, hi = np.array(sim.base_lo), np.array(sim.base_hi)
    base = r_base.uniform(lo, hi, size=(P, 3))
    sd = np.array(sim.noise_sd) * sim.noise_scale
    innov_sd = sd * np.sqrt(1.0 - sim.phi ** 2)
    eta = r_noise.normal(size=(P, 3, T)) * innov_sd[None, :, None]
    eps = np.empty((P, 3, T))
    eps[:, :, 0] = r_noise.normal(size=(P, 3)) * sd[None, :]
    for t in range(1, T):
        eps[:, :, t] = sim.phi * eps[:, :, t - 1] + eta[:, :, t]
    x = base[:, :, None] + eps

    # ---- actividad -----------------------------------------------------
    act_true = np.zeros((P, T), dtype=np.uint8)
    act_obs = np.zeros((P, T), dtype=np.uint8)
    act_eps = []
    for i in range(P):
        for (s, e) in _poisson_intervals(r_act, sim.act_rate, sim.act_dur, T):
            a_hr = r_act.uniform(*sim.act_hr)
            a_rr = r_act.uniform(*sim.act_rr)
            recognized = bool(r_act.random() < sim.act_recall)
            g_act = _envelope(T, s, e, sim.act_ramp)
            x[i, HR, :] += a_hr * g_act
            x[i, RR, :] += a_rr * g_act
            act_true[i, s:e] = 1
            if recognized:
                act_obs[i, s:e] = 1
            act_eps.append((i, s, e, recognized))

    # ---- eventos etiquetados -------------------------------------------
    n_ev = sim.n_evident + sim.n_subtle
    classes = ["evidente"] * sim.n_evident + ["sutil"] * sim.n_subtle
    pats = r_ev.choice(P, size=n_ev, replace=False)
    order = r_ev.permutation(n_ev)
    classes = [classes[j] for j in order]
    if sim.overlap_events:
        center = int(r_ev.integers(90, T - 200))
    events = []
    for idx, (i, cls) in enumerate(zip(pats, classes)):
        i = int(i)
        dur = int(r_ev.integers(sim.ev_dur[0], sim.ev_dur[1] + 1))
        if sim.overlap_events:
            start = int(np.clip(center + r_ev.integers(-15, 16), 10, T - dur - 15))
        else:
            start = int(r_ev.integers(45, T - dur - 15))
        end = start + dur
        g = _envelope(T, start, end, sim.ramp_min)
        deltas = {}
        if cls == "evidente":
            v = int(r_ev.integers(0, 3))
            if v == SPO2:
                target = r_ev.uniform(*sim.evident_spo2)
            elif v == HR:
                target = r_ev.uniform(*sim.evident_hr)
            else:
                target = r_ev.uniform(*sim.evident_rr)
            deltas[v] = float(target - base[i, v])
        else:
            nv = int(r_ev.integers(2, 4))
            vs = sorted(r_ev.choice(3, size=nv, replace=False).tolist())
            for v in vs:
                if v == HR:
                    d = r_ev.uniform(*sim.subtle_hr) * sim.subtle_scale
                    d = min(d, 130.0 - base[i, HR])         # media fuera de banda 3
                elif v == RR:
                    d = r_ev.uniform(*sim.subtle_rr) * sim.subtle_scale
                    d = min(d, 24.0 - base[i, RR])
                else:
                    d = -r_ev.uniform(*sim.subtle_spo2) * sim.subtle_scale
                    d = max(d, 92.0 - base[i, SPO2])
                deltas[int(v)] = float(d)
        for v, d in deltas.items():
            x[i, v, :] += d * g
        events.append(dict(id=f"S{seed}-E{idx + 1}", pid=i, cls=cls,
                           vars=sorted(deltas.keys()), deltas=deltas,
                           start=start, end=end))
    events.sort(key=lambda e: (e["start"], e["pid"]))

    clean = x.copy()

    # ---- redondeo y rango físico del sensor -----------------------------
    xr = np.rint(x)
    xr[:, SPO2, :] = np.minimum(xr[:, SPO2, :], 100.0)

    # ---- artefactos de movimiento (no son eventos) -----------------------
    defect_grid = np.zeros((P, 3, T), dtype=np.int8)
    artifacts = []
    for i in range(P):
        for (s, e) in _poisson_intervals(r_art, sim.artifact_rate, sim.artifact_dur, T):
            v = int(r_art.integers(0, 3))
            if v == HR:
                off = r_art.uniform(30, 60) * (1 if r_art.random() < 0.7 else -1)
            elif v == SPO2:
                off = -r_art.uniform(8, 20)
            else:
                off = r_art.uniform(10, 20) * (1 if r_art.random() < 0.7 else -1)
            xr[i, v, s:e] = np.rint(xr[i, v, s:e] + off)
            defect_grid[i, v, s:e] = DEF_ARTIFACT
            artifacts.append((i, v, s, e))
    xr[:, HR, :] = np.clip(xr[:, HR, :], 25, 240)
    xr[:, SPO2, :] = np.clip(xr[:, SPO2, :], 55, 100)
    xr[:, RR, :] = np.clip(xr[:, RR, :], 4, 55)

    # ---- pérdidas de señal (todas las variables del paciente) ------------
    present = np.ones((P, T), dtype=bool)
    losses = []
    for i in range(P):
        for (s, e) in _poisson_intervals(r_loss, sim.loss_rate, sim.loss_dur, T, margin=5):
            present[i, s:e] = False
            losses.append((i, s, e))
    losses.sort()

    # ---- lecturas y defectos por lectura ---------------------------------
    ii, vv, tt = np.nonzero(np.broadcast_to(present[:, None, :], (P, 3, T)))
    val = xr[ii, vv, tt].astype(float)
    dfc = defect_grid[ii, vv, tt].copy()
    t_av = tt.astype(np.int32).copy()
    n = len(val)
    u = r_def.random(n)
    elig = dfc == DEF_NONE
    m_inv = elig & (u < sim.p_invalid)
    m_noisy = elig & (u >= sim.p_invalid) & (u < sim.p_invalid + sim.p_noisy)
    m_delay = elig & (u >= sim.p_invalid + sim.p_noisy) & \
        (u < sim.p_invalid + sim.p_noisy + sim.p_delay)

    # inválidas: fuera del rango plausible
    k = np.nonzero(m_inv)[0]
    for j in k:
        v = vv[j]
        hi_side = r_def.random() < 0.5
        if v == HR:
            val[j] = r_def.uniform(255, 300) if hi_side else r_def.uniform(0, 15)
        elif v == SPO2:
            val[j] = r_def.uniform(101, 127) if hi_side else r_def.uniform(0, 45)
        else:
            val[j] = r_def.uniform(65, 90) if hi_side else r_def.uniform(0, 1.5)
        val[j] = float(np.rint(val[j]))
    dfc[m_inv] = DEF_INVALID

    # ruidosas: salto aislado claramente fuera de lo normal
    k = np.nonzero(m_noisy)[0]
    for j in k:
        v = vv[j]
        if v == HR:
            jump = r_def.uniform(25, 50) * (1 if r_def.random() < 0.6 else -1)
            val[j] = np.clip(val[j] + jump, 25, 240)
        elif v == SPO2:
            val[j] = np.clip(val[j] - r_def.uniform(6, 15), 55, 100)
        else:
            jump = r_def.uniform(8, 15) * (1 if r_def.random() < 0.6 else -1)
            val[j] = np.clip(val[j] + jump, 4, 55)
        val[j] = float(np.rint(val[j]))
    dfc[m_noisy] = DEF_NOISY

    # retrasadas: llegan 6-15 min después de medidas
    k = np.nonzero(m_delay)[0]
    t_av[k] += r_def.integers(sim.delay_range[0], sim.delay_range[1] + 1, size=len(k))
    dfc[m_delay] = DEF_DELAY

    # duplicadas: copia exacta (misma hora de medición) de una lectura limpia
    clean_idx = np.nonzero(dfc == DEF_NONE)[0]
    dup_src = clean_idx[r_dup.random(len(clean_idx)) < sim.p_dup]
    d_pid, d_var, d_tm = ii[dup_src], vv[dup_src], tt[dup_src]
    d_av = t_av[dup_src] + r_dup.integers(0, 2, size=len(dup_src))
    d_val = val[dup_src]

    pid = np.concatenate([ii, d_pid]).astype(np.int16)
    var = np.concatenate([vv, d_var]).astype(np.int8)
    tm = np.concatenate([tt, d_tm]).astype(np.int32)
    tav = np.concatenate([t_av, d_av]).astype(np.int32)
    value = np.concatenate([val, d_val])
    defect = np.concatenate([dfc, np.full(len(dup_src), DEF_DUP, dtype=np.int8)])
    is_copy = np.concatenate([np.zeros(n, bool), np.ones(len(dup_src), bool)])

    # orden de llegada: disponibilidad, luego original antes que copia
    order = np.lexsort((is_copy, var, tm, pid, tav))
    stream = Stream(P=P, T=T, pid=pid[order], var=var[order], t_meas=tm[order],
                    t_avail=tav[order], value=value[order], activity=act_obs)
    labels = Labels(defect=defect[order], events=events, losses=losses,
                    artifacts=sorted(artifacts), activity_true=act_true,
                    activity_episodes=act_eps, clean=clean, baseline=base)
    return Scenario(seed=seed, sim=sim, stream=stream, labels=labels)
