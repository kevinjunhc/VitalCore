# Protocolo de evaluación de VitalCore v2

Escrito **antes** de calibrar y de generar las semillas de prueba. El diseño de las reglas viene de la
exploración descrita en `evaluacion_mejoras.md`. La v1 y sus resultados no se modifican.

## Semillas
| Uso | Semillas | Regla |
|---|---|---|
| Calibración | 1001–1030 | Ya usadas en la exploración: sirven solo para elegir parámetros |
| Prueba | 3001–3060 | Una sola evaluación, con parámetros congelados |
| Eventos simultáneos | 3101–3130 | P = 10, 20 y 40; de 3 a 5 eventos |
| Sensibilidad al simulador | 3201–3230 | La misma malla que la v1 |
| Escenarios difíciles | 3301–3330 | Definidos en `vitalcore/v2/protocol.py` |

## Calibración
- Malla de 48 combinaciones: (k, w) ∈ {(3,4), (3,5), (4,5), (4,6)}; persistencia larga ∈ {(7,8), (9,10), (13,15), (18,20)};
  línea base (W, retardo) ∈ {(60,30), (120,30), (120,60)}.
- Se calibra con el escenario estándar y con el de deterioro lento (subida de 60 min).
- Regla: la menor FA promedio de ambos entre las combinaciones con Sev ≥ 0,95 en el estándar y ≥ 0,90 en el lento;
  desempate por menor retraso mediano en el estándar.
- El resto se fija por diseño, con los valores de la v1.

## Criterios principales
Los mismos de la v1, frente a R1 y R2, con IC de 95 % por bootstrap pareado (10 000 remuestreos):
1. El IC de ΔFA excluye el cero a favor de v2.
2. El límite superior de ΔR no supera w · Δt.
3. El límite inferior de ΔSev no es menor que −0,10.

La hipótesis se respalda solo si se cumplen los tres frente a ambas referencias.

## Análisis secundarios (descriptivos, sin dictamen)
- Frente a **R1c**: R1 con el control de calidad de VitalCore y la persistencia k de w. Es una referencia más exigente,
  parecida al retardo de alarma que se usa en la industria. Con ella puede no haber ventaja en FA.
- Frente a la v1.
- Detección de R1 contando solo lecturas genuinas.
- Aporte de cada componente, quitándolos de uno en uno.
- Escenarios difíciles, eventos simultáneos, sensibilidad y RISA.
- Nivel de confianza: qué fracción de alertas verdaderas y falsas queda en cada nivel.

El escenario de SpO2 basal baja usa solo eventos evidentes: el simulador recorta los sutiles en 92 %, y con una
basal de 88 a 92 % eso anularía la caída.

Se reporta todo, se cumpla o no.
