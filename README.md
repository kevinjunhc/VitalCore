# VitalCore

Feria y Concurso de Proyectos 2026-2, FIEE-UNI. Categoría 1A, TIC.
Kevin J. Huaripata Campos, César A. Caqui Vásquez y Piero A. Nuñez Jara.

Detector de deterioro de signos vitales que tiene en cuenta la calidad de las lecturas y el
contexto de actividad, comparado con alertas por umbral (R1, R2). Todo se evalúa con
**datos simulados** reproducibles por semilla. Como verificación externa de la carga de
alertas se usan además el conjunto sintético RISA Data V1.0 y 38 registros reales y públicos
de UCI (MIMIC-III). No hace afirmaciones clínicas y no debe usarse para atender pacientes.

| 60 escenarios simulados (300 eventos) | Eventos detectados | Falsas alertas por paciente-hora |
|---|---|---|
| R1: umbral individual | 94,3 % | 0,831 |
| VitalCore v1 | 89,0 % | 0,017 |
| **VitalCore v2** | **99,3 %** | **0,024** |

Con señales reales, la v2 emite 24,8 alertas por paciente-día (R1: 44,3). Es mucho más que en la simulación:
el resultado simulado no se traslada a pacientes reales. Detalle en `docs/resultados_datos.md`.

## Estructura
| Carpeta | Contenido |
|---|---|
| `vitalcore/` | Simulador, calidad, detector, evaluación, auditoría OE4, estrés, sensibilidad, RISA, informes |
| `tests/` | Pruebas de las propiedades que afirma el artículo (`python -m pytest -q`) |
| `config/frozen_params.json` | Parámetros congelados tras calibrar con las semillas 1–10 |
| `results/` | Todas las cifras del artículo (JSON/CSV), tablas `.tex` y la figura de sensibilidad |
| `dashboard/` | Interfaz web estática (Next.js) que reproduce los escenarios y muestra los resultados |
| `docs/` | `conformidad.md` (artículo frente a código) y la plantilla de revisión manual OE4 |
| `entregables/2do_entregable/` | Tablas del artículo entregado, que describe la v1 |
| `entregables/version_corregida/` | Informe corregido con la v2 (`generar.py` crea tablas, figuras y `.tex`) |
| `entregables/exposicion/` | Diapositivas sobre la plantilla de la FIEE (`generar_diapositivas.py`, requiere `python-pptx`) y guion |

## Datos
El repositorio no incluye los datos de terceros. Las pruebas y la evaluación simulada no los necesitan.
- **RISA Data V1.0** (sintético): lo entregó la organización de HealthSignal LATAM. Copie su contenido en `data/`.
- **MIMIC-III Waveform Database**: `python -m vitalcore.v2.datos reales` descarga de PhysioNet unos 28 MB en `data/externos/`.

## Reproducir todo
```powershell
pip install -r requirements.txt
python -m pytest -q
python -m vitalcore.run_all
```
`run_all` tarda unos 2 minutos. Calibra con las semillas de desarrollo (1–10), congela los
parámetros, evalúa con las de prueba (101–130), y corre el estrés (201–230), la sensibilidad
(301–330), la auditoría OE4 y RISA. Escribe `results/`, copia las tablas al artículo y
exporta los datos del dashboard. Dos ejecuciones dan archivos idénticos (ver
`results/manifest.json`).

Para compilar el artículo:
```powershell
cd entregables/2do_entregable; xelatex VitalCore_CFP2026-2.tex; xelatex VitalCore_CFP2026-2.tex
```

## Versión 2 del detector
La v1 es la que describe el artículo entregado y no cambia. La v2 vive en `vitalcore/v2/`, con parámetros
en `config/frozen_params_v2.json` y resultados en `results/v2/`.
```powershell
python -m vitalcore.v2.run todo
```
Tarda varios minutos y su última parte necesita RISA (también se puede ejecutar por etapas: `calibrar`, `prueba`, `robustez`, `sensibilidad`,
`informe`). Lea `docs/resultados_v2.md` (cifras y matriz por objetivo), `docs/protocolo_v2.md` (semillas y criterios)
y `docs/evaluacion_mejoras.md` (motivos de cada cambio). El dashboard
muestra la v2 y permite compararla con la v1. Para regenerar sus datos (también después de `run_all`):
```powershell
python -m vitalcore.v2.export_dashboard
```

Datos externos (temperatura y presión de RISA, y señales reales):
```powershell
python -m vitalcore.v2.datos risa
python -m vitalcore.v2.datos reales
python -m vitalcore.v2.datos informe
```

## Dashboard
```powershell
cd dashboard; npm install; npm run dev
```
Se abre en http://localhost:3000 (`npm run build` genera la versión estática en `dashboard/out`).
No necesita base de datos ni claves: lee los JSON de `dashboard/public/data`.
Atender y escalar alertas es un registro que se guarda solo en el navegador; no envía avisos ni cambia la
detección. Sus pruebas se ejecutan con `npm test`.

## Origen
Este software adapta la solución del hackathon (`healthsignal-risa`). Se eliminaron Supabase
y Gemini, y el motor de reglas se reescribió para que coincida con lo que describe el artículo.
Las semillas de prueba, estrés y sensibilidad nunca se usan para calibrar.
