"""Parámetros de VitalCore.

Todos los valores numéricos citados en la Sección III del artículo viven aquí.
Los parámetros del *simulador* (SimConfig) y del *detector* (DetConfig) están
separados: el detector nunca lee SimConfig ni las etiquetas del escenario.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, replace
import json

# Orden canónico de variables. El índice se usa en todos los arreglos.
VARS = ("HR", "SPO2", "RR")          # FC, SpO2, FR
VAR_LABEL = {"HR": "FC", "SPO2": "SpO2", "RR": "FR"}
VAR_UNIT = {"HR": "lpm", "SPO2": "%", "RR": "rpm"}
HR, SPO2, RR = 0, 1, 2

# Tipos de defecto inyectados (etiqueta del generador, invisible al detector)
DEF_NONE, DEF_INVALID, DEF_DUP, DEF_DELAY, DEF_NOISY, DEF_ARTIFACT = 0, 1, 2, 3, 4, 5
DEFECT_NAMES = {
    DEF_NONE: "limpia",
    DEF_INVALID: "invalida",
    DEF_DUP: "duplicada",
    DEF_DELAY: "retrasada",
    DEF_NOISY: "ruidosa",
    DEF_ARTIFACT: "artefacto",
}

# Estados de calidad asignados por el detector
Q_VALID, Q_DOUBTFUL, Q_INVALID = 0, 1, 2
Q_NAMES = {Q_VALID: "valida", Q_DOUBTFUL: "dudosa", Q_INVALID: "invalida"}


@dataclass(frozen=True)
class SimConfig:
    """Generador de escenarios (Sección III-B)."""
    P: int = 20                      # pacientes por escenario
    T_hours: float = 12.0            # duración
    dt_min: int = 1                  # una lectura por variable y por minuto
    # Líneas base dentro de la banda 0 del NEWS2
    base_lo: tuple = (55.0, 96.0, 13.0)
    base_hi: tuple = (85.0, 99.0, 19.0)
    # Ruido AR(1): eps(t) = phi*eps(t-1) + eta(t); sd = desviación estacionaria
    phi: float = 0.8
    noise_sd: tuple = (2.5, 0.5, 0.8)
    noise_scale: float = 1.0         # multiplicador (análisis de sensibilidad)
    # Eventos
    n_evident: int = 3
    n_subtle: int = 2
    ev_dur: tuple = (60, 110)        # min, incluye rampas
    ramp_min: int = 10
    evident_spo2: tuple = (86.0, 90.0)   # nivel objetivo
    evident_hr: tuple = (133.0, 150.0)
    evident_rr: tuple = (26.0, 31.0)
    subtle_hr: tuple = (22.0, 32.0)      # desviaciones respecto a la base
    subtle_rr: tuple = (4.0, 7.0)
    subtle_spo2: tuple = (2.5, 4.5)      # puntos que baja
    subtle_scale: float = 1.0            # multiplicador (sensibilidad)
    # Escenario de estrés: eventos simultáneos (None = escenario estándar)
    overlap_events: bool = False
    # Actividad
    act_rate: float = 2.0            # episodios por paciente (media Poisson)
    act_dur: tuple = (10, 30)
    act_hr: tuple = (15.0, 35.0)
    act_rr: tuple = (3.0, 7.0)
    act_ramp: int = 3                # min de subida/bajada del efecto de actividad
    act_recall: float = 0.90         # fracción de episodios que el indicador reconoce
    # Defectos
    loss_rate: float = 1.5           # pérdidas de señal por paciente
    loss_dur: tuple = (8, 25)
    artifact_rate: float = 3.0       # artefactos de movimiento por paciente
    artifact_dur: tuple = (1, 3)
    p_invalid: float = 0.002
    p_dup: float = 0.003
    p_delay: float = 0.010
    delay_range: tuple = (6, 15)
    p_noisy: float = 0.004

    @property
    def T_min(self) -> int:
        return int(round(self.T_hours * 60))


@dataclass(frozen=True)
class DetConfig:
    """Control de calidad + detección + priorización (Secciones III-C a III-E)."""
    # Calidad
    valid_range: tuple = ((20.0, 250.0), (50.0, 100.0), (2.0, 60.0))
    tau_ret: int = 5                 # min, demora máxima aceptada
    jump_L: tuple = (20.0, 5.0, 6.0) # salto máximo respecto a válida reciente
    jump_lookback: int = 3           # min
    expected_interval: int = 1       # min; ausente si hueco > 3 * intervalo
    absent_factor: int = 3
    # Historial
    W: int = 30
    W_min: int = 10
    z_c: float = 3.5
    delta: tuple = (12.0, 2.5, 4.0)
    # Persistencia (calibrados con semillas 1-10)
    k: int = 3
    w: int = 4
    s_c: int = 2
    # Actividad
    M: tuple = (40.0, None, 8.0)     # márgenes para FC y FR
    # Pesos del puntaje S
    weights: tuple = (10.0, 20.0, 15.0, 25.0, 15.0)
    S_min: float = 50.0
    # Priorización / evaluación
    active_window: int = 10          # min que una alerta permanece activa en la lista

    def to_json(self) -> dict:
        return asdict(self)


# Esquemas evaluados: referencias, variantes acumuladas y VC
SCHEMES = ("R1", "R2", "+Calidad", "+Persistencia", "+Historial", "+Corroboracion", "VC")
SCHEME_LABEL = {
    "R1": "R1",
    "R2": "R2",
    "+Calidad": "+ Calidad",
    "+Persistencia": "+ Persistencia",
    "+Historial": "+ Historial",
    "+Corroboracion": "+ Corroboración",
    "VC": "+ Actividad (VC)",
}

# Malla de calibración: 6 pares (k, w) x 4 valores de S_min = 24 combinaciones
CALIB_KW = ((2, 3), (2, 4), (3, 4), (3, 5), (4, 5), (4, 6))
CALIB_SMIN = (40.0, 50.0, 60.0, 70.0)

DEV_SEEDS = tuple(range(1, 11))
TEST_SEEDS = tuple(range(101, 131))
STRESS_SEEDS = tuple(range(201, 231))
SENS_SEEDS = tuple(range(301, 331))

# Evaluación
TOL_MIN = 10          # tolerancia tras el fin del evento
EPISODE_GAP = 10      # alertas separadas por < 10 min forman un episodio


def det_with(det: DetConfig, **kw) -> DetConfig:
    return replace(det, **kw)


def sim_with(sim: SimConfig, **kw) -> SimConfig:
    return replace(sim, **kw)


def load_frozen(path) -> DetConfig:
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)["det_config"]
    # tuplas anidadas desde JSON
    for key in ("valid_range",):
        d[key] = tuple(tuple(x) for x in d[key])
    for key in ("jump_L", "delta", "M", "weights"):
        d[key] = tuple(d[key])
    return DetConfig(**d)
