"""Detector v2: reglas explícitas sobre evidencias persistentes.

Cambios frente a la v1 (motivos y mediciones en docs/evaluacion_mejoras.md):
  1. La línea base ignora las lecturas más recientes (`lag`), para que el
     deterioro en curso no se incorpore a la referencia del paciente.
  2. Una desviación corroborada puede alertar sin puntaje NEWS2.
  3. FC y FR juntas, patrón que también produce la actividad, exigen una
     persistencia más larga.
  4. Una lectura dudosa ya no apaga alertas: baja el nivel de confianza.
  5. Escala 2 de SpO2 del NEWS2 por paciente. La asigna el personal de salud;
     el sistema nunca la infiere.

Solo recibe el `Stream` y el perfil de los pacientes, nunca las etiquetas.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from ..config import DetConfig, HR, SPO2, RR
from ..detector import Prepared, SchemeOut, _rolling_count, news_score
from ..detector import prepare as prepare_v1

RULES = ("critico", "spo2_corroborada", "fc_fr_sostenida")
CONF_LOW, CONF_MED, CONF_HIGH = 1, 2, 3
CONF_LABEL = {CONF_LOW: "verificar señal", CONF_MED: "media", CONF_HIGH: "alta"}


@dataclass(frozen=True)
class DetConfigV2:
    # Calibrados (docs/protocolo_v2.md)
    k: int = 4
    w: int = 5
    k_long: int = 9
    w_long: int = 10
    W: int = 120                     # lecturas de la línea base
    lag: int = 30                    # lecturas recientes que se ignoran
    # Fijados por diseño, iguales a la v1
    W_min: int = 10
    z_c: float = 3.5
    delta: tuple = (12.0, 2.5, 4.0)
    s_c: int = 2                     # puntaje que hace candidata a una lectura
    M_hr: float = 40.0               # margen que explica la actividad
    M_rr: float = 8.0
    order_weights: tuple = (10.0, 20.0, 15.0)
    active_window: int = 10
    # Confianza: lecturas dudosas que delatan un cambio brusco de una variable
    abrupt_n: int = 3
    abrupt_w: int = 15
    # Componentes (solo para medir el aporte de cada uno)
    use_spo2_rule: bool = True
    use_hr_rr_rule: bool = True
    use_activity: bool = True

    def __post_init__(self):
        if not (1 <= self.k <= self.w and 1 <= self.k_long <= self.w_long):
            raise ValueError("se requiere 1 <= k <= w y 1 <= k_long <= w_long")
        if self.W < self.W_min or self.lag < 0:
            raise ValueError("se requiere W >= W_min y lag >= 0")


def save_config(det: DetConfigV2, path, **extra):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(det_config=asdict(det), **extra), fh, ensure_ascii=False, indent=1)


def load_config(path) -> DetConfigV2:
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)["det_config"]
    for key in ("delta", "order_weights"):
        d[key] = tuple(d[key])
    return DetConfigV2(**d)


def spo2_scale2(x) -> np.ndarray:
    """Escala 2 de SpO2 del NEWS2, respirando aire ambiente (objetivo 88-92 %)."""
    x = np.asarray(x, dtype=float)
    return np.select([x <= 83, x <= 85, x <= 87], [3, 2, 1], 0).astype(np.int8)


def lagged_baseline(x: np.ndarray, W: int, lag: int, W_min: int):
    """Mediana y MAD de hasta W lecturas válidas, sin las `lag` más recientes.

    Para la lectura i se usa x[max(0, h-W):h] con h = max(W_min, i - lag): al
    inicio la referencia son las primeras W_min lecturas.
    """
    n = len(x)
    med, mad = np.full(n, np.nan), np.full(n, np.nan)
    full = max(W + lag, W_min)
    for i in range(W_min, min(n, full)):
        h = max(W_min, i - lag)
        ref = x[max(0, h - W):h]
        med[i] = np.median(ref)
        mad[i] = np.median(np.abs(ref - med[i]))
    if n > full:
        win = sliding_window_view(x, W)[full - lag - W:n - lag - W]
        m = np.median(win, axis=1)
        med[full:] = m
        mad[full:] = np.median(np.abs(win - m[:, None]), axis=1)
    return med, mad


def rebase(prep: Prepared, stream, det: DetConfigV2, scale2=None) -> Prepared:
    """Sustituye la línea base y, según el perfil, el puntaje de SpO2.

    scale2: vector booleano por paciente (True = escala 2 indicada).
    """
    n = len(prep.v_x)
    med, mad = np.full(n, np.nan), np.full(n, np.nan)
    if n:
        starts = np.unique(prep.v_gstart)
        for a, b in zip(starts, np.append(starts[1:], n)):
            med[a:b], mad[a:b] = lagged_baseline(prep.v_x[a:b], det.W, det.lag, det.W_min)
    var = stream.var[prep.v_stream_idx]
    dev = np.abs(prep.v_x - med)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = 0.6745 * (prep.v_x - med) / mad
    z = np.where(mad == 0, np.where(dev > 0, np.inf, 0.0), z)
    devc = (np.nan_to_num(np.abs(z), nan=0.0, posinf=np.inf) > det.z_c) & \
           (np.nan_to_num(dev, nan=0.0) > np.array(det.delta)[var])
    s = prep.v_s.copy()
    if scale2 is not None:
        scale2 = np.asarray(scale2, dtype=bool)
        if scale2.shape != (prep.P,):
            raise ValueError("scale2 debe tener un valor por paciente")
        m = (var == SPO2) & scale2[stream.pid[prep.v_stream_idx]]
        s[m] = spo2_scale2(prep.v_x[m])
    return replace(prep, v_m=med, v_dev=dev, v_z=z, v_devc=devc, v_s=s)


def prepare(stream, det: DetConfigV2, quality_cfg: DetConfig | None = None, scale2=None) -> Prepared:
    return rebase(prepare_v1(stream, quality_cfg or DetConfig()), stream, det, scale2)


def run_v2(prep: Prepared, det: DetConfigV2, name: str = "V2") -> SchemeOut:
    g = prep.g_valid
    gi = np.clip(g, 0, None)
    has = (g >= 0) & ~prep.absent
    s = np.where(has, prep.v_s[gi], 0)
    cand = (prep.v_s >= det.s_c) | prep.v_devc
    cnt = _rolling_count(cand, prep.v_gstart, det.w)
    cnt_long = _rolling_count(cand, prep.v_gstart, det.w_long)
    per = has & (cnt >= det.k)[gi]
    lon = has & (cnt_long >= det.k_long)[gi]
    dev = np.where(has, prep.v_dev[gi], np.nan)

    # La actividad explica cambios acotados de FC y FR, nunca de SpO2
    d = np.nan_to_num(dev, nan=np.inf)
    ok_hr = ~per[:, HR] | (d[:, HR] <= det.M_hr)
    ok_rr = ~per[:, RR] | (d[:, RR] <= det.M_rr)
    explained = prep.activity & ok_hr & ok_rr & ~per[:, SPO2]
    if not det.use_activity:
        explained = np.zeros_like(explained)

    crit = per & (s == 3)
    rule = np.zeros((3, prep.P, prep.T), dtype=bool)
    rule[0] = crit[:, SPO2] | ((crit[:, HR] | crit[:, RR]) & ~explained)
    if det.use_spo2_rule:
        rule[1] = per[:, SPO2] & (per[:, HR] | per[:, RR])
    if det.use_hr_rr_rule:
        rule[2] = lon[:, HR] & lon[:, RR] & ~explained
    alert = rule.any(axis=0)

    # Puntaje: solo ordena la lista, no decide la alerta
    w1, w2, w3 = det.order_weights
    s_max = np.where(per, s, 0).max(axis=1)
    c = np.clip(per.sum(axis=1) - 1, 0, 2)
    score = w1 * s_max + w2 + w3 * c

    # Confianza según las lecturas dudosas de las variables implicadas
    r = prep.g_recv
    ri = np.clip(r, 0, None)
    inv = per | lon
    recent = (inv & (r >= 0) & (_rolling_count(prep.r_doubt, prep.r_gstart, det.w)[ri] > 0)).any(axis=1)
    abrupt = (inv & (r >= 0) & (_rolling_count(prep.r_doubt, prep.r_gstart, det.abrupt_w)[ri]
                                >= det.abrupt_n)).any(axis=1)
    single = inv.sum(axis=1) == 1
    conf = np.where(single & abrupt, CONF_LOW, np.where(recent, CONF_MED, CONF_HIGH))

    trace = dict(rule=rule, per=per, lon=lon, s_now=s, dev_now=dev, has=has,
                 devc_now=has & prep.v_devc[gi], explained=explained,
                 cnt=np.where(has, cnt[gi], 0), cnt_long=np.where(has, cnt_long[gi], 0),
                 med_now=np.where(has, prep.v_m[gi], np.nan),
                 x_now=np.where(has, prep.v_x[gi], np.nan),
                 confidence=np.where(alert, conf, 0))
    return SchemeOut(name, alert, np.where(alert, score, 0.0), trace)


def explain(trace: dict, i: int, t: int) -> dict:
    """Motivos legibles de la alerta del paciente i en el minuto t."""
    names = ("FC", "SpO2", "FR")
    ev = []
    for v in range(3):
        if trace["per"][i, v, t] or trace["lon"][i, v, t]:
            ev.append(dict(variable=names[v], valor=float(trace["x_now"][i, v, t]),
                           habitual=float(trace["med_now"][i, v, t]), puntaje=int(trace["s_now"][i, v, t]),
                           desviada=bool(trace["devc_now"][i, v, t]), persistencia=int(trace["cnt"][i, v, t])))
    return dict(reglas=[RULES[r] for r in range(3) if trace["rule"][r, i, t]], evidencias=ev,
                confianza=CONF_LABEL.get(int(trace["confidence"][i, t])))


def run_r1c(prep: Prepared, k: int, w: int, name: str = "R1c") -> SchemeOut:
    """R1 con control de calidad y persistencia k de w."""
    gi = np.clip(prep.g_valid, 0, None)
    has = (prep.g_valid >= 0) & ~prep.absent
    a = (has & (_rolling_count(prep.v_s == 3, prep.v_gstart, w) >= k)[gi]).any(axis=1)
    return SchemeOut(name, a, np.where(a, 3.0, 0.0))
