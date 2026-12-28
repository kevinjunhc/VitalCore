# CHANGELOG — cifras del artículo antes y después del código

Las cifras anteriores son las del handoff (§5.3). Las nuevas salen de
`python -m vitalcore.run_all` (archivos en `results/`). Si hubo diferencia, ganó el código.

## Calibración (semillas 1–10)
- Combinaciones con Sev ≥ 0,9: **18/24 → 12/24**.
- Parámetros elegidos: **k=3, w=4, S_min=50 → k=4, w=5, S_min=50**. En desarrollo: Sev 0,98 → 0,90 y FA 0,022 → 0,016.

## Reproducibilidad
- R = 30/30 (sin cambio). Lecturas por escenario: 41 831 → 41 875. Lecturas sin defecto: 97,7 % → 97,8 % (1 225 766 → 1 229 127).

## Tabla III — Calidad
| Defecto | Antes (iny./det.) | Ahora (iny./det.) | S_cal ahora |
|---|---|---|---|
| Inválida | 2 489 / 2 489 | 2 558 / 2 558 | 1,000 |
| Duplicada | 3 786 / 3 785 | 3 697 / 3 697 | 1,000 |
| Retrasada | 12 066 / 12 066 | 12 134 / 12 134 | 1,000 |
| Ruidosa | 10 834 / 10 764 | 4 983 / 4 943 | 0,992 (0,989–0,994) |
| Pérdida | 912, 878 declaraciones | 902, cubiertas por 869 declaraciones (+7 sin pérdida asociada) | 1,000 |

FP_cal: 184 (0,015 %) → **234/1 229 127 (0,019 %)**.

## Tabla IV — Esquemas (150 eventos)
| Esquema | Sev antes → ahora | FA antes → ahora | R mediana antes → ahora |
|---|---|---|---|
| R1 | 0,953 → 0,967 | 0,866 → 0,822 | 7 → 7 |
| R2 | 0,720 → 0,660 | 0,176 → 0,033 | 25 → 26 |
| + Calidad | 0,727 → **0,267** | 0,028 → 0,008 | 7 → 15,5 |
| + Persistencia | 0,720 → 0,760 | 0,023 → 0,024 | 8 → 8 |
| + Historial | 0,727 → 0,760 | 0,024 → 0,023 | 8 → 7 |
| + Corroboración | 0,927 → 0,873 | 0,095 → 0,089 | 8 → 7 |
| VC | 0,913 → **0,860** | 0,016 → 0,016 | 8 → 7 |

Por clase: VC detecta 90/90 evidentes y 47/60 → **39/60** sutiles. R1 detecta 53/60 → 55/60 sutiles. Con R1 restringido a las variables afectadas: 138/150 → 143/150.

## Tabla V — Diferencias pareadas
| | Antes | Ahora |
|---|---|---|
| ΔFA vs R1 | 0,850 (0,837; 0,863) | 0,806 (0,785; 0,827) |
| ΔSev vs R1 | −0,040 (−0,093; 0,020) | **−0,107 (−0,160; −0,053)**, Wilcoxon p = 0,0013 |
| ΔR vs R1 | 0,1 (−0,6; 0,8) | 0,1 (−0,9; 1,0) |
| ΔFA vs R2 | 0,160 (0,151; 0,169) | 0,017 (0,013; 0,022) |
| ΔSev vs R2 | 0,193 (0,120; 0,260) | 0,200 (0,133; 0,267) |
| ΔR vs R2 | −21,6 (−27,4; −16,2) | −22,5 (−27,9; −17,1) |

**Consecuencia:** frente a R1 **no se cumple el criterio (iii)** de no inferioridad, porque el límite inferior −0,160 queda por debajo de −0,10. Frente a R2 se cumplen los tres criterios. El artículo lo dice así, sin tocar el margen.

## Cifras nuevas (antes no existían o no tenían respaldo)
- OE4: C_mot = 7 206/7 206. Coherencia de la primera alerta: 126/129 (antes "99 %", sin respaldo). Auditoría independiente: 50/50 recálculos correctos.
- Estrés (semillas 201–230, P = 10/20/40, de 3 a 5 eventos simultáneos): tasa de inversión de R1 entre 0,11 y 0,24, y de VC entre 0,01 y 0,13.
- Sensibilidad (semillas 301–330): ver `results/sensibilidad.csv` y la Tabla de sensibilidad.
- RISA Data V1.0 (verificación externa sin etiquetas): 101 episodios con R1 → 17 con VC (−83 %).
