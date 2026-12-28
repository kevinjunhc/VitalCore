"""Recalcula decisiones de la v2 en Python puro, sin usar el detector.

Parte de las lecturas del escenario y de su estado de calidad, incluida la
línea base; así la auditoría no depende de los arreglos del detector.
"""
from statistics import median

NEWS = {0: ((40, 3), (50, 1), (90, 0), (110, 1), (130, 2), (float("inf"), 3)),
        1: ((91, 3), (93, 2), (95, 1), (float("inf"), 0)),
        2: ((8, 3), (11, 1), (20, 0), (24, 2), (float("inf"), 3))}


def _score(v, x):
    return next(s for hi, s in NEWS[v] if x <= hi)


def decide(stream, q, i, t, c: dict) -> tuple:
    """(reglas cumplidas, puntaje de orden) del paciente i en el minuto t."""
    per, lon, crit, dev, smax = {}, {}, {}, {}, 0
    for v in range(3):
        xs, last = [], None
        for j in range(len(q)):
            if stream["pid"][j] == i and stream["var"][j] == v and q[j] == 0 and stream["t_avail"][j] <= t:
                xs.append(stream["value"][j])
                last = max(stream["t_meas"][j], last if last is not None else -1)
        per[v] = lon[v] = crit[v] = False
        if last is None or t - last > 3:
            continue
        flags = []
        for r in range(max(0, len(xs) - max(c["w"], c["w_long"])), len(xs)):
            d = None
            deviated = False
            if r >= c["W_min"]:
                h = max(c["W_min"], r - c["lag"])
                ref = xs[max(0, h - c["W"]):h]
                m = median(ref)
                mad = median([abs(y - m) for y in ref])
                d = abs(xs[r] - m)
                z_ok = d > 0 if mad == 0 else 0.6745 * d / mad > c["z_c"]
                deviated = z_ok and d > c["delta"][v]
            flags.append(deviated or _score(v, xs[r]) >= c["s_c"])
        dev[v] = d
        s = _score(v, xs[-1])
        per[v] = sum(flags[-c["w"]:]) >= c["k"]
        lon[v] = sum(flags[-c["w_long"]:]) >= c["k_long"]
        crit[v] = per[v] and s == 3
        smax = max(smax, s if per[v] else 0)

    def within(v, lim):
        return not per[v] or (dev.get(v) is not None and dev[v] <= lim)
    explained = bool(stream["activity"][i][t]) and within(0, c["M_hr"]) and within(2, c["M_rr"]) and not per[1]
    rules = (crit[1] or ((crit[0] or crit[2]) and not explained),
             per[1] and (per[0] or per[2]),
             lon[0] and lon[2] and not explained)
    a, b, w3 = c["order_weights"]
    score = a * smax + b + w3 * min(max(sum(per.values()) - 1, 0), 2)
    return tuple(bool(r) for r in rules), (score if any(rules) else 0.0)
