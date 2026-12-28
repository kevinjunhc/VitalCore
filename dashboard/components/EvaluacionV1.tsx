'use client';

import React from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, LabelList } from 'recharts';
import { useJson } from '@/lib/simulation';
import { SCHEME_LABEL, fmt } from '@/lib/types';

type Tri = [number, number, number];
interface Agg { scheme: string; n_events: number; detected: number; Sev: Tri; FA_mean: number; delay: Tri; pos_median: number; pos_le3: number; by_class: Record<string, { n: number; detected: number }>; inversion_rate: number | null; pos_le_nsim?: number }
interface Diff { mean: number; lo: number; hi: number; p_wilcoxon: number; n: number }
type Diffs = Record<'R1' | 'R2', Record<'dFA' | 'dSev' | 'dR', Diff>>;
type Crit = Record<'R1' | 'R2', Record<string, boolean>>;
interface Rep { test: { N_id: number; N_sem: number; distinct_seeds_distinct_series: boolean } }
interface CalRow { k: string; w: string; S_min: string; Sev: string; FA: string; delay_median: string }
interface Frozen { det_config: { k: number; w: number; S_min: number }; rule: string }
interface Oe4 { C_mot: { A_mot: number; A_tot: number }; coherence: { n: number; coherent: number; rate: Tri }; Sev_restricted: Record<string, { detected: number }> }
interface AuditSum { n_sample: number; n_true: number; n_false: number; recompute_S_ok: number; decision_ok: number; motives_ok: number; pool_true: number; pool_false: number }
interface Sens { param: string; label: string; value: number; is_base: boolean; Sev_VC: number; FA_VC: number; dFA: Diff; dSev: Diff }
type Stress = Record<string, { n_events: number; schemes: Record<string, Agg> }>;

const ORDER = ['R1', 'R2', '+Calidad', '+Persistencia', '+Historial', '+Corroboracion', 'VC'];

function Section({ title, kicker, children }: { title: string; kicker?: string; children: React.ReactNode }) {
  return (
    <section className="card p-5">
      {kicker && <div className="text-[11px] font-bold uppercase tracking-wider text-teal-700">{kicker}</div>}
      <h2 className="text-lg font-extrabold mb-3">{title}</h2>
      {children}
    </section>
  );
}

function Ok({ ok }: { ok: boolean }) {
  return ok ? <span className="chip bg-emerald-50 border-emerald-200 text-emerald-700"><CheckCircle2 className="h-3 w-3 mr-1" />cumple</span>
    : <span className="chip bg-red-50 border-red-200 text-red-700"><XCircle className="h-3 w-3 mr-1" />no cumple</span>;
}

export default function EvaluacionV1() {
  const agg = useJson<Record<string, Agg>>('resultados/esquemas.json');
  const diffs = useJson<Diffs>('resultados/diferencias.json');
  const crit = useJson<Crit>('resultados/criterios.json');
  const rep = useJson<Rep>('resultados/reproducibilidad.json');
  const cal = useJson<CalRow[]>('resultados/calibracion.json');
  const frozen = useJson<Frozen>('resultados/frozen_params.json');
  const oe4 = useJson<Oe4>('resultados/oe4.json');
  const aud = useJson<AuditSum>('resultados/auditoria_oe4_resumen.json');
  const sens = useJson<Sens[]>('resultados/sensibilidad.json');
  const stress = useJson<Stress>('resultados/estres.json');
  if (!agg || !diffs || !crit) return <div className="card p-8 text-slate-500">Cargando resultados…</div>;

  const chart = ORDER.map((s) => ({ name: s === 'VC' ? 'VC' : s.replace('+', '+ '), Sev: agg[s].Sev[0], FA: agg[s].FA_mean }));
  const k = frozen?.det_config.k, w = frozen?.det_config.w, smin = frozen?.det_config.S_min;

  return (
    <>
      <p className="text-sm text-slate-600">Resultados de la versión descrita en el informe entregado (aquí, «VC» es la V1). 30 semillas de prueba (101–130), usadas una sola vez. Fuente: <code>results/</code>.</p>

      <div className="grid md:grid-cols-2 gap-5">
        <Section kicker="OE1" title="Reproducibilidad">
          {rep && (
            <div className="text-sm space-y-2">
              <div className="text-4xl font-extrabold">R = {rep.test.N_id}/{rep.test.N_sem}</div>
              <p className="text-slate-600">Cada semilla se generó dos veces y se compararon los hashes SHA-256 de series, etiquetas, defectos e indicador de actividad. Semillas distintas producen series distintas: {rep.test.distinct_seeds_distinct_series ? 'sí' : 'no'}.</p>
            </div>
          )}
        </Section>
        <Section kicker="Calibración (semillas 1–10)" title={`k = ${k}, w = ${w}, S_min = ${smin}`}>
          <p className="text-xs text-slate-500 mb-2">Regla fijada de antemano: {frozen?.rule}.</p>
          {cal && (
            <div className="overflow-x-auto">
              <table className="text-xs w-full">
                <thead><tr className="text-slate-400"><th className="text-left">(k, w)</th>{['40', '50', '60', '70'].map((s) => <th key={s}>S_min {s}</th>)}</tr></thead>
                <tbody>
                  {Array.from(new Set(cal.map((r) => `${r.k},${r.w}`))).map((kw) => (
                    <tr key={kw}>
                      <td className="font-mono">({kw})</td>
                      {cal.filter((r) => `${r.k},${r.w}` === kw).map((r) => {
                        const chosen = Number(r.k) === k && Number(r.w) === w && Number(r.S_min) === smin;
                        const ok = Number(r.Sev) >= 0.9;
                        return (
                          <td key={r.S_min} className={`text-center px-1 py-1 rounded ${chosen ? 'bg-teal-600 text-white font-bold' : ok ? 'bg-teal-50' : 'text-slate-400'}`}>
                            {fmt(Number(r.Sev), 2)} / {fmt(Number(r.FA), 3)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-[11px] text-slate-400 mt-1">Celda: Sev / FA en desarrollo. Sombreado: Sev ≥ 0,9.</p>
            </div>
          )}
        </Section>
      </div>

      <Section kicker="OE3 y OE5" title="Resultados por esquema y aporte acumulado de los componentes">
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
                <tr><th className="text-left px-2 py-1.5">Esquema</th><th className="px-2">Sev (IC 95 %)</th><th className="px-2">FA</th><th className="px-2">R mediana (IQR)</th><th className="px-2">Evid. / sutiles</th></tr>
              </thead>
              <tbody>
                {ORDER.map((s) => {
                  const a = agg[s];
                  return (
                    <tr key={s} className={`border-t border-slate-100 ${s === 'VC' ? 'bg-teal-50 font-semibold' : ''}`}>
                      <td className="px-2 py-1.5">{SCHEME_LABEL[s]}</td>
                      <td className="px-2 text-center tabular-nums">{fmt(a.Sev[0])} ({fmt(a.Sev[1])}–{fmt(a.Sev[2])})</td>
                      <td className="px-2 text-center tabular-nums">{fmt(a.FA_mean)}</td>
                      <td className="px-2 text-center tabular-nums">{fmt(a.delay[0], 0)} ({fmt(a.delay[1], 0)}–{fmt(a.delay[2], 0)})</td>
                      <td className="px-2 text-center tabular-nums">{a.by_class.evidente.detected}/{a.by_class.evidente.n} · {a.by_class.sutil.detected}/{a.by_class.sutil.n}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="text-[11px] text-slate-400 mt-2">Sev: sensibilidad por evento (150 eventos). FA: falsas alertas por paciente-hora. R: retraso en min.</p>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {(['FA', 'Sev'] as const).map((key) => (
              <div key={key}>
                <div className="text-xs font-bold text-slate-500 text-center">{key === 'FA' ? 'Falsas alertas por paciente-hora' : 'Sensibilidad por evento'}</div>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={chart} layout="vertical" margin={{ left: 8, right: 30, top: 4, bottom: 4 }}>
                    <CartesianGrid stroke="#f1f5f9" horizontal={false} />
                    <XAxis type="number" domain={key === 'Sev' ? [0, 1] : [0, 'auto']} fontSize={10} tickFormatter={(x) => String(x).replace('.', ',')} />
                    <YAxis type="category" dataKey="name" width={96} fontSize={10} />
                    <Tooltip formatter={(x) => fmt(Number(x))} />
                    <Bar dataKey={key} isAnimationActive={false}>
                      {chart.map((c) => <Cell key={c.name} fill={c.name === 'VC' ? '#0d9488' : c.name.startsWith('R') ? '#64748b' : '#94a3b8'} />)}
                      <LabelList dataKey={key} position="right" fontSize={9} formatter={(x) => fmt(Number(x), key === 'FA' ? 3 : 2)} />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ))}
          </div>
        </div>
      </Section>

      <Section kicker="OE5" title="Diferencias pareadas de VC y criterios fijados en la Sección III-F">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
              <tr><th className="text-left px-2 py-1.5">Diferencia</th><th>Frente a R1</th><th>Frente a R2</th><th className="text-left px-2">Criterio</th></tr>
            </thead>
            <tbody>
              {([
                ['dFA', 'ΔFA (1/pac·h)', 'i_dFA_excluye_0', '(i) el IC excluye el 0 a favor de VC', 3],
                ['dR', 'ΔR (min)', 'ii_dR_sup_le_w', `(ii) límite superior ≤ w·Δt = ${w} min`, 1],
                ['dSev', 'ΔSev', 'iii_dSev_inf_ge_-0.10', '(iii) límite inferior ≥ −0,10', 3],
              ] as const).map(([key, label, ck, txt, d]) => (
                <tr key={key} className="border-t border-slate-100">
                  <td className="px-2 py-2 font-semibold">{label}</td>
                  {(['R1', 'R2'] as const).map((ref) => (
                    <td key={ref} className="text-center tabular-nums px-2">
                      {fmt(diffs[ref][key].mean, d)} ({fmt(diffs[ref][key].lo, d)}; {fmt(diffs[ref][key].hi, d)})
                      <div className="mt-0.5"><Ok ok={crit[ref][ck]} /> <span className="text-[10px] text-slate-400">p = {diffs[ref][key].p_wilcoxon.toExponential(1).replace('.', ',')}</span></div>
                    </td>
                  ))}
                  <td className="px-2 text-xs text-slate-500">{txt}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-sm text-slate-600 mt-3">
          Frente a R2 se cumplen los tres criterios. Frente a R1 se cumplen (i) y (ii), pero <b>no (iii)</b>: VC pierde sensibilidad en eventos sutiles.
          El resultado se reporta tal cual; ningún parámetro se ajustó después de ver el conjunto de prueba.
        </p>
      </Section>

      <div className="grid md:grid-cols-2 gap-5">
        <Section kicker="OE4" title="Trazabilidad y auditoría de alertas">
          {oe4 && aud && (
            <ul className="text-sm space-y-2">
              <li><b>C_mot = {oe4.C_mot.A_mot}/{oe4.C_mot.A_tot} = 100 %</b>: toda alerta registra al menos un motivo (por construcción, la persistencia siempre está).</li>
              <li>Motivo de la primera alerta coherente con la variable y la clase del evento: <b>{oe4.coherence.coherent}/{oe4.coherence.n}</b> ({fmt(oe4.coherence.rate[0], 3)}).</li>
              <li>Auditoría: muestra estratificada de {aud.n_sample} alertas ({aud.n_true} verdaderas de {aud.pool_true}, {aud.n_false} falsas de {aud.pool_false}), semilla 2026. Recálculo independiente de S desde la traza: <b>{aud.recompute_S_ok}/{aud.n_sample}</b>; decisión: <b>{aud.decision_ok}/{aud.n_sample}</b>; motivos consistentes: <b>{aud.motives_ok}/{aud.n_sample}</b>.</li>
              <li className="text-slate-500">Las falsas alertas de la muestra provienen de episodios de actividad (no reconocidos o en fase de recuperación).</li>
            </ul>
          )}
        </Section>
        <Section kicker="T5" title="Estrés de priorización: eventos simultáneos">
          {stress && (
            <table className="w-full text-sm">
              <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
                <tr><th className="text-left px-2 py-1.5">Esquema</th>{Object.keys(stress).map((P) => <th key={P} className="px-2">P = {P}<div className="font-normal normal-case">Pos ≤ n · Inv.</div></th>)}</tr>
              </thead>
              <tbody>
                {['R1', 'R2', '+Corroboracion', 'VC'].map((s) => (
                  <tr key={s} className={`border-t border-slate-100 ${s === 'VC' ? 'bg-teal-50 font-semibold' : ''}`}>
                    <td className="px-2 py-1.5">{SCHEME_LABEL[s]}</td>
                    {Object.keys(stress).map((P) => {
                      const a = stress[P].schemes[s];
                      return <td key={P} className="text-center tabular-nums">{fmt(a.pos_le_nsim ?? null, 2)} · {fmt(a.inversion_rate, 2)}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="text-[11px] text-slate-400 mt-2">3 a 5 eventos solapados por escenario (semillas 201–230). Inv.: fracción de minutos-evento en que un paciente sin evento aparece por encima.</p>
        </Section>
      </div>

      <Section kicker="T6" title="Sensibilidad a los parámetros del simulador (VC congelado, semillas 301–330)">
        {sens && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-[11px] uppercase tracking-wider text-slate-500 bg-slate-50">
                <tr><th className="text-left px-2 py-1.5">Parámetro</th><th>Valor</th><th>Sev VC</th><th>FA VC</th><th>ΔFA vs R1</th><th>ΔSev vs R1</th><th>(iii)</th></tr>
              </thead>
              <tbody>
                {sens.map((r, i) => (
                  <tr key={i} className={`border-t border-slate-100 ${r.is_base ? 'bg-slate-50' : ''}`}>
                    <td className="px-2 py-1.5">{r.label}</td>
                    <td className="text-center">{r.param === 'act_recall' ? `${Math.round(r.value * 100)} %` : String(r.value).replace('.', ',')}{r.is_base ? ' (base)' : ''}</td>
                    <td className="text-center tabular-nums">{fmt(r.Sev_VC, 3)}</td>
                    <td className="text-center tabular-nums">{fmt(r.FA_VC, 3)}</td>
                    <td className="text-center tabular-nums">{fmt(r.dFA.mean, 2)} ({fmt(r.dFA.lo, 2)}; {fmt(r.dFA.hi, 2)})</td>
                    <td className="text-center tabular-nums">{fmt(r.dSev.mean, 3)} ({fmt(r.dSev.lo, 3)}; {fmt(r.dSev.hi, 3)})</td>
                    <td className="text-center"><Ok ok={r.dSev.lo >= -0.1} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </>
  );
}
