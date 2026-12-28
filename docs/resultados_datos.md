# Resultados de la fase de datos

Generado por `python -m vitalcore.v2.datos informe`. Protocolo: `docs/protocolo_datos.md`.

## A. Señales reales abiertas (MIMIC-III, UCI, adultos)

38 registros, 807 paciente-horas. Se eligieron 40 y se excluyeron 2 por poca cobertura.
Sin etiquetas: es **carga de alertas**, no aciertos ni falsas alertas.

| Esquema | Episodios | Registros con alerta | Por paciente-día | Mediana por día |
|---|---|---|---|---|
| R1 | 1488 | 38 | 44,3 | 37,4 |
| R1 con calidad y persistencia | 409 | 34 | 12,2 | 7,4 |
| R2 | 799 | 34 | 23,8 | 10,3 |
| VitalCore v1 | 978 | 37 | 29,1 | 18,5 |
| VitalCore v2 | 833 | 37 | 24,8 | 16,1 |

R1 menos v2: 19,5 alertas por paciente-día (IC 95 % 14,4; 25,3), 44 % menos.
Lecturas: 97,6 % válidas, 2,4 % dudosas, 0,02 % inválidas. Horas con alguna variable ausente: 57,5.
Reglas que iniciaron episodios de la v2: critico 767, fc_fr_sostenida 17, spo2_corroborada 80.

**Lectura honesta.** La v2 alerta 24,8 veces por paciente-día; en la simulación, 0,57 falsas. La cifra simulada **no se traslada** a pacientes reales de UCI: están graves, muchos viven con valores de 3 puntos y hacen falta límites por paciente, silencio tras atender y etiquetas clínicas.

## B. Temperatura y presión de RISA (sintético)

19430 momentos evaluables en 255 atenciones. Criterio: total ≥ 5 o alguna variable con 3 puntos.

| Variables | Momentos | Atenciones |
|---|---|---|
| FC, SpO2, FR | 16 | 12 |
| Más temperatura y presión | 262 | 36 |

246 momentos solo se ven con cinco variables; 242 tienen presión sistólica de 3 puntos y 0 temperatura de 3 puntos.
Conclusión: con FC, SpO2 y FR, R1 y R2 son referencias parciales. Agregar la presión es la primera ampliación recomendada.

## C. Artefactos largos

Sin resolver: limitación declarada y trabajo futuro (ver el protocolo).
