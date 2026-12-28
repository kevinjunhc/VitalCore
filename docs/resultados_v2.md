# Resultados de VitalCore v2

Generado por `python -m vitalcore.v2.run informe` desde `results/v2/`. No editar a mano.
Datos simulados; no demuestra beneficio clínico. R1 y R2 son referencias parciales basadas en NEWS2 (FC, SpO2 y FR).

Parámetros congelados: k=4, w=5, persistencia larga 9 de 10, línea base de 120 lecturas sin las últimas 30.
Prueba: semillas 3001–3060, 300 eventos.

## Matriz por objetivo específico
| OE | Métrica | Resultado | Criterio | Dictamen |
|---|---|---|---|---|
| OE1 | Semillas reproducibles | 60/60 | R = 1 | Cumple |
| OE2 | Defectos detectados | mínimo 0,991 (artefacto); falsos 0,017 % | Descriptivo | Reportado; los defectos siguen reglas conocidas |
| OE3 | Sensibilidad y retraso | 0,993; mediana 8 min | Se juzga en OE5 | Reportado |
| OE4 | Alertas con motivo | 21090/21090 | C_mot = 1 | Cumple |
| OE4 | Auditoría independiente | reglas 180/180, puntaje 180/180 | Coincidencia total | Cumple |
| OE4 | Orden con 3–5 eventos simultáneos (P = 20) | Pos ≤ n: 0,983; inversiones 0,052 | Descriptivo | Reportado |
| OE5 | ΔFA frente a R1 | 0,807 (0,796; 0,819) | IC > 0 | Cumple |
| OE5 | ΔR (min) frente a R1 | 0,17 (−0,54; 0,75) | IC sup. ≤ 5 | Cumple |
| OE5 | ΔSev frente a R1 | 0,050 (0,023; 0,077) | IC inf. ≥ −0,10 | Cumple |
| OE5 | ΔFA frente a R2 | 0,012 (0,009; 0,016) | IC > 0 | Cumple |
| OE5 | ΔR (min) frente a R2 | −19,33 (−22,74; −16,18) | IC sup. ≤ 5 | Cumple |
| OE5 | ΔSev frente a R2 | 0,330 (0,273; 0,390) | IC inf. ≥ −0,10 | Cumple |

## Esquemas y aporte de cada componente
| Esquema | Sev | Sutiles | FA por paciente-hora | FA por paciente-día | Retraso (min) | Inversiones |
|---|---|---|---|---|---|---|
| R1 | 0,943 | 0,858 | 0,831 | 19,95 | 7 | 0,207 |
| R2 | 0,663 | 0,667 | 0,036 | 0,87 | 23 | 0,057 |
| R1 con calidad y persistencia | 0,713 | 0,283 | 0,016 | 0,38 | 10 | 0,019 |
| R1 genuinas | 0,757 | 0,392 | 0,028 | 0,68 | 7 | 0,035 |
| VitalCore v1 | 0,890 | 0,725 | 0,017 | 0,42 | 8 | 0,084 |
| VitalCore v2 | 0,993 | 0,983 | 0,024 | 0,57 | 8 | 0,080 |
| sin línea base retardada | 0,917 | 0,792 | 0,024 | 0,58 | 8 | 0,063 |
| sin regla SpO2 corroborada | 0,900 | 0,750 | 0,023 | 0,55 | 8 | 0,081 |
| sin regla FC+FR | 0,957 | 0,892 | 0,012 | 0,28 | 8 | 0,051 |
| sin contexto de actividad | 0,993 | 0,983 | 0,090 | 2,15 | 8 | 0,299 |
| sin control de calidad | 0,997 | 0,992 | 0,045 | 1,08 | 8 | 0,117 |

![Balance](../results/v2/fig_balance.png)

![Componentes](../results/v2/fig_componentes.png)

## Diferencias pareadas (IC 95 %)
| Referencia | ΔFA (ref. − v2) | ΔSev (v2 − ref.) | ΔR (v2 − ref.) |
|---|---|---|---|
| R1 | 0,807 (0,796; 0,819) | 0,050 (0,023; 0,077) | 0,17 (−0,54; 0,75) |
| R2 | 0,012 (0,009; 0,016) | 0,330 (0,273; 0,390) | −19,33 (−22,74; −16,18) |
| R1 con calidad y persistencia | −0,008 (−0,010; −0,005) | 0,280 (0,240; 0,320) | −2,33 (−2,89; −1,89) |
| VitalCore v1 | −0,006 (−0,008; −0,004) | 0,103 (0,073; 0,137) | −0,08 (−0,45; 0,24) |

R1 alerta en el 80,3 % de ventanas equivalentes de pacientes sin evento; la v2, en el 4,2 %.

## Escenarios difíciles
| Escenario | Sev v1 | Sev v2 | FA R1 | FA v1 | FA v2 | ΔSev frente a R1 | Margen |
|---|---|---|---|---|---|---|---|
| Deterioro lento (60 min) | 0,833 | 0,980 | 0,786 | 0,015 | 0,023 | −0,013 (−0,040; 0,013) | Cumple |
| Deterioro lento (120 min) | 0,860 | 0,953 | 0,748 | 0,014 | 0,018 | −0,047 (−0,087; −0,013) | Cumple |
| Inicio brusco (1 min) | 0,927 | 0,973 | 0,821 | 0,016 | 0,024 | 0,027 (−0,013; 0,067) | Cumple |
| Defectos ×5 | 0,880 | 0,973 | 1,962 | 0,014 | 0,023 | −0,027 (−0,053; −0,007) | Cumple |
| Artefactos de 5–12 min | 0,920 | 0,980 | 0,810 | 0,128 | 0,156 | 0,033 (0,000; 0,073) | Cumple |
| Actividad ×3 | 0,927 | 0,980 | 0,867 | 0,063 | 0,081 | 0,007 (−0,020; 0,033) | Cumple |
| FC basal 90–110 | 0,967 | 0,980 | 0,887 | 0,022 | 0,030 | 0,000 (−0,027; 0,027) | Cumple |
| SpO2 basal 88–92, sin perfil | 1,000 | 1,000 | 0,440 | 0,447 | 0,417 | 0,000 (0,000; 0,000) | Cumple |
| SpO2 basal 88–92, con escala 2 | 1,000 | 1,000 | 0,440 | 0,447 | 0,021 | 0,000 (0,000; 0,000) | Cumple |

![Margen](../results/v2/fig_margen.png)

## Eventos simultáneos
| Pacientes | Pos ≤ n: R1 | R2 | R1c | v1 | v2 | Inversiones: R1 | R2 | R1c | v1 | v2 |
|---|---|---|---|---|---|---|---|---|---|---|
| 10 | 0,942 | 0,658 | 0,775 | 0,892 | 0,983 | 0,077 | 0,013 | 0,001 | 0,007 | 0,012 |
| 20 | 0,950 | 0,642 | 0,750 | 0,908 | 0,983 | 0,142 | 0,015 | 0,005 | 0,053 | 0,052 |
| 40 | 0,908 | 0,608 | 0,758 | 0,892 | 0,983 | 0,216 | 0,081 | 0,018 | 0,157 | 0,167 |

## Sensibilidad al simulador
| Cambio | Valor | Sev | FA | ΔSev frente a R1 | Margen |
|---|---|---|---|---|---|
| base | 20,00 | 0,980 | 0,024 | 0,020 (−0,020; 0,060) | Cumple |
| noise_scale | 0,50 | 0,993 | 0,025 | 0,047 (0,013; 0,087) | Cumple |
| noise_scale | 2,00 | 0,920 | 0,037 | −0,060 (−0,107; −0,013) | No cumple |
| phi | 0,60 | 0,980 | 0,025 | 0,020 (−0,020; 0,060) | Cumple |
| phi | 0,90 | 0,973 | 0,023 | 0,013 (−0,027; 0,053) | Cumple |
| loss_rate | 0,00 | 0,980 | 0,023 | 0,013 (−0,020; 0,053) | Cumple |
| loss_rate | 3,00 | 0,973 | 0,023 | 0,040 (0,000; 0,080) | Cumple |
| act_recall | 0,70 | 0,980 | 0,039 | 0,020 (−0,020; 0,060) | Cumple |
| act_recall | 1,00 | 0,980 | 0,016 | 0,020 (−0,020; 0,060) | Cumple |
| subtle_scale | 0,75 | 0,940 | 0,024 | 0,000 (−0,047; 0,047) | Cumple |
| subtle_scale | 1,25 | 1,000 | 0,025 | 0,027 (0,007; 0,053) | Cumple |

## Nivel de confianza
| Confianza | Episodios verdaderos | Episodios falsos |
|---|---|---|
| alta | 311 | 298 |
| media | 36 | 41 |
| verificar señal | 3 | 1 |

## RISA (sintético y sin etiquetas: solo carga de alertas)
| Esquema | Episodios | Pacientes con alerta | Episodios por paciente-día |
|---|---|---|---|
| R1 | 101 | 79 | 0,062 |
| R1 con calidad y persistencia | 2 | 2 | 0,001 |
| VitalCore v1 | 17 | 15 | 0,010 |
| VitalCore v2 | 22 | 17 | 0,014 |

Reglas que iniciaron los episodios de la v2: critico 4, spo2_corroborada 20.
