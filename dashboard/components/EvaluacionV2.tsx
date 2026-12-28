'use client';

import React from 'react';
import { CheckCircle2, MinusCircle, XCircle } from 'lucide-react';
import { useJson } from '@/lib/simulation';
import { fmt } from '@/lib/types';

type Tri = [number, number, number];
interface Diff { mean: number; lo: number; hi: number }
interface Agg { Sev: Tri; FA_mean: number; FA_dia: number; delay: Tri; inversion_rate: number; by_class: Record<string, { Sev: Tri }> }
interface Prueba {
  semillas: [number, number];
  esquemas: Record<string, Agg>;
  diferencias: Record<string, Record<'dFA' | 'dSev' | 'dR', Diff>>;
  azar: Record<string, number>;
}
type Row = Record<'OE' | 'Métrica' | 'Resultado' | 'Criterio' | 'Dictamen', string>;
type Dif = Record<string, { etiqueta: string; esquemas: Record<string, { Sev: Tri; FA: number }>; dSev_R1: Diff }>;
type Sim = Record<string, Record<string, { Pos_n: number; Inv: number }>>;
interface Sens { etiqueta: string; param: string; valor: number; Sev: number; FA: number; dSev: number; dSev_lo: number; dSev_hi: number }

interface Reales {
  paciente_horas: number;
  seleccion: { usados: string[] };
  esquemas: Record<string, { episodios: number; por_paciente_dia: number; mediana_por_dia: number }>;
}

const NAMES: Record<string, string> = { V2: 'VitalCore V2', V1: 'VitalCore V1', R1: 'R1', R2: 'R2', R1c: 'R1 con calidad y persistencia' };
const ORDER = ['R1', 'R2', 'R1c', 'V1', 'V2'];
const TEAL = '#0d9488', GRAY = '#64748b', INK = '#0f172a', LINE = '#e2e8f0';
const TH = 'px-2 py-1.5 font-semibold';

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="card p-5"><h2 className="text-lg font-extrabold mb-3">{title}</h2>{children}</section>;
}

function Verdict({ text }: { text: string }) {
  if (text === 'Cumple') return <span className="chip bg-emerald-50 border-emerald-200 text-emerald-800"><CheckCircle2 className="h-3 w-3 mr-1" />Cumple</span>;
  if (text === 'No cumple') return <span className="chip bg-red-50 border-red-200 text-red-700"><XCircle className="h-3 w-3 mr-1" />No cumple</span>;
  return <span className="inline-flex items-center text-xs text-slate-600"><MinusCircle className="h-3 w-3 mr-1 shrink-0" />{text}</span>;
}

/** Eventos detectados frente a falsas alertas, en escala logarítmica. */
function Balance({ E }: { E: Record<string, Agg> }) {
  const W = 560, H = 300, L = 52, R = 14, T = 14, B = 44;
  const x = (v: number) => L + ((Math.log10(v) + 2) / 2.1) * (W - L - R);
  const y = (v: number) => T + ((1 - v) / 0.45) * (H - T - B);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Eventos detectados frente a falsas alertas por esquema. Los valores están en la tabla.">
      {[0.6, 0.7, 0.8, 0.9, 1].map((v) => (
        <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke={LINE} /><text x={L - 8} y={y(v) + 4} textAnchor="end" fontSize="12" fill="#475569">{v * 100} %</text></g>
      ))}
      {[0.01, 0.03, 0.1, 0.3, 1].map((v) => <text key={v} x={x(v)} y={H - B + 18} textAnchor="middle" fontSize="12" fill="#475569">{String(v).replace('.', ',')}</text>)}
      <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" fontSize="12" fill={INK}>Falsas alertas por paciente-hora (escala logarítmica)</text>
      {ORDER.map((s) => {
        const a = E[s], c = s === 'V2' ? TEAL : GRAY, left = s === 'R1';
        return (
          <g key={s}>
            <title>{`${NAMES[s]}: detecta ${fmt(100 * a.Sev[0], 1)} % (IC 95 %: ${fmt(100 * a.Sev[1], 1)}–${fmt(100 * a.Sev[2], 1)}); ${fmt(a.FA_mean)} falsas alertas por paciente-hora`}</title>
            <rect x={x(a.FA_mean) - 14} y={y(a.Sev[2]) - 6} width={28} height={y(a.Sev[1]) - y(a.Sev[2]) + 12} fill="transparent" />
            <line x1={x(a.FA_mean)} x2={x(a.FA_mean)} y1={y(a.Sev[1])} y2={y(a.Sev[2])} stroke={c} strokeWidth="2" />
            <circle cx={x(a.FA_mean)} cy={y(a.Sev[0])} r="5.5" fill={c} stroke="#fff" strokeWidth="2" />
            <text x={x(a.FA_mean) + (left ? -11 : 11)} y={y(a.Sev[0]) + (s === 'R1c' ? -12 : 4)} textAnchor={left ? 'end' : 'start'} fontSize="13" fontWeight={s === 'V2' ? 700 : 400} fill={INK}>{NAMES[s]}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** Intervalos de la diferencia de sensibilidad frente a R1 y margen permitido. */
function Forest({ rows }: { rows: { label: string; d: Diff; v1?: boolean }[] }) {
  const W = 560, L = 200, R = 16, step = 25, T = 24, H = T + rows.length * step + 40;
  const x = (v: number) => L + ((v + 0.12) / 0.22) * (W - L - R);
  const base = T + rows.length * step;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Diferencia de sensibilidad frente a R1 por escenario. Los valores están en las tablas.">
      <line x1={x(0)} x2={x(0)} y1={T} y2={base} stroke={GRAY} />
      <line x1={x(-0.1)} x2={x(-0.1)} y1={T} y2={base} stroke={INK} strokeDasharray="5 4" />
      <text x={x(-0.1)} y={T - 8} textAnchor="middle" fontSize="12" fill={INK}>límite −0,10</text>
      {rows.map(({ label, d, v1 }, i) => {
        const cy = T + step * (i + 0.5), c = v1 ? GRAY : TEAL;
        return (
          <g key={label}>
            <title>{`${label}: ${fmt(d.mean)} (IC 95 %: ${fmt(d.lo)}; ${fmt(d.hi)})`}</title>
            <rect x={0} y={cy - step / 2} width={W} height={step} fill="transparent" />
            <text x={L - 12} y={cy + 4} textAnchor="end" fontSize="12.5" fill={INK}>{label}</text>
            <line x1={x(d.lo)} x2={x(d.hi)} y1={cy} y2={cy} stroke={c} strokeWidth="2.5" />
            <circle cx={x(d.mean)} cy={cy} r="5" fill={c} stroke="#fff" strokeWidth="2" />
          </g>
        );
      })}
      {[-0.1, -0.05, 0, 0.05].map((v) => <text key={v} x={x(v)} y={base + 18} textAnchor="middle" fontSize="12" fill="#475569">{fmt(v, 2).replace('-', '−')}</text>)}
      <text x={(L + W - R) / 2} y={base + 36} textAnchor="middle" fontSize="12" fill={INK}>Diferencia de sensibilidad frente a R1 (IC 95 %)</text>
    </svg>
  );
}

export default function EvaluacionV2() {
  const P = useJson<Prueba>('resultados/v2/prueba.json');
  const M = useJson<Row[]>('resultados/v2/matriz.json');
  const D = useJson<Dif>('resultados/v2/dificiles.json');
  const S = useJson<Sim>('resultados/v2/simultaneos.json');
  const Z = useJson<Sens[]>('resultados/v2/sensibilidad.json');
  const U = useJson<Reales>('resultados/v2/reales.json');
  if (!P || !M || !D || !S || !Z || !U) return <div className="card p-8 text-slate-500">Cargando resultados…</div>;
  const E = P.esquemas;
  const noise = Z.find((r) => r.param === 'noise_scale' && r.valor === 2)!;
  const forest = [
    { label: 'V1, prueba', d: P.diferencias['V1 frente a R1'].dSev, v1: true },
    { label: 'V2, prueba', d: P.diferencias.R1.dSev },
    ...Object.entries(D).filter(([k]) => !k.startsWith('spo2')).map(([, v]) => ({ label: v.etiqueta, d: v.dSev_R1 })),
    { label: 'Ruido ×2', d: { mean: noise.dSev, lo: noise.dSev_lo, hi: noise.dSev_hi } },
  ];
  const extra = Object.keys(E).filter((k) => k.startsWith('sin '));
  const ci = (d: Diff) => `${fmt(d.mean)} (${fmt(d.lo)}; ${fmt(d.hi)})`.replaceAll('-', '−');
  return (
    <>
      <p className="text-sm text-slate-600 max-w-4xl">
        Datos simulados: no demuestran beneficio clínico. Semillas {P.semillas[0]}–{P.semillas[1]}, evaluadas una sola vez con parámetros y criterios fijados antes.
        R1 y R2 son referencias parciales basadas en NEWS2 (solo FC, SpO2 y FR). Fuente: <code>results/v2/</code>.
      </p>

      <Section title="Resultado por objetivo específico">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs text-slate-600 bg-slate-50 text-left"><tr>{['OE', 'Métrica', 'Resultado', 'Criterio', 'Dictamen'].map((h) => <th key={h} className={TH}>{h}</th>)}</tr></thead>
            <tbody>
              {M.map((r, i) => (
                <tr key={i} className="border-t border-slate-100">
                  <td className="px-2 py-1.5 font-bold">{r.OE}</td><td className="px-2">{r['Métrica']}</td><td className="px-2 tabular-nums">{r.Resultado}</td>
                  <td className="px-2 text-slate-600">{r.Criterio}</td><td className="px-2"><Verdict text={r.Dictamen} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <div className="grid lg:grid-cols-2 gap-5">
        <Section title="Detección frente a falsas alertas"><Balance E={E} /></Section>
        <Section title="¿Pierde sensibilidad frente a R1?">
          <Forest rows={forest} />
          <p className="text-sm text-slate-600 mt-2">Cumple si el intervalo completo queda a la derecha del límite. Con el doble de ruido no se cumple.</p>
        </Section>
      </div>

      <Section title="Esquemas y aporte de cada componente">
        <div className="overflow-x-auto">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-xs text-slate-600 bg-slate-50"><tr><th className={`${TH} text-left`}>Esquema</th><th className={TH}>Sensibilidad (IC 95 %)</th><th className={TH}>Sutiles</th><th className={TH}>FA por paciente-hora</th><th className={TH}>FA por paciente-día</th><th className={TH}>Retraso (min)</th><th className={TH}>Inversiones</th></tr></thead>
            <tbody className="text-center">
              {[...ORDER, ...extra].map((k) => {
                const a = E[k];
                return (
                  <tr key={k} className={`border-t border-slate-100 ${k === 'V2' ? 'bg-teal-50 font-semibold' : ''}`}>
                    <td className="px-2 py-1.5 text-left">{NAMES[k] ?? `V2 ${k}`}</td><td>{fmt(a.Sev[0])} ({fmt(a.Sev[1])}–{fmt(a.Sev[2])})</td><td>{fmt(a.by_class.sutil.Sev[0])}</td>
                    <td>{fmt(a.FA_mean)}</td><td>{fmt(a.FA_dia, 2)}</td><td>{fmt(a.delay[0], 0)}</td><td>{fmt(a.inversion_rate)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <ul className="text-sm text-slate-600 mt-3 list-disc pl-5 space-y-1">
          <li>La V2 tiene más falsas alertas que la V1 ({fmt(E.V2.FA_dia, 2)} frente a {fmt(E.V1.FA_dia, 2)} por paciente-día).</li>
          <li>R1 con calidad y persistencia tiene menos falsas alertas ({fmt(E.R1c.FA_mean)}), pero detecta el {fmt(100 * E.R1c.Sev[0], 0)} % de los eventos.</li>
          <li>R1 también alerta en el {fmt(100 * P.azar.R1, 0)} % de ventanas iguales de pacientes sin evento: parte de su sensibilidad es coincidencia.</li>
        </ul>
      </Section>

      <Section title="Señales reales de UCI: solo cantidad de alertas">
        <div className="overflow-x-auto">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-xs text-slate-600 bg-slate-50"><tr><th className={`${TH} text-left`}>Esquema</th><th className={TH}>Episodios</th><th className={TH}>Por paciente-día</th><th className={TH}>Mediana por registro</th></tr></thead>
            <tbody className="text-center">
              {ORDER.map((s) => <tr key={s} className={`border-t border-slate-100 ${s === 'V2' ? 'bg-teal-50 font-semibold' : ''}`}><td className="px-2 py-1.5 text-left">{NAMES[s]}</td><td>{U.esquemas[s].episodios}</td><td>{fmt(U.esquemas[s].por_paciente_dia, 1)}</td><td>{fmt(U.esquemas[s].mediana_por_dia, 1)}</td></tr>)}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-slate-600 mt-3">
          {U.seleccion.usados.length} registros públicos y desidentificados (MIMIC-III, PhysioNet), {fmt(U.paciente_horas, 0)} paciente-horas. No tienen etiquetas:
          no se sabe qué alertas son correctas. La V2 alerta menos que R1, pero mucho más que en la simulación: el resultado simulado no se traslada a pacientes reales.
        </p>
      </Section>

      <Section title="Escenarios difíciles">
        <div className="overflow-x-auto">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-xs text-slate-600 bg-slate-50"><tr><th className={`${TH} text-left`}>Escenario</th><th className={TH}>Sensibilidad V1</th><th className={TH}>V2</th><th className={TH}>FA R1</th><th className={TH}>FA V1</th><th className={TH}>FA V2</th><th className={TH}>Diferencia de sensibilidad con R1</th></tr></thead>
            <tbody className="text-center">
              {Object.entries(D).map(([k, v]) => (
                <tr key={k} className="border-t border-slate-100"><td className="px-2 py-1.5 text-left">{v.etiqueta}</td><td>{fmt(v.esquemas.V1.Sev[0])}</td><td className="font-semibold">{fmt(v.esquemas.V2.Sev[0])}</td><td>{fmt(v.esquemas.R1.FA)}</td><td>{fmt(v.esquemas.V1.FA)}</td><td className="font-semibold">{fmt(v.esquemas.V2.FA)}</td><td>{ci(v.dSev_R1)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-slate-600 mt-3">Los artefactos de 5 a 12 minutos siguen sin resolverse: multiplican las falsas alertas. Con SpO2 habitual de 88–92 %, la V2 necesita que el personal indique la escala 2 en el perfil.</p>
      </Section>

      <div className="grid lg:grid-cols-2 gap-5">
        <Section title="Orden con 3 a 5 eventos simultáneos">
          <div className="overflow-x-auto">
            <table className="w-full text-sm tabular-nums">
              <thead className="text-xs text-slate-600 bg-slate-50"><tr><th className={`${TH} text-left`}>Esquema</th>{Object.keys(S).map((p) => <th key={p} className={TH}>{p} pacientes</th>)}</tr></thead>
              <tbody className="text-center">
                {ORDER.map((s) => <tr key={s} className={`border-t border-slate-100 ${s === 'V2' ? 'bg-teal-50 font-semibold' : ''}`}><td className="px-2 py-1.5 text-left">{NAMES[s]}</td>{Object.keys(S).map((p) => <td key={p}>{fmt(S[p][s].Pos_n, 2)} · {fmt(S[p][s].Inv, 2)}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-slate-500 mt-2">Primero: eventos que llegan a las n primeras posiciones, con n eventos. Segundo: tiempo con un paciente sin evento por encima.</p>
        </Section>
        <Section title="Cambios en el simulador">
          <div className="overflow-x-auto">
            <table className="w-full text-sm tabular-nums">
              <thead className="text-xs text-slate-600 bg-slate-50"><tr><th className={`${TH} text-left`}>Cambio</th><th className={TH}>Sensibilidad</th><th className={TH}>FA</th><th className={TH}>Límite −0,10</th></tr></thead>
              <tbody className="text-center">
                {Z.map((r, i) => <tr key={i} className="border-t border-slate-100"><td className="px-2 py-1.5 text-left">{r.etiqueta}{r.param !== 'base' && <b> {String(r.valor).replace('.', ',')}</b>}</td><td>{fmt(r.Sev)}</td><td>{fmt(r.FA)}</td><td><Verdict text={r.dSev_lo >= -0.1 ? 'Cumple' : 'No cumple'} /></td></tr>)}
              </tbody>
            </table>
          </div>
        </Section>
      </div>
    </>
  );
}
