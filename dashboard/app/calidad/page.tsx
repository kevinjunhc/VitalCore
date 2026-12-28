'use client';

import React, { useMemo } from 'react';
import { useJson, useSim } from '@/lib/simulation';
import { VARS, fmt } from '@/lib/types';

type Tri = [number, number, number];
interface QAgg {
  [k: string]: unknown;
  invalida: { injected: number; detected: number; S_cal: Tri };
  duplicada: { injected: number; detected: number; S_cal: Tri };
  retrasada: { injected: number; detected: number; S_cal: Tri };
  ruidosa: { injected: number; detected: number; S_cal: Tri };
  artefacto: { injected: number; detected: number; S_cal: Tri };
  perdida: { injected: number; covered: number; declarations: number; false_declarations: number; S_cal: Tri };
  FP_cal: { flagged: number; clean: number; rate: Tri };
  readings_per_scenario: number;
  clean_fraction: number;
}

const RULES = [
  ['Inválida', 'Fuera de rango plausible (FC 20–250 lpm, FR 2–60 rpm, SpO2 50–100 %) o duplica paciente, variable y hora de medición.'],
  ['Dudosa', 'Demora entre medición y disponibilidad > τ_ret = 5 min, o salto > L_v = (20 lpm, 5 %, 6 rpm) respecto a una válida de hace ≤ 3 min.'],
  ['Ausente', 'Tiempo desde la última lectura válida > 3 × intervalo esperado: alerta técnica e información insuficiente, nunca alerta fisiológica.'],
  ['Válida', 'Solo estas alimentan la línea base y la detección. Las dudosas quedan registradas para I_cal.'],
];

export default function Calidad() {
  const q = useJson<QAgg>('resultados/calidad.json');
  const { scenario: sc, t } = useSim();
  const live = useMemo(() => {
    if (!sc) return null;
    let valid = 0, doubtful = 0, invalid = 0;
    for (const p of sc.patients) for (const v of VARS) for (let k = 0; k <= t; k++) {
      const s = p.quality[v][k];
      if (s === 0) valid++; else if (s === 1) doubtful++; else if (s === 2) invalid++;
    }
    return { valid, doubtful, invalid, nominal: sc.P * 3 * (t + 1) };
  }, [sc, t]);

  return (
    <>
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">Calidad de datos (OE2)</h1>
        <p className="text-sm text-slate-500">La calidad se resuelve antes de cualquier interpretación fisiológica. Adaptado del protocolo de purificación del prototipo HealthSignal RISA, ahora causal y lectura a lectura.</p>
      </div>
      <div className="grid md:grid-cols-4 gap-4">
        {RULES.map(([k, d]) => (
          <div key={k} className="card p-4">
            <div className="font-bold">{k}</div>
            <p className="text-xs text-slate-500 mt-1">{d}</p>
          </div>
        ))}
      </div>
      {live && sc && (
        <section className="card p-5">
          <h2 className="font-bold mb-3">Escenario actual hasta t = {t} min</h2>
          <div className="flex h-8 rounded-lg overflow-hidden text-[11px] font-bold text-white">
            {([['valid', 'bg-teal-600', 'válidas'], ['doubtful', 'bg-orange-500', 'dudosas'], ['invalid', 'bg-fuchsia-700', 'inválidas']] as const).map(([k, c, l]) => {
              const n = live[k];
              const tot = live.valid + live.doubtful + live.invalid;
              const pct = (100 * n) / Math.max(1, tot);
              return <div key={k} className={`${c} flex items-center justify-center`} style={{ width: `${Math.max(pct, n ? 4 : 0)}%` }} title={`${l}: ${n}`}>{pct > 8 ? `${l} ${n}` : n}</div>;
            })}
          </div>
          <p className="text-xs text-slate-500 mt-2">Lecturas nominales: {live.nominal.toLocaleString('es-PE')} · recibidas por minuto de medición: {(live.valid + live.doubtful + live.invalid).toLocaleString('es-PE')} (la diferencia corresponde a pérdidas de señal).</p>
        </section>
      )}
      {q && (
        <section className="card p-5">
          <h2 className="font-bold mb-1">Detección de defectos inyectados (30 semillas de prueba)</h2>
          <p className="text-xs text-slate-500 mb-3">Promedio de {Math.round(q.readings_per_scenario).toLocaleString('es-PE')} lecturas por escenario; {fmt(100 * q.clean_fraction, 1)} % sin defecto inyectado.</p>
          <table className="w-full text-sm">
            <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
              <tr><th className="text-left px-2 py-1.5">Defecto</th><th>Inyectados</th><th>Detectados</th><th>S_cal (IC 95 % Wilson)</th></tr>
            </thead>
            <tbody>
              {(['invalida', 'duplicada', 'retrasada', 'ruidosa', 'artefacto'] as const).map((k) => (
                <tr key={k} className="border-t border-slate-100">
                  <td className="px-2 py-1.5 capitalize">{k === 'artefacto' ? 'Artefacto de movimiento*' : k}</td>
                  <td className="text-center tabular-nums">{q[k].injected.toLocaleString('es-PE')}</td>
                  <td className="text-center tabular-nums">{q[k].detected.toLocaleString('es-PE')}</td>
                  <td className="text-center tabular-nums">{fmt(q[k].S_cal[0])} ({fmt(q[k].S_cal[1])}–{fmt(q[k].S_cal[2])})</td>
                </tr>
              ))}
              <tr className="border-t border-slate-100">
                <td className="px-2 py-1.5">Pérdida de señal</td>
                <td className="text-center tabular-nums">{q.perdida.injected}</td>
                <td className="text-center tabular-nums">{q.perdida.covered} <span className="text-xs text-slate-400">({q.perdida.declarations} declaraciones; {q.perdida.false_declarations} sin pérdida)</span></td>
                <td className="text-center tabular-nums">{fmt(q.perdida.S_cal[0])} ({fmt(q.perdida.S_cal[1])}–{fmt(q.perdida.S_cal[2])})</td>
              </tr>
            </tbody>
          </table>
          <p className="text-sm mt-3">
            Falsos positivos: {q.FP_cal.flagged} de {q.FP_cal.clean.toLocaleString('es-PE')} lecturas limpias marcadas como defectuosas
            (FP_cal = {fmt(100 * q.FP_cal.rate[0], 3)} %; IC 95 %: {fmt(100 * q.FP_cal.rate[1], 3)}–{fmt(100 * q.FP_cal.rate[2], 3)} %).
          </p>
          <p className="text-[11px] text-slate-400 mt-1">*Los artefactos no son un tipo de defecto de la Tabla III; se muestran como información adicional.</p>
        </section>
      )}
    </>
  );
}
