"""Pruebas de las propiedades que el artículo afirma sobre el código.

    python -m pytest -q
"""
from dataclasses import fields, replace

import numpy as np
import pytest

from vitalcore.config import (SimConfig, DetConfig, HR, SPO2, RR, Q_VALID, Q_DOUBTFUL,
                              Q_INVALID, SCHEMES)
from vitalcore.simulator import generate, Stream
from vitalcore.detector import prepare, run_scheme, news_score
from vitalcore.quality import assess
from vitalcore.evaluation import wilson

DET = DetConfig(k=4, w=5, S_min=50.0)


def _stream(rows, P=1, T=60, activity=None):
    """rows: (pid, var, t_meas, t_avail, value) ya en orden de llegada."""
    a = np.array(rows, dtype=float)
    return Stream(P=P, T=T, pid=a[:, 0].astype(np.int16), var=a[:, 1].astype(np.int8),
                  t_meas=a[:, 2].astype(np.int32), t_avail=a[:, 3].astype(np.int32),
                  value=a[:, 4], activity=np.zeros((P, T), np.uint8) if activity is None else activity)


def _flat(T, hr=70, spo2=97, rr=15, overrides=None):
    rows = []
    for t in range(T):
        vals = {HR: hr, SPO2: spo2, RR: rr}
        if overrides:
            vals.update({v: f(t) for v, f in overrides.items() if f(t) is not None})
        for v in (HR, SPO2, RR):
            rows.append((0, v, t, t, vals[v]))
    return rows


# --- OE1 -----------------------------------------------------------------
def test_reproducible_and_distinct():
    a, b, c = generate(7).fingerprint(), generate(7).fingerprint(), generate(8).fingerprint()
    assert a == b and a != c


def test_stream_has_no_labels():
    names = {f.name for f in fields(Stream)}
    assert names == {"P", "T", "pid", "var", "t_meas", "t_avail", "value", "activity"}


def test_subtle_mean_outside_band3():
    for s in range(1, 30):
        scn = generate(s)
        for e in scn.labels.events:
            if e["cls"] != "sutil":
                continue
            base = scn.labels.baseline[e["pid"]]
            for v, d in e["deltas"].items():
                assert news_score(v, np.array([round(base[v] + d, 6)]))[0] < 3


# --- NEWS2 (Tabla II) ------------------------------------------------------
@pytest.mark.parametrize("v,x,s", [
    (HR, 40, 3), (HR, 41, 1), (HR, 50, 1), (HR, 51, 0), (HR, 90, 0), (HR, 91, 1), (HR, 110, 1),
    (HR, 111, 2), (HR, 130, 2), (HR, 131, 3),
    (SPO2, 91, 3), (SPO2, 92, 2), (SPO2, 93, 2), (SPO2, 94, 1), (SPO2, 95, 1), (SPO2, 96, 0),
    (RR, 8, 3), (RR, 9, 1), (RR, 11, 1), (RR, 12, 0), (RR, 20, 0), (RR, 21, 2), (RR, 24, 2), (RR, 25, 3)])
def test_news_bands(v, x, s):
    assert news_score(v, np.array([x]))[0] == s


# --- OE2 -----------------------------------------------------------------
def test_quality_rules():
    rows = [(0, HR, 0, 0, 70), (0, HR, 1, 1, 300),       # fuera de rango
            (0, HR, 2, 2, 71), (0, HR, 2, 2, 71),        # duplicada
            (0, HR, 3, 10, 72),                          # retrasada 7 min
            (0, HR, 4, 4, 100),                          # salto de 29 lpm
            (0, HR, 5, 5, 72)]
    q = assess(_stream(rows, T=20), DET)
    assert list(q) == [Q_VALID, Q_INVALID, Q_VALID, Q_INVALID, Q_DOUBTFUL, Q_DOUBTFUL, Q_VALID]


def test_signal_loss_is_technical_not_physiological():
    rows = [r for r in _flat(60) if not (20 <= r[2] < 40)]
    prep = prepare(_stream(rows, T=60), DET)
    assert prep.absent[0, :, 25:40].all()
    assert len(prep.decl) == 1
    for s in SCHEMES:
        assert not run_scheme(prep, s, DET).alert[0, 20:40].any()


# --- OE3: consecuencias de diseño del puntaje ------------------------------
def test_single_var_score2_never_alerts_score3_does():
    s2 = _flat(80, overrides={HR: lambda t: 120 if t >= 40 else None})   # FC 111-130 -> s=2
    s3 = _flat(80, overrides={HR: lambda t: 140 if t >= 40 else None})   # FC >= 131 -> s=3
    out2 = run_scheme(prepare(_stream(s2, T=80), DET), "VC", DET, keep_trace=True)
    out3 = run_scheme(prepare(_stream(s3, T=80), DET), "VC", DET, keep_trace=True)
    assert not out2.alert.any() and out2.trace["S"].max() == 40
    assert out3.alert.any() and out3.trace["S"][out3.alert].min() == 50


def test_two_vars_score2_alert_by_corroboration():
    rows = _flat(80, overrides={HR: lambda t: 120 if t >= 40 else None,
                                RR: lambda t: 22 if t >= 40 else None})
    out = run_scheme(prepare(_stream(rows, T=80), DET), "VC", DET, keep_trace=True)
    assert out.alert.any() and out.trace["S"].max() == 55


def test_activity_discount():
    act = np.zeros((1, 80), np.uint8)
    act[0, 35:80] = 1
    # FC +30 (<= M_FC = 40) y FR +7 (<= M_FR = 8): la actividad explica el cambio
    rows = _flat(80, overrides={HR: lambda t: 100 if t >= 40 else None,
                                RR: lambda t: 22 if t >= 40 else None})
    s = _stream(rows, T=80, activity=act)
    vc = run_scheme(prepare(s, DET), "VC", DET)
    cor = run_scheme(prepare(s, DET), "+Corroboracion", DET)
    assert cor.alert.any() and not vc.alert.any()
    # FR +11 (> M_FR): la actividad ya no lo explica y VC sí alerta
    rows = _flat(80, overrides={HR: lambda t: 100 if t >= 40 else None,
                                RR: lambda t: 26 if t >= 40 else None})
    assert run_scheme(prepare(_stream(rows, T=80, activity=act), DET), "VC", DET).alert.any()


def test_causality_prefix_invariance():
    scn = generate(101)
    st = scn.stream
    t0 = 400
    m = st.t_avail <= t0
    cut = Stream(P=st.P, T=st.T, pid=st.pid[m], var=st.var[m], t_meas=st.t_meas[m],
                 t_avail=st.t_avail[m], value=st.value[m], activity=st.activity)
    full = run_scheme(prepare(st, DET), "VC", DET)
    part = run_scheme(prepare(cut, DET), "VC", DET)
    assert np.array_equal(full.alert[:, :t0 + 1], part.alert[:, :t0 + 1])


# --- estadística -----------------------------------------------------------
def test_wilson_known_value():
    p, lo, hi = wilson(137, 150)
    assert round(lo, 3) == 0.857 and round(hi, 3) == 0.949
