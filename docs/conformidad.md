# Conformidad del código con el artículo (T1)

Compara cada afirmación técnica de `VitalCore_CFP2026-2.tex` con el código del paquete
`vitalcore/`. Si no coincidían, se corrigió el artículo para que diga lo que el código hace
("gana el código"). Todas las cifras salen de `results/`, que genera `python -m vitalcore.run_all`.

## 1. Especificación (handoff §4) frente al código

| Elemento del artículo | Implementación | Estado |
|---|---|---|
| 20 pacientes, 12 h, 1 lectura/min por variable (FC, SpO2, FR) | `config.py` `SimConfig` (P=20, T=720) | Conforme |
| Ruido AR(1) con φ = 0,8, varianza estacionaria fija | `simulator.py` `generate`: `innov_sd = sd·√(1−φ²)` | Conforme |
| 3 eventos evidentes + 2 sutiles por escenario, de 60–110 min, rampa 10 min | `simulator.py` `_envelope`, `generate` | Conforme |
| La media de un evento sutil queda fuera de la banda 3 de NEWS2 | Los deltas sutiles se recortan (FC ≤ 130, FR ≤ 24, SpO2 ≥ 92). Prueba `test_subtle_mean_outside_band3` | Conforme (detalle añadido en III-B) |
| Actividad: 2 episodios/pac., 10–30 min, FC +15–35, FR +3–7, indicador reconoce 90 % | `generate`, `act_recall = 0.9` | Conforme. **Añadido:** rampa de 3 min en la actividad (sin ella el salto escalón marcaba lecturas limpias como dudosas); el artículo ya lo dice |
| Valores enteros, como un monitor real | `generate` redondea | Conforme (añadido en III-B) |
| Defectos: inválida, duplicada, retrasada 6–15 min, ruidosa, pérdida 8–25 min | `generate` (tasas en `SimConfig`) | Conforme |
| Inválida: fuera de rango fisiológico | `quality.py` `assess`, `out_rng` | Conforme |
| Duplicada: mismo paciente, variable e instante de medida | `assess` | Conforme |
| Dudosa: demora > τ_ret = 5 min o salto > L_v = (20, 5, 6) respecto a la última lectura válida de hace ≤ 3 min | `assess`, `late`, `jump_lookback = 3` | Conforme |
| Ausente: sin lectura válida en más de 3× el intervalo esperado → alerta técnica e información insuficiente | `quality.py` `absence`, `declarations` | Conforme. Prueba `test_signal_loss_is_technical_not_physiological` |
| Línea base robusta (mediana/MAD) en ventana de 30 min, mínimo 10 lecturas válidas, z_c = 3,5 | `detector.py` `_robust_baseline`, `prepare` | Conforme |
| Desviación sostenida δ_v = (12, 2,5, 4) | `prepare` | Conforme |
| Persistencia: k de las últimas w lecturas | `detector.py` `_rolling_count`, `run_scheme` | Conforme |
| Puntaje S = 10·s_max + 20·I_per + 15·min(c, 2) − 25·I_act − 15·I_cal; alerta si I_per y S ≥ S_min | `run_scheme` | Conforme. Pruebas `test_single_var_score2_never_alerts_score3_does` y `test_two_vars_score2_alert_by_corroboration` |
| Contexto de actividad: descuento si FC/FR suben ≤ M_v = (40, –, 8) y SpO2 no persiste | `run_scheme` (`I_act`) | Conforme. Prueba `test_activity_discount` |
| Lista de prioridad: pacientes con alerta en los últimos 10 min, orden por S y luego por inicio | `evaluation.py` `priority_ranks` | Conforme |
| Causalidad: en t solo se usan lecturas con t_avail ≤ t | `assess` y `prepare` procesan en orden de llegada | Conforme. Prueba `test_causality_prefix_invariance` |
| Detección de evento: alerta entre el inicio y el fin + 10 min | `evaluation.py` `evaluate`, `TOL_MIN = 10` | Conforme |
| Episodios de falsa alerta: alertas separadas por < 10 min forman uno | `EPISODE_GAP = 10` | Conforme |
| Wilson, bootstrap 10 000, Wilcoxon | `evaluation.py` `wilson`, `bootstrap_mean_ci`, `wilcoxon_p` | Conforme. Prueba `test_wilson_known_value` |
| Calibración solo con semillas de desarrollo 1–10 | `experiments.py` `calibrate`; `run_all` usa `DEV_SEEDS` | Conforme. Las semillas 101–130 (prueba), 201–230 (estrés) y 301–330 (sensibilidad) nunca se usan para calibrar |
| Criterios (i)–(iii) con margen −0,10 | `run_all.py` `criteria` | Conforme. Sin cambios en el margen |

## 2. Puntos marcados con `\verificar{}` (handoff §5.1)

| # | Afirmación | Resolución |
|---|---|---|
| A | Las variantes acumuladas parten de R2 | **Confirmado, con una precisión.** `+Calidad` aplica la regla de R2 (puntaje NEWS2 de la variable ≥ 3 o suma ≥ 5) **solo a lecturas válidas**. Desde `+Persistencia` en adelante la alerta la decide el puntaje S. Ver `SCHEME_COMPONENTS` en `detector.py`. El texto de III-F lo describe así |
| B | Qué calcula `I_cal` | **Aclarado.** I_cal = 1 si alguna variable que persiste tuvo una lectura dudosa (descartada) entre sus w últimas lecturas (`ical_v` en `run_scheme`). La ec. (2) y III-D lo dicen así |
| C | Existe un módulo de visualización | **Confirmado.** `dashboard/` (Next.js, exportación estática) muestra la lista de prioridad, la evolución por paciente con la traza de S, la calidad y la evaluación. Solo lee los JSON de `results/`: no interviene en la detección ni en la evaluación |
| D | Búsqueda de antecedentes | **Resuelto.** La búsqueda se hizo en ALICIA (CONCYTEC) en diciembre de 2026. El texto ahora cita los dos trabajos relacionados que aparecieron (Rodríguez Riveros 2025; Vásquez Uriarte 2024) y ya no menciona Google Académico ni SciELO Perú, porque en ellos no se buscó |

## 3. Cifras dudosas (handoff §5.2)

| Cifra | Resolución |
|---|---|
| "99 % de primeras alertas coherentes" | Lo calcula ahora `evaluation.first_alert_coherence`: **126/129** eventos detectados por VC (`results/oe4.json`) |
| C_mot = 100 % | Calculado: **7 206/7 206** minutos de alerta tienen al menos un motivo (`results/oe4.json`) |
| p de Wilcoxon | Las calcula `evaluation.wilcoxon_p` (`results/diferencias.json`). El texto usa esas cifras |
| IC de Wilson de la Tabla IV y de FP_cal | Los regenera el código (`results/esquemas.csv`, `results/calidad.json`) |
| Pérdidas cubiertas por intervalo | Se comprueba minuto a minuto: 12 002/12 002 minutos tras la gracia están cubiertos (`results/calidad.json`, `perdida`) |

## 4. Decisiones de diseño tomadas al escribir el código

- **Rejilla de calibración:** (k, w) ∈ {(2,3), (2,4), (3,4), (3,5), (4,5), (4,6)} × S_min ∈ {40, 50, 60, 70} = 24 combinaciones (`CALIB_KW`, `CALIB_SMIN`). Regla: entre las combinaciones con Sev ≥ 0,9 en desarrollo, la de menor FA. Resultado congelado en `config/frozen_params.json`.
- **Auditoría OE4:** `audit.py` recalcula S en Python puro, sin numpy y sin el detector, para 25 alertas verdaderas y 25 falsas (muestreo con semilla 2026). 50/50 coinciden.
- **Verificación externa (RISA Data V1.0):** son datos sintéticos de terceros sin etiquetas de evento. Solo se mide la carga de alertas. Los parámetros en minutos se escalan por el muestreo de 20 min (`risa.py`).
- **Determinismo:** las salidas no llevan marcas de tiempo. Dos ejecuciones completas producen archivos idénticos byte a byte (`results/manifest.json` guarda los hashes).
