import React from 'react';

const STAGES = [
  ['Simulador multipaciente', 'vitalcore/simulator.py', 'Reloj común Δt = 1 min, semilla por escenario, eventos etiquetados y defectos en posiciones conocidas.'],
  ['Calidad de datos', 'vitalcore/quality.py', 'Válida, dudosa, inválida o ausente; alerta técnica separada.'],
  ['Análisis individual', 'vitalcore/v2/detector.py', 'Puntaje NEWS2, desviación respecto al valor habitual y persistencia.'],
  ['Análisis conjunto y actividad', 'vitalcore/v2/detector.py', 'Reglas entre signos y contexto de actividad.'],
  ['Priorización trazable', 'vitalcore/evaluation.py', 'Lista ordenada por puntaje, con las reglas y evidencias de cada alerta.'],
  ['Evaluador', 'vitalcore/evaluation.py · v2/run.py', 'Único módulo que ve las etiquetas.'],
  ['Visualización', 'dashboard/', 'Este tablero: lee JSON exportados; no detecta ni evalúa.'],
];

export default function Acerca() {
  return (
    <>
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Acerca de VitalCore</h1>
        <p className="text-sm text-slate-500 max-w-4xl">
          VitalCore: simulación y evaluación de alertas fisiológicas y priorización de pacientes en salas de observación del Perú frente a umbrales NEWS2.
          Feria y Concurso de Proyectos 2026-2, FIEE-UNI, Categoría 1A (TIC). Autores: Kevin J. Huaripata Campos, César A. Caqui Vásquez y Piero A. Nuñez Jara.
        </p>
      </div>
      <section className="card p-5">
        <h2 className="font-bold mb-3">Arquitectura implementada</h2>
        <ol className="grid md:grid-cols-2 gap-3">
          {STAGES.map(([n, f, d], i) => (
            <li key={n} className="rounded-xl border border-slate-200 p-3">
              <div className="text-[11px] font-bold text-teal-700">{i + 1}. {f}</div>
              <div className="font-semibold">{n}</div>
              <div className="text-xs text-slate-500">{d}</div>
            </li>
          ))}
        </ol>
      </section>
      <div className="grid md:grid-cols-2 gap-5">
        <section className="card p-5 text-sm space-y-2">
          <h2 className="font-bold">Cuándo alerta la V2</h2>
          <ul className="list-disc pl-5 space-y-1">
            <li>Un signo se mantiene alterado (4 de 5 lecturas) y ahora tiene puntaje 3 del NEWS2.</li>
            <li>SpO2 y otro signo se mantienen alterados a la vez.</li>
            <li>FC y FR se mantienen alteradas en 9 de 10 lecturas y la actividad no lo explica.</li>
          </ul>
          <p>«Alterado» es puntaje 2 o más, o un cambio claro respecto al valor habitual del paciente. Ese valor ignora las últimas 30 lecturas, para no acostumbrarse a un deterioro en curso.</p>
          <p>El puntaje solo ordena la lista: 10 × mayor NEWS2 + 20 + 15 × otros signos alterados (máximo 2).</p>
          <p className="text-slate-600">La atención y el escalamiento son un registro local del tablero. No envían avisos ni cambian la detección.</p>
        </section>
        <section className="card p-5 text-sm space-y-2">
          <h2 className="font-bold">Puntaje de la V1 (informe entregado)</h2>
          <p className="font-mono text-xs bg-slate-50 border border-slate-200 rounded-lg p-3">S = 10·s_max + 20·I_per + 15·min(c, 2) − 25·I_act − 15·I_cal</p>
          <p>Se emite alerta fisiológica si I_per = 1 y S ≥ S_min. Una sola variable alerta solo si alcanza el puntaje 3 del NEWS2 (30 + 20 = 50); el historial individual contribuye solo si otra variable lo corrobora.</p>
        </section>
        <section className="card p-5 text-sm space-y-2">
          <h2 className="font-bold">Antecedente: prototipo HealthSignal RISA</h2>
          <p>Este tablero se adaptó del prototipo que el equipo construyó en el hackathon HealthSignal LATAM (Next.js, Recharts, Supabase y Gemini). Para la feria:</p>
          <ul className="list-disc pl-5 text-slate-600 space-y-1">
            <li>se reemplazó la base de datos Supabase por archivos JSON generados por el núcleo Python;</li>
            <li>se retiró el componente de IA generativa (no es necesario para la detección ni para el aporte principal);</li>
            <li>las reglas del motor previo (umbral, tendencia z con piso absoluto, descuento por actividad, corroboración, hueco de datos) se reformularon como un detector causal con calibración y evaluación reproducible;</li>
            <li>el conjunto sintético RISA se usa solo como verificación externa de carga de alertas.</li>
          </ul>
        </section>
      </div>
      <section className="card p-5 text-sm bg-amber-50 border-amber-200">
        <h2 className="font-bold mb-1">Alcance</h2>
        <p>VitalCore es un prototipo académico y estrictamente computacional. Los pacientes que muestra son simulados; la página de evaluación añade una verificación con registros públicos y desidentificados. No se conecta a equipos médicos, no es un dispositivo médico, no emite diagnósticos y sus resultados no constituyen una validación clínica. La interpretación clínica y las decisiones de atención corresponden al personal de salud.</p>
      </section>
    </>
  );
}
