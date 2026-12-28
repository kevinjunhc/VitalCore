"""Semillas, mallas y escenarios fijados en docs/protocolo_v2.md."""
from ..config import SimConfig

CALIB_SEEDS = tuple(range(1001, 1031))
TEST_SEEDS = tuple(range(3001, 3061))
STRESS_SEEDS = tuple(range(3101, 3131))
SENS_SEEDS = tuple(range(3201, 3231))
HARD_SEEDS = tuple(range(3301, 3331))

GRID_KW = ((3, 4), (3, 5), (4, 5), (4, 6))
GRID_LONG = ((7, 8), (9, 10), (13, 15), (18, 20))
GRID_BASE = ((60, 30), (120, 30), (120, 60))
SEV_STD, SEV_SLOW = 0.95, 0.90
MARGIN = -0.10

SLOW = dict(ramp_min=60, ev_dur=(180, 240))
LOW_SPO2 = dict(base_lo=(55.0, 88.0, 13.0), base_hi=(85.0, 92.0, 19.0),
                evident_spo2=(78.0, 83.0), n_evident=5, n_subtle=0)

# clave: (etiqueta, cambios del simulador, escala 2 en el perfil)
HARD = {
    "lento60": ("Deterioro lento (60 min)", SLOW, False),
    "lento120": ("Deterioro lento (120 min)", dict(ramp_min=120, ev_dur=(300, 360)), False),
    "brusco": ("Inicio brusco (1 min)", dict(ramp_min=1), False),
    "mala_calidad": ("Defectos ×5", dict(p_noisy=0.02, p_delay=0.05, artifact_rate=15.0), False),
    "artefactos": ("Artefactos de 5–12 min", dict(artifact_dur=(5, 12)), False),
    "actividad": ("Actividad ×3", dict(act_rate=6.0), False),
    "fc_alta": ("FC basal 90–110", dict(base_lo=(90.0, 96.0, 13.0), base_hi=(110.0, 99.0, 19.0)), False),
    "spo2_baja": ("SpO2 basal 88–92, sin perfil", LOW_SPO2, False),
    "spo2_baja_perfil": ("SpO2 basal 88–92, con escala 2", LOW_SPO2, True),
}


def sim(**kw) -> SimConfig:
    return SimConfig(**kw)
