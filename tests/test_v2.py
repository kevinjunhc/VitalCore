"""Propiedades del detector v2."""
from dataclasses import replace

import numpy as np
import pytest

from vitalcore.config import HR, SPO2, RR, DetConfig
from vitalcore.simulator import Stream, generate
from vitalcore.detector import run_scheme, prepare as prepare_v1
from vitalcore.v2.detector import (DetConfigV2, prepare, run_v2, lagged_baseline, spo2_scale2,
                                   explain, save_config, load_config, CONF_LOW, CONF_HIGH, CONF_MED)

DET = DetConfigV2()


def stream(T=240, hr=70, spo2=97, rr=15, act=None):
    """Cada variable: constante o función del minuto; None = sin lectura."""
    rows = []
    for t in range(T):
        for v, f in ((HR, hr), (SPO2, spo2), (RR, rr)):
            x = f(t) if callable(f) else f
            if x is not None:
                rows.append((v, t, x))
    v, t, x = (np.array(c) for c in zip(*rows))
    a = np.zeros((1, T), np.uint8)
    if act:
        a[0, act[0]:act[1]] = 1
    return Stream(P=1, T=T, pid=np.zeros(len(v), np.int16), var=v.astype(np.int8),
                  t_meas=t.astype(np.int32), t_avail=t.astype(np.int32), value=x.astype(float), activity=a)


def v2(st, det=DET, **kw):
    return run_v2(prepare(st, det, **kw), det)


def up(base, new, t0=150):
    """Cambio en escalones pequeños, para no activar el filtro de saltos."""
    step = 1 if new > base else -1
    return lambda t: base if t < t0 else (min if step > 0 else max)(new, base + step * 4 * (t - t0 + 1))


@pytest.mark.parametrize("n,W,lag", [(300, 120, 30), (100, 120, 30), (300, 30, 0), (12, 120, 30), (5, 120, 30), (0, 60, 30)])
def test_lagged_baseline_matches_definition(n, W, lag):
    x = np.random.default_rng(1).integers(60, 90, n).astype(float)
    med, mad = lagged_baseline(x, W, lag, 10)
    for i in range(n):
        if i < 10:
            assert np.isnan(med[i])
        else:
            h = max(10, i - lag)
            ref = x[max(0, h - W):h]
            assert med[i] == np.median(ref) and mad[i] == np.median(np.abs(ref - np.median(ref)))


def test_stable_patient_never_alerts():
    assert not v2(stream()).alert.any()


def test_sustained_corroborated_deviation_alerts_and_v1_missed_it():
    st = stream(hr=up(60, 84), spo2=up(98, 95))            # puntajes 0 y 1: solo desviación
    out = v2(st)
    assert out.alert[0, 160:176].all() and not out.alert[0, :150].any()
    v1 = replace(DetConfig(), k=4, w=5)
    assert not run_scheme(prepare_v1(st, v1), "VC", v1).alert.any()


def test_single_deviation_without_critical_score_does_not_alert():
    assert not v2(stream(hr=up(60, 105))).alert.any()


def test_hr_rr_need_longer_persistence():
    out = v2(stream(hr=up(60, 88), rr=up(14, 20)))
    first = np.nonzero(out.alert[0])[0][0]
    per = out.trace["per"][0]
    assert first >= np.nonzero(per[HR] & per[RR])[0][0] + 4


def test_activity_explains_hr_rr_but_not_spo2():
    assert not v2(stream(hr=up(60, 88), rr=up(14, 20), act=(145, 240))).alert.any()
    assert v2(stream(hr=up(60, 88), spo2=up(98, 95), act=(145, 240))).alert.any()
    assert v2(stream(spo2=up(98, 88), act=(145, 240))).alert.any()
    # más allá del margen, la actividad ya no lo explica
    assert v2(stream(hr=up(80, 140), act=(145, 240))).alert.any()


def test_doubtful_reading_lowers_confidence_but_keeps_alert():
    f = up(80, 140)
    out = v2(stream(hr=lambda t: 200 if t == 200 else f(t)))
    assert out.alert[0, 200] and out.trace["confidence"][0, 200] == CONF_MED
    assert out.trace["confidence"][0, 195] == CONF_HIGH


def test_abrupt_single_variable_change_asks_to_verify_signal():
    out = v2(stream(hr=lambda t: 70 if t < 150 else 150))
    t = np.nonzero(out.alert[0])[0][0]
    assert out.trace["confidence"][0, t] == CONF_LOW
    assert explain(out.trace, 0, t)["confianza"] == "verificar señal"


def test_scale2_bands_and_profile():
    assert list(spo2_scale2([83, 84, 85, 86, 87, 88, 92, 97])) == [3, 2, 2, 1, 1, 0, 0, 0]
    st = stream(spo2=90)
    assert v2(st).alert.any() and not v2(st, scale2=[True]).alert.any()
    assert v2(stream(spo2=up(90, 82)), scale2=[True]).alert.any()
    with pytest.raises(ValueError):
        v2(st, scale2=[True, False])


def test_signal_loss_does_not_alert():
    gap = lambda x: (lambda t: None if 150 <= t < 200 else x)
    assert not v2(stream(hr=gap(70), spo2=gap(97), rr=gap(15))).alert.any()


def test_causal():
    st = generate(7).stream
    t0 = 400
    m = st.t_avail <= t0
    act = st.activity.copy()
    act[:, t0 + 1:] = 0
    cut = Stream(P=st.P, T=st.T, pid=st.pid[m], var=st.var[m], t_meas=st.t_meas[m],
                 t_avail=st.t_avail[m], value=st.value[m], activity=act)
    a, b = v2(st), v2(cut)
    assert np.array_equal(a.alert[:, :t0 + 1], b.alert[:, :t0 + 1])
    assert np.array_equal(a.trace["confidence"][:, :t0 + 1], b.trace["confidence"][:, :t0 + 1])


def test_every_alert_is_explained():
    out = v2(generate(7).stream)
    ii, tt = np.nonzero(out.alert)
    assert len(ii)
    for i, t in zip(ii, tt):
        e = explain(out.trace, i, t)
        assert e["reglas"] and e["evidencias"] and e["confianza"]


def test_config_roundtrip_and_validation(tmp_path):
    d = DetConfigV2(k=3, w=4, lag=60)
    save_config(d, tmp_path / "c.json", nota="x")
    assert load_config(tmp_path / "c.json") == d
    with pytest.raises(ValueError):
        DetConfigV2(k=6, w=5)
