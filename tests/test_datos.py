"""Fase de datos: lectura de registros WFDB y puntos de NEWS2 añadidos."""
import numpy as np

from vitalcore.v2 import datos as d

HEA = """x 3 1 120 01:02:03 01/01/2100
x.dat 16 10(0)/bpm 16 0 700 0 0 HR
x.dat 16 1(0)/pm 16 0 0 0 0 RESP
x.dat 16 1(0)/% 16 0 0 0 0 %SpO2
"""


def test_encabezado_y_canales():
    h = d.parse_header(HEA)
    assert (h["n"], h["fs"], h["length"]) == (3, 1.0, 120)
    assert d.channels(h) == [0, 2, 1]


def test_ultimo_valor_del_minuto_y_vacios():
    a = np.zeros((120, 3), dtype="<i2")
    a[:, 0], a[:, 1], a[:, 2] = 700, 15, 97
    a[59, 0] = 800                 # último del minuto 0
    a[60:, 1] = 0                  # sin respiración en el minuto 1
    a[119, 2] = -32768             # vacío: vale el anterior
    h = d.parse_header(HEA)
    x = d.per_minute(a.tobytes(), h, d.channels(h))
    assert x.shape == (3, 2)
    assert x[0].tolist() == [80, 70] and x[1].tolist() == [97, 97]
    assert x[2, 0] == 15 and np.isnan(x[2, 1])
    st = d.to_stream(x)
    assert len(st) == 5 and st.value[st.var == 0].tolist() == [80, 70]


def test_registro_de_una_muestra_por_minuto():
    h = d.parse_header(HEA.replace("x 3 1 120", "x 3 0.0166666666667 3"))
    a = np.array([[700, 15, 97], [710, 16, 96], [720, 17, 95]], dtype="<i2")
    assert d.per_minute(a.tobytes(), h, d.channels(h))[0].tolist() == [70, 71, 72]


def test_puntos_news2_en_los_limites():
    assert d.temp_score([35.0, 35.1, 36.0, 36.1, 38.0, 38.1, 39.0, 39.1]).tolist() == [3, 1, 1, 0, 0, 1, 1, 2]
    assert d.sbp_score([90, 91, 100, 101, 110, 111, 219, 220]).tolist() == [3, 2, 2, 1, 1, 0, 0, 3]
