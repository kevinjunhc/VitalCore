"""Priorización (OE4) y evaluador (OE3-OE5).

El evaluador es el único módulo que combina las salidas del detector con las
etiquetas del generador.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .config import (TOL_MIN, EPISODE_GAP, DEF_NONE, DEF_INVALID, DEF_DUP,
                     DEF_DELAY, DEF_NOISY, DEF_ARTIFACT, Q_VALID, Q_DOUBTFUL,
                     Q_INVALID)
from .detector import motives_at, primary_var


# ----------------------------------------------------------------------------
# Lista de prioridades
# ----------------------------------------------------------------------------
def priority_ranks(alert: np.ndarray, score: np.ndarray, window: int = 10):
    """rank[i,t] = posición (1 = primero) del paciente i en la lista en t; 0 si
    no está. Entra quien tiene una alerta en los últimos `window` min; orden:
    mayor S entre sus alertas activas, luego inicio más antiguo, luego id."""
    P, T = alert.shape
    rank = np.zeros((P, T), dtype=np.int16)
    active = np.zeros((P, T), dtype=bool)
    actS = np.zeros((P, T))
    onset = np.full(P, -1)
    last_alert = np.full(P, -10 ** 6)
    for t in range(T):
        a = alert[:, t]
        last_alert = np.where(a, t, last_alert)
        act = (t - last_alert) < window
        # inicio de la racha activa actual
        prev = active[:, t - 1] if t > 0 else np.zeros(P, dtype=bool)
        onset = np.where(act & ~prev, t, onset)
        onset = np.where(act, onset, -1)
        active[:, t] = act
        lo = max(0, t - window + 1)
        actS[:, t] = np.where(act, score[:, lo:t + 1].max(axis=1), 0.0)
        ids = np.nonzero(act)[0]
        if len(ids):
            order = np.lexsort((ids, onset[ids], -actS[ids, t]))
            rank[ids[order], t] = np.arange(1, len(ids) + 1)
    return rank, actS


# ----------------------------------------------------------------------------
# Métricas por esquema y escenario
# ----------------------------------------------------------------------------
def _episodes(minutes: np.ndarray, gap: int = EPISODE_GAP) -> int:
    if len(minutes) == 0:
        return 0
    return int(1 + np.sum(np.diff(minutes) >= gap))


def event_windows(labels, P, T):
    win = np.zeros((P, T), dtype=bool)
    for e in labels.events:
        win[e["pid"], e["start"]:min(T, e["end"] + TOL_MIN + 1)] = True
    return win


def evaluate(scn, out, rank=None, restrict_alert_v=None) -> dict:
    """Métricas de un esquema en un escenario.

    restrict_alert_v: (P,3,T) bool opcional; si se da, un evento solo cuenta
    como detectado por alertas atribuibles a una de sus variables.
    """
    lab = scn.labels
    P, T = out.alert.shape
    alert = out.alert
    if rank is None:
        rank, _ = priority_ranks(alert, out.score)
    win = event_windows(lab, P, T)
    ev_rows = []
    for e in lab.events:
        lo, hi = e["start"], min(T, e["end"] + TOL_MIN + 1)
        a = alert[e["pid"], lo:hi]
        if restrict_alert_v is not None:
            a = a & restrict_alert_v[e["pid"], e["vars"], lo:hi].any(axis=0)
        hit = np.nonzero(a)[0]
        r = rank[e["pid"], lo:hi]
        r = r[r > 0]
        ev_rows.append(dict(id=e["id"], pid=e["pid"], cls=e["cls"],
                            vars=e["vars"], start=e["start"], end=e["end"],
                            detected=bool(len(hit)),
                            t_det=int(lo + hit[0]) if len(hit) else None,
                            delay=int(hit[0]) if len(hit) else None,
                            pos=int(r.min()) if len(r) else None))
    false_eps = 0
    for i in range(P):
        mins = np.nonzero(alert[i] & ~win[i])[0]
        false_eps += _episodes(mins)
    hours = T / 60.0
    return dict(events=ev_rows, false_episodes=false_eps,
                FA=false_eps / (P * hours),
                alert_minutes=int(alert.sum()),
                alert_episodes=sum(_episodes(np.nonzero(alert[i])[0]) for i in range(P)))


def first_alert_coherence(scn, out, ev_rows) -> list:
    """Coherencia del motivo de la primera alerta con la variable y clase del evento."""
    rows = []
    tr = out.trace
    for er in ev_rows:
        if not er["detected"]:
            continue
        i, t = er["pid"], er["t_det"]
        mot = motives_at(tr, i, t)
        pv = primary_var(tr, i, t)
        per_vars = [v for v in range(3) if tr["per"][i, v, t]]
        var_ok = pv in er["vars"]
        if er["cls"] == "evidente":
            cls_ok = "umbral" in mot
        else:
            cls_ok = ("corroboracion" in mot) or ("desviacion" in mot)
        rows.append(dict(id=er["id"], cls=er["cls"], primary=pv, per_vars=per_vars,
                         motives=mot, var_ok=var_ok, cls_ok=cls_ok,
                         coherent=bool(var_ok and cls_ok)))
    return rows


def quality_metrics(scn, prep) -> dict:
    """Detección de defectos por tipo (S_cal), FP_cal y cobertura de pérdidas."""
    d = scn.labels.defect
    q = prep.q
    st = scn.stream
    in_T = st.t_avail < st.T          # solo lecturas que llegan dentro del escenario
    res = {}
    spec = {"invalida": (DEF_INVALID, (Q_INVALID,)),
            "duplicada": (DEF_DUP, (Q_INVALID,)),
            "retrasada": (DEF_DELAY, (Q_DOUBTFUL, Q_INVALID)),
            "ruidosa": (DEF_NOISY, (Q_DOUBTFUL, Q_INVALID))}
    for name, (code, ok_states) in spec.items():
        m = (d == code) & in_T
        res[name] = dict(injected=int(m.sum()),
                         detected=int(np.isin(q[m], ok_states).sum()))
    m = (d == DEF_ARTIFACT) & in_T
    res["artefacto"] = dict(injected=int(m.sum()), detected=int((q[m] != Q_VALID).sum()))
    clean = (d == DEF_NONE) & in_T
    res["clean"] = dict(n=int(clean.sum()), flagged=int((q[clean] != Q_VALID).sum()))
    res["n_readings"] = int(len(d))
    # pérdidas de señal frente a declaraciones de información insuficiente
    losses = scn.labels.losses
    decl = prep.decl
    covered = 0
    for (i, s, e) in losses:
        if any(di == i and ds < e + 1 and de > s for (di, ds, de) in decl):
            covered += 1
    false_decl = 0
    for (di, ds, de) in decl:
        if not any(i == di and ds < e + 1 and de > s for (i, s, e) in losses):
            false_decl += 1
    # cobertura temporal: minutos de pérdida (tras los 3 min de gracia) declarados
    any_abs = prep.absent.any(axis=1)
    lost_min = cov_min = 0
    for (i, s, e) in losses:
        s2 = s + prep.det.absent_factor
        if e > s2:
            lost_min += e - s2
            cov_min += int(any_abs[i, s2:e].sum())
    res["perdida"] = dict(injected=len(losses), covered=covered,
                          declarations=len(decl), false_declarations=false_decl,
                          minutes_after_grace=lost_min, minutes_covered=cov_min)
    return res


# ----------------------------------------------------------------------------
# Estadística
# ----------------------------------------------------------------------------
def wilson(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, c - h), min(1.0, c + h)


def bootstrap_mean_ci(x, n_boot: int = 10000, seed: int = 12345, alpha: float = 0.05):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    means = x[idx].mean(axis=1)
    return float(x.mean()), float(np.quantile(means, alpha / 2)), \
        float(np.quantile(means, 1 - alpha / 2))


def wilcoxon_p(x):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if np.allclose(x, 0):
        return 1.0
    return float(stats.wilcoxon(x, zero_method="wilcox", alternative="two-sided").pvalue)


def median_iqr(x):
    x = np.asarray([v for v in x if v is not None], dtype=float)
    if len(x) == 0:
        return (float("nan"),) * 3
    return float(np.median(x)), float(np.quantile(x, 0.25)), float(np.quantile(x, 0.75))
