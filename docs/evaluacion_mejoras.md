# Evaluación del software y plan de mejoras (versión 2)

Diciembre de 2026. Parte de la evaluación del jurado, del informe entregado y de una revisión del código.
El software entregado **no se ha modificado**. Los experimentos están en `docs/exploracion_v2/`.

Semillas: exploración 1001–1030; validación 2001–2060, usadas una sola vez y con la variante ya fijada.
Las semillas oficiales de prueba (101–130) solo se usaron para diagnosticar R1, no para elegir nada.
Todo es simulación.

## 1. Hallazgos en el detector

### 1.1 La línea base se acostumbra al deterioro (grave)
La mediana usa las 30 lecturas anteriores e incluye las del propio evento. En los eventos sutiles, la desviación
se detecta en el 54 % de los minutos 10 a 19 y en solo el 3 % de los minutos 20 a 29.
Si el paciente empeora despacio, casi no se nota: con una subida de 60 min, la sensibilidad en sutiles es 0,53.

### 1.2 Una desviación corroborada no alcanza para alertar (grave)
Dos variables desviadas suman 0 + 20 + 15 = 35, por debajo de 50. Lo reconoce el informe (IV-D).

### 1.3 Una lectura dudosa puede silenciar una alerta real (medio)
La penalización de calidad (−15) baja de 50 a 35 un evento evidente de una sola variable.
Silencia el 7,9 % de los minutos con puntaje 3 persistente (443 de 5 590).
La duda sobre un dato debe mostrarse, no apagar la alerta: esa lectura ya se descartó.

### 1.4 Pacientes con SpO2 habitual de 88–92 % (grave para un uso real)
VC alerta casi sin parar: 0,43 episodios falsos por paciente-hora y 76 % de inversiones en la lista.
NEWS2 tiene una escala 2 de SpO2 para insuficiencia respiratoria hipercápnica confirmada; VitalCore no la incluye.

### 1.5 Artefactos largos (medio, sin resolver)
Con artefactos de 5 a 12 min, las falsas alertas suben de 0,015 a 0,13. La variante propuesta no lo corrige (0,16).

## 2. Hallazgo en la comparación con R1: hay que corregir el informe

El informe afirma (IV-D) que la ventaja de R1 «no se debe a coincidencias con sus falsas alertas». **Es incorrecto.**
La comprobación solo exigía que la alerta fuera de una variable afectada, pero los defectos también caen en esas variables.

| Semillas oficiales 101–130 | Sev | Sutiles | FA |
|---|---|---|---|
| R1, como se entregó | 0,967 | 55/60 | 0,822 |
| R1 contando solo lecturas genuinas | 0,760 | 24/60 | 0,026 |
| R1 con nuestro control de calidad | 0,760 | 24/60 | 0,031 |
| VC, como se entregó | 0,860 | 39/60 | 0,016 |

R1 suena tanto que acierta por azar: en pacientes **sin evento** alerta en el 78 % de ventanas iguales (semillas 1001–1030).
Es un análisis posterior: complementa el criterio (iii), no lo reemplaza. El incumplimiento reportado sigue en pie.

## 3. Variante propuesta

1. Línea base de 120 lecturas que ignora las últimas 30.
2. Alerta si una variable persiste (4 de 5) y su valor actual tiene puntaje 3.
3. Alerta si SpO2 y otra variable persisten a la vez.
4. Si solo cambian FC y FR, como al caminar, exige 9 de 10 lecturas.
5. La calidad deja de restar puntos y pasa a mostrarse como nivel de confianza.
6. La actividad se sigue descontando, con los mismos márgenes.

| 60 semillas nuevas (300 eventos) | Sev | Sutiles | FA | Retraso (min) |
|---|---|---|---|---|
| R1 | 0,950 | 0,875 | 0,818 | 7 |
| R1 con control de calidad | 0,757 | 0,392 | 0,031 | 7 |
| VC actual | 0,893 | 0,733 | 0,015 | 8 |
| **Variante** | **0,980** | **0,950** | **0,019** | 8 |

ΔSev de la variante frente a R1: **+0,030 (0,007; 0,053)**. Cumpliría el margen de −0,10.
ΔSev de VC actual frente a R1 en las mismas semillas: −0,057 (−0,097; −0,020).

### Fuera de las condiciones de diseño (15 semillas por escenario)
| Escenario | Sev VC → variante | FA VC → variante |
|---|---|---|
| Deterioro lento, 60 min | 0,81 → 1,00 | 0,018 → 0,026 |
| Deterioro lento, 120 min | 0,81 → 0,88 | 0,017 → 0,019 |
| Inicio brusco, 1 min | 0,91 → 0,99 | 0,019 → 0,024 |
| Mala calidad ×5 | 0,88 → 0,99 | 0,018 → 0,024 |
| Actividad ×3 | 0,92 → 0,99 | 0,062 → 0,085 |
| Artefactos de 5–12 min | 0,89 → 1,00 | 0,133 → 0,161 |
| SpO2 basal 88–92, con escala 2 | 1,00 → 0,92 | 0,429 → 0,021 |

En SpO2 basal baja, el 1,00 de VC no es mérito: alerta casi siempre.

**Límites.** El costo es algo más de falsas alertas. Simulador y detector siguen compartiendo supuestos, así que
0,98 no anticipa el resultado con pacientes. No se probó aún con RISA. Para reportarla hacen falta semillas nuevas.

## 4. Frente a soluciones existentes

| Solución | Qué hace | Qué nos falta |
|---|---|---|
| Philips IntelliVue Guardian | Puntaje automático, verifica cambios con nuevas mediciones, escalamiento configurable, lista de acción | Confirmar, atender y escalar alertas; puntajes configurables |
| Masimo Patient SafetyNet | Vigilancia continua; umbral de SpO2 y retardo de alarma | Comparar contra umbral con retardo, práctica común de la industria |
| eCART | Aprendizaje automático con historia clínica; AUROC 0,895 frente a 0,831 de NEWS2 en 362 926 atenciones | Más variables y datos reales. No es comparable con nuestras cifras |
| Umbrales adaptativos / COSMOS (salas quirúrgicas) | 0,45 a 0,6 alertas por paciente-día | Reportar también alertas por paciente-día. VC: 0,38 falsas/día en simulación |

Lo que VitalCore aporta: separa la alerta técnica de la fisiológica, explica cada alerta y se puede reproducir y auditar.
No se debe afirmar que supera a estos productos: no se han comparado con los mismos datos.

## 5. Observaciones del jurado que se resuelven con software

| Observación | Acción |
|---|---|
| Falla la no inferioridad frente a R1 | Variante de la sección 3 |
| R2 no es NEWS2 completo | Rotularlo siempre «referencia parcial basada en NEWS2». RISA trae temperatura y presión: se pueden agregar |
| Defectos generados por reglas conocidas | Escenarios fuera de distribución como parte del pipeline |
| Pos ≤ 3 no demuestra buen orden | Mostrar primero Inv y Pos ≤ n con eventos simultáneos |
| RISA no acredita sensibilidad | Probar con señales reales abiertas (VitalDB, quirófano) para calidad y carga de alertas |
| Faltan gráficos | Curva sensibilidad–falsas alertas, aporte por componente, intervalos frente al margen |
| Falta matriz por objetivo | Página OE–métrica–resultado–criterio–dictamen generada desde `results/` |

Título, objetivos, recomendaciones, APA 7 y anexos son cambios del documento, no del software.

## 6. Dashboard

- Abre a las 11:00 con la lista de prioridades vacía: la primera impresión no muestra lo que hace el sistema.
- No se puede marcar una alerta como vista o atendida, ni queda historial.
- El escenario elegido se pierde al recargar.
- Si falla la descarga de un escenario, queda en «Cargando…» para siempre.
- Reproduce resultados ya calculados; no procesa un archivo de lecturas nuevo.
- No tiene pruebas automáticas.

## 7. Orden propuesto

1. **Detector v2:** sección 3, escala 2 de SpO2 por paciente, pruebas y congelado con semillas nuevas.
2. **Evaluación:** R1 con calidad y con retardo como referencias, escenarios difíciles, gráficos y matriz por objetivo.
3. **Dashboard:** inicio en un momento con alertas, atender y escalar, tendencia, perfil del paciente, errores.
4. **Datos:** temperatura y presión de RISA; señales reales abiertas; artefactos largos.
5. **Informe:** corregir la afirmación de IV-D y actualizar cifras.

La versión entregada debe conservarse como v1 para que sus cifras sigan siendo reproducibles.

## Fuentes
- Edelson et al., 2024, JAMA Netw Open: https://pmc.ncbi.nlm.nih.gov/articles/PMC11544488
- Puntajes y monitoreo inalámbrico, JMIR 2023: https://pmc.ncbi.nlm.nih.gov/articles/PMC10500362/
- Umbrales adaptativos: https://www.researchgate.net/publication/349242988_Adaptive_threshold-based_alarm_strategies_for_continuous_vital_signs_monitoring
- Piloto COSMOS: https://digitalcommons.library.tmc.edu/cgi/viewcontent.cgi?article=2489&context=uthsph_docs
- Philips (material del fabricante): https://www.philips.co.uk/healthcare/clinical-solutions/intellivue-guardian-solution
- Masimo (material del fabricante): https://masimo.co.uk/safetynet y https://www.aami.org/docs/default-source/foundation/alarms/bit/2011horizons_evidence_based.pdf
- Escala 2 de NEWS2: https://pmc.ncbi.nlm.nih.gov/articles/PMC6817986
- VitalDB: https://physionet.org/content/vitaldb/1.0.0/

Se consultaron resúmenes de búsqueda, no los textos completos: verificar cada cifra antes de citarla en el informe.
