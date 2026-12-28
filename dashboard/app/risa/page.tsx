'use client';

import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, LabelList } from 'recharts';
import { useJson } from '@/lib/simulation';
import { SCHEME_LABEL, fmt } from '@/lib/types';

interface Risa {
  source: string; patients: number; patient_hours: number; readings: number; nominal_interval_min: number; activity_hours: number;
  det_adaptation: Record<string, number>;
  quality_states: Record<string, number>;
  risa_flag_vs_vitalcore: Record<string, { n: number; no_valida: number }>;
  technical_declarations: { n: number; hours: number };
  schemes: Record<string, { episodes: number; episodes_per_patient_day: number; patients_with_alert: number }>;
  vc_episodes_with_r1_alert: { n: number; with_r1: number };
}

export default function RisaPage() {
  const r = useJson<Risa>('resultados/risa.json');
  const r2 = useJson<{ esquemas: Record<string, { episodios: number }> }>('resultados/v2/risa.json');
  if (!r || !r2) return <div className="card p-8 text-slate-500">Cargando…</div>;
  const v2 = r2.esquemas.V2.episodios;
  const data = [
    ...['R1', 'R2'].map((s) => ({ name: SCHEME_LABEL[s], ep: r.schemes[s].episodes, s })),
    { name: 'VitalCore V1', ep: r.schemes.VC.episodes, s: 'VC' },
    { name: SCHEME_LABEL.V2, ep: v2, s: 'V2' },
  ];
  const red = 1 - v2 / r.schemes.R1.episodes;
  return (
    <>
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Verificación externa con RISA</h1>
        <p className="text-sm text-slate-500 max-w-4xl">
          RISA Data V1.0 es un conjunto <b>sintético</b> publicado por los organizadores del hackathon HealthSignal LATAM, donde el equipo desarrolló el prototipo previo.
          Fue generado por terceros, de modo que <b>no comparte los supuestos del simulador de VitalCore</b>. No trae etiquetas de eventos accesibles, así que aquí no se mide sensibilidad:
          se mide la carga de alertas y el comportamiento del control de calidad, con los parámetros congelados (sin recalibrar).
        </p>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          ['Pacientes', r.patients.toLocaleString('es-PE'), 'observación hospitalaria'],
          ['Paciente-hora', Math.round(r.patient_hours).toLocaleString('es-PE'), `una lectura cada ${r.nominal_interval_min} min`],
          ['Lecturas FC/SpO2/FR', r.readings.toLocaleString('es-PE'), `${fmt(r.activity_hours, 0)} h con actividad moderada o alta`],
          ['Reducción de episodios', `${fmt(100 * red, 0)} %`, `V2 frente a R1 (${v2} y ${r.schemes.R1.episodes})`],
        ].map(([a, b, c]) => (
          <div key={a} className="card p-4">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">{a}</div>
            <div className="text-2xl font-extrabold">{b}</div>
            <div className="text-xs text-slate-500">{c}</div>
          </div>
        ))}
      </div>
      <div className="grid lg:grid-cols-2 gap-5">
        <section className="card p-5">
          <h2 className="font-bold mb-2">Episodios de alerta fisiológica</h2>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={data} layout="vertical" margin={{ left: 20, right: 40 }}>
              <CartesianGrid stroke="#f1f5f9" horizontal={false} />
              <XAxis type="number" fontSize={10} />
              <YAxis type="category" dataKey="name" width={130} fontSize={11} />
              <Tooltip />
              <Bar dataKey="ep" isAnimationActive={false}>
                {data.map((d) => <Cell key={d.s} fill={d.s === 'V2' ? '#0d9488' : '#94a3b8'} />)}
                <LabelList dataKey="ep" position="right" fontSize={11} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-xs text-slate-500">
            {r.vc_episodes_with_r1_alert.n - r.vc_episodes_with_r1_alert.with_r1} de {r.vc_episodes_with_r1_alert.n} episodios de la V1 no coinciden con ninguna alerta de R1:
            corresponden a cambios corroborados en varias variables sin que ninguna alcance el puntaje 3.
          </p>
        </section>
        <section className="card p-5">
          <h2 className="font-bold mb-2">Control de calidad frente a las marcas de RISA</h2>
          <table className="w-full text-sm">
            <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
              <tr><th className="text-left px-2 py-1.5">Marca de RISA</th><th>Lecturas</th><th>No válidas para VitalCore</th></tr>
            </thead>
            <tbody>
              {Object.entries(r.risa_flag_vs_vitalcore).map(([k, v]) => (
                <tr key={k} className="border-t border-slate-100">
                  <td className="px-2 py-1.5 font-mono text-xs">{k}</td>
                  <td className="text-center tabular-nums">{v.n.toLocaleString('es-PE')}</td>
                  <td className="text-center tabular-nums">{v.no_valida.toLocaleString('es-PE')} ({fmt(100 * v.no_valida / v.n, 1)} %)</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-xs text-slate-500 mt-2">
            VitalCore no lee estas marcas: decide solo con valores y tiempos. Las retransmisiones (duplicados) y las lecturas de baja señal quedan descartadas en su totalidad.
            Se declararon {r.technical_declarations.n} episodios de información insuficiente ({fmt(r.technical_declarations.hours, 1)} h).
          </p>
          <p className="text-xs text-slate-400 mt-2">
            Adaptación al muestreo de 20 min: ausencia &gt; 3 intervalos, salto respecto a una válida de hace ≤ 3 intervalos, episodios separados por ≥ 3 intervalos. W, k, w y S_min sin cambios.
          </p>
        </section>
      </div>
    </>
  );
}
