# Protocolo de la fase de datos

Escrito el 27/12/2026, **antes** de calcular ninguna alerta con estos datos. El detector v2 no cambia:
se usa `config/frozen_params_v2.json` tal como está. Nada de esta fase puede usarse para ajustarlo.

## A. Señales reales abiertas
- Fuente: MIMIC-III Waveform Database v1.0 (PhysioNet, acceso abierto), registros *numerics* de adultos en UCI, desidentificados.
- Selección sin mirar señales: lista `RECORDS-adults` cruzada con `RECORDS-numerics`, recorrida a paso fijo (cada 397 registros).
  Entran los primeros 40 con FC, SpO2 y FR en el encabezado, al menos 8 h de duración y archivo de hasta 4 MB.
- Se usan las primeras 24 h. Una lectura por minuto: el último valor del minuto. Cero o vacío significa «sin lectura».
- Se excluye un registro si alguna de las tres variables tiene lectura en menos de la mitad de los minutos. Se informa cuántos.
- Se mide: calidad de las lecturas, episodios de alerta por paciente-día (separados por al menos 3 min) y tiempo sin información.
- **No se mide** sensibilidad ni falsas alertas: no hay etiquetas. Son pacientes de UCI, así que muchas alertas pueden ser correctas.
- Sin contexto de actividad ni perfil de SpO2 (no están en la fuente).

## B. Temperatura y presión de RISA (sintético)
- Pregunta: ¿cuánto deja de ver una referencia que solo usa FC, SpO2 y FR?
- Puntos de NEWS2. Temperatura: ≤35,0 → 3; 35,1–36,0 → 1; 36,1–38,0 → 0; 38,1–39,0 → 1; ≥39,1 → 2.
  Presión sistólica: ≤90 → 3; 91–100 → 2; 101–110 → 1; 111–219 → 0; ≥220 → 3.
- En cada medición de presión se toma el último valor de las otras variables, con antigüedad máxima de 60 min.
- Se cuentan los momentos con total ≥ 5 o con alguna variable en 3 puntos, con 3 y con 5 variables.
- Siguen faltando conciencia y oxígeno suplementario: tampoco es NEWS2 completo. Es descriptivo y no entra al detector.

## C. Artefactos largos
- La v2 no los resuelve: 0,156 falsas alertas por paciente-hora con artefactos de 5 a 12 min.
- Corregirlo exige otro detector, otra calibración y semillas nuevas. Se declara como limitación y trabajo futuro.
