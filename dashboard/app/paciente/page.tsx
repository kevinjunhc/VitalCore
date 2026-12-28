'use client';

import React, { Suspense, useMemo, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  ComposedChart, Line, Scatter, XAxis, YAxis, CartesianGrid, ReferenceArea, ReferenceLine,
  Tooltip, ResponsiveContainer,
} from 'recharts';
import { ActionLog, EpisodeControls, LoadState } from '@/components/Status';
import { useSim } from '@/lib/simulation';
import {
  VARS, UNITS, MOTIVE_LABEL, RULE_LABEL, SHORT, clock, dec, inRuns, type AlertDetailV2, type Scenario, type SchemeName, type VarName, type AlertDetail, type Run,
} from '@/lib/types';

// Bandas NEWS2 con puntaje >= 2 (zona de candidato por umbral)
const BANDS: Record<VarName, { lo: number; hi: number; s: number }[]> = {
  FC: [{ lo: 111, hi: 130, s: 2 }, { lo: 131, hi: 250, s: 3 }, { lo: 0, hi: 40, s: 3 }],
  SpO2: [{ lo: 92, hi: 93, s: 2 }, { lo: 50, hi: 91, s: 3 }],
  FR: [{ lo: 21, hi: 24, s: 2 }, { lo: 25, hi: 60, s: 3 }, { lo: 0, hi: 8, s: 3 }],
};
const BANDS_SCALE2 = [{ lo: 84, hi: 85, s: 2 }, { lo: 50, hi: 83, s: 3 }];
const DOMAIN: Record<VarName, [number, number]> = { FC: [40, 170], SpO2: [75, 100], FR: [5, 40] };
const COLOR: Record<VarName, string> = { FC: '#dc2626', SpO2: '#2563eb', FR: '#0d9488' };

function clipRuns(runs: Run[], t: number): Run[] {
  return runs.filter(([a]) => a <= t).map(([a, b]) => [a, Math.min(b, t + 1)] as Run);
}

function VarChart({ sc, pid, v, t, evaluator, own, onPick }: { own: SchemeName; sc: Scenario; pid: number; v: VarName; t: number; evaluator: boolean; onPick: (m: number) => void }) {
  const p = sc.patients[pid];
  const data = useMemo(() => {
    const rows = [];
    for (let k = 0; k <= t; k++) {
      const x = p.series[v][k];
      const q = p.quality[v][k];
      const [lo, hi] = DOMAIN[v];
      const xc = x === null ? null : Math.max(lo, Math.min(hi, x));
      rows.push({ t: k, valid: q === 0 ? x : null, doubtful: q === 1 ? xc : null, invalid: q === 2 ? xc : null, raw: x, base: own === 'V2' ? p.baseline[v][k] : null });
    }
    return rows;
  }, [p, v, t, own]);
  const vcRuns = clipRuns(sc.schemes[own].alerts[pid], t);
  const r1Runs = clipRuns(sc.schemes.R1.alerts[pid], t);
  const events = sc.labels.events.filter((e) => e.pid === pid && e.start <= t);
  return (
    <div className="card p-3">
      <div className="flex items-center justify-between px-1">
        <div className="font-bold" style={{ color: COLOR[v] }}>{v} <span className="text-xs font-normal text-slate-400">({UNITS[v]})</span></div>
        <div className="text-[11px] text-slate-500 flex gap-3">
          {own === 'V2' && <span><span className="inline-block w-4 border-t-2 border-dashed border-slate-500 mr-1 align-middle" />valor habitual</span>}
          <span><span className="inline-block w-2 h-2 rounded-full bg-orange-500 mr-1" />dudosa</span>
          <span><span className="inline-block w-2 h-2 rounded-full bg-fuchsia-700 mr-1" />inválida</span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={170}>
        <ComposedChart data={data} margin={{ top: 6, right: 12, left: -18, bottom: 0 }} onClick={(e) => { const lbl = (e as { activeLabel?: number | string } | null)?.activeLabel; if (lbl !== undefined) onPick(Number(lbl)); }}>
          <CartesianGrid stroke="#f1f5f9" />
          {(v === 'SpO2' && own === 'V2' && p.scale2 ? BANDS_SCALE2 : BANDS[v])
            .map((b) => ({ ...b, y1: Math.max(b.lo - 0.5, DOMAIN[v][0]), y2: Math.min(b.hi + 0.5, DOMAIN[v][1]) }))
            .filter((b) => b.y2 > b.y1)
            .map((b, i) => (
              <ReferenceArea key={i} y1={b.y1} y2={b.y2} fill={b.s === 3 ? '#fee2e2' : '#fef3c7'} fillOpacity={0.6} ifOverflow="hidden" />
            ))}
          {clipRuns(p.activity, t).map(([a, b], i) => (
            <ReferenceArea key={`a${i}`} x1={a} x2={b} fill="#e0f2fe" fillOpacity={0.7} />
          ))}
          {clipRuns(p.absent, t).map(([a, b], i) => (
            <ReferenceArea key={`l${i}`} x1={a} x2={b} fill="#fde68a" fillOpacity={0.55} />
          ))}
          {evaluator && events.map((e) => (
            <ReferenceArea key={e.id} x1={e.start} x2={Math.min(e.end, t)} stroke="#d97706" strokeDasharray="4 3" fill="none" />
          ))}
          {r1Runs.map(([a, b], i) => (
            <ReferenceArea key={`r${i}`} x1={a} x2={Math.max(b, a + 1)} y1={DOMAIN[v][1] - (DOMAIN[v][1] - DOMAIN[v][0]) * 0.06} y2={DOMAIN[v][1]} fill="#94a3b8" fillOpacity={0.9} />
          ))}
          {vcRuns.map(([a, b], i) => (
            <ReferenceArea key={`v${i}`} x1={a} x2={Math.max(b, a + 1)} y1={DOMAIN[v][0]} y2={DOMAIN[v][0] + (DOMAIN[v][1] - DOMAIN[v][0]) * 0.07} fill="#dc2626" fillOpacity={0.9} />
          ))}
          <XAxis dataKey="t" type="number" domain={[0, sc.T - 1]} tickFormatter={(k) => clock(k)} ticks={Array.from({ length: 13 }, (_, i) => i * 60)} fontSize={10} />
          <YAxis domain={DOMAIN[v]} tickCount={v === "SpO2" ? 6 : 5} fontSize={10} allowDataOverflow />
          <Tooltip
            labelFormatter={(k) => `${clock(Number(k))} (t=${k})`}
            formatter={(val, name) => [val as number, name === 'base' ? 'valor habitual' : name === 'valid' ? 'válida' : name === 'doubtful' ? 'dudosa (descartada)' : 'inválida (descartada)']}
          />
          <Line dataKey="base" stroke="#64748b" strokeDasharray="4 3" dot={false} strokeWidth={1.2} isAnimationActive={false} connectNulls={false} />
          <Line dataKey="valid" stroke={COLOR[v]} dot={false} strokeWidth={1.4} isAnimationActive={false} connectNulls={false} />
          <Scatter dataKey="doubtful" fill="#f97316" isAnimationActive={false} />
          <Scatter dataKey="invalid" fill="#a21caf" shape="cross" isAnimationActive={false} />
          <ReferenceLine x={t} stroke="#0f172a" strokeWidth={1} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function Trace({ d, minute, det }: { d: AlertDetail; minute: number; det: Scenario['det'] }) {
  const terms = [
    { label: '10 · s_max', val: 10 * d.s_max, note: `mayor puntaje NEWS2 entre variables persistentes = ${d.s_max}` },
    { label: '20 · I_per', val: 20 * d.I_per, note: `candidatos en ≥ ${det.k} de las ${det.w} últimas lecturas válidas` },
    { label: '15 · min(c, 2)', val: 15 * Math.min(d.c, 2), note: `c = ${d.c} otra(s) variable(s) persistente(s)${d.corroborating.length ? ': ' + d.corroborating.join(', ') : ''}` },
    { label: '− 25 · I_act', val: -25 * d.I_act, note: d.I_act ? 'actividad explica el cambio de FC/FR' : 'actividad no explica el cambio' },
    { label: '− 15 · I_cal', val: -15 * d.I_cal, note: d.I_cal ? 'hubo lecturas dudosas recientes' : 'sin lecturas dudosas recientes' },
  ];
  return (
    <div className="space-y-3">
      <div className="text-sm">
        Alerta de V1 a las <b>{clock(minute)}</b> · variable principal <b>{d.primary}</b> = {d.value} {UNITS[d.primary]}
      </div>
      <table className="w-full text-sm">
        <tbody>
          {terms.map((x) => (
            <tr key={x.label} className="border-t border-slate-100">
              <td className="py-1.5 font-mono text-xs">{x.label}</td>
              <td className={`py-1.5 text-right font-bold tabular-nums ${x.val < 0 ? 'text-sky-700' : x.val > 0 ? 'text-slate-900' : 'text-slate-400'}`}>{x.val > 0 ? '+' : ''}{x.val}</td>
              <td className="py-1.5 pl-3 text-xs text-slate-500">{x.note}</td>
            </tr>
          ))}
          <tr className="border-t-2 border-slate-300">
            <td className="py-1.5 font-mono text-xs font-bold">S</td>
            <td className="py-1.5 text-right font-extrabold text-red-700 tabular-nums">{d.S}</td>
            <td className="py-1.5 pl-3 text-xs text-slate-500">alerta porque I_per = 1 y S ≥ S_min = {det.S_min}</td>
          </tr>
        </tbody>
      </table>
      <div className="grid grid-cols-3 gap-2 text-xs">
        {VARS.map((v) => (
          <div key={v} className="rounded-lg bg-slate-50 border border-slate-200 p-2">
            <div className="font-bold">{v}</div>
            <div>NEWS2 s = {d.s[v] ?? '—'}</div>
            <div>z = {d.z[v] === null || d.z[v] === undefined ? '—' : String(d.z[v]).replace('.', ',')}</div>
            <div>persistencia {d.per[v] ?? '—'}</div>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap gap-1">
        {d.motives.map((m) => <span key={m} className="chip bg-teal-50 border-teal-200 text-teal-800">{MOTIVE_LABEL[m]}</span>)}
      </div>
    </div>
  );
}

function TraceV2({ d, minute, det }: { d: AlertDetailV2; minute: number; det: Scenario['det2'] }) {
  return (
    <div className="space-y-3 text-sm">
      <p>Alerta de V2 a las <b>{clock(minute)}</b> porque se cumple:</p>
      <ul className="flex flex-wrap gap-1">
        {d.rules.map((r) => <li key={r} className="chip bg-teal-50 border-teal-200 text-teal-800">{RULE_LABEL[r]}</li>)}
      </ul>
      <table className="w-full">
        <thead className="text-xs text-slate-500"><tr><th className="text-left font-semibold">Signo</th><th className="text-right font-semibold">Ahora</th><th className="text-right font-semibold">Habitual</th><th className="text-right font-semibold">NEWS2</th><th className="text-right font-semibold">Alteradas</th></tr></thead>
        <tbody>
          {d.ev.map((e) => (
            <tr key={e.v} className="border-t border-slate-100 tabular-nums">
              <td className="py-1.5 font-semibold">{e.v}</td>
              <td className="text-right font-bold">{dec(e.x)}</td>
              <td className="text-right">{e.base === null ? '—' : dec(e.base)}</td>
              <td className="text-right">{e.s}</td>
              <td className="text-right">{d.rules.includes('fc_fr_sostenida') && d.rules.length === 1 ? `${e.nl} de ${det.w_long}` : `${e.n} de ${det.w}`}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-slate-500">
        Puntaje para ordenar la lista: 10 × {d.s_max} (mayor NEWS2) + 20 + 15 × {d.c} (otros signos alterados) = <b className="text-slate-800">{10 * d.s_max + 20 + 15 * d.c}</b>. No decide la alerta.
      </p>
      {d.dudosas && <p className="text-xs text-slate-600">Hubo lecturas dudosas recientes en estos signos. Se descartaron y la alerta se mantiene.</p>}
    </div>
  );
}

function PatientView() {
  const { scenario: sc, t, evaluator, setT, scheme } = useSim();
  const params = useSearchParams();
  const router = useRouter();
  const pid = Number(params.get('id') ?? 0);
  const [picked, setPicked] = useState<number | null>(null);
  if (!sc) return <LoadState />;
  const own: SchemeName = scheme === 'VC' ? 'VC' : 'V2'; // R1 y R2 no guardan traza
  const p = sc.patients[Number.isInteger(pid) && pid >= 0 && pid < sc.P ? pid : 0];
  const vc = sc.schemes[own];
  const hasDetail = (m: number) => Boolean((vc.details2 ?? vc.details)?.[`${p.pid}:${m}`]);
  const listed = sc.schemes[scheme].rank[p.pid][t] > 0;
  const alertMinutes: number[] = [];
  for (const [a, b] of vc.alerts[p.pid]) for (let k = a; k < b && k <= t; k++) alertMinutes.push(k);
  const episodes = alertMinutes.filter((m, i) => i === 0 || m - alertMinutes[i - 1] >= 10);
  const sel = picked !== null && picked <= t && hasDetail(picked) ? picked : episodes.length ? alertMinutes.filter((m) => m <= t).at(-1)! : null;
  const detail = sel !== null ? vc.details?.[`${p.pid}:${sel}`] : undefined;
  const detail2 = sel !== null ? vc.details2?.[`${p.pid}:${sel}`] : undefined;
  const r1Count = sc.schemes.R1.alerts[p.pid].filter(([a]) => a <= t).length;
  const events = sc.labels.events.filter((e) => e.pid === p.pid);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">{p.bed}{p.scale2 && <span className="chip ml-3 align-middle bg-sky-50 border-sky-200 text-sky-800">Perfil: escala 2 de SpO2 (88–92 %)</span>}</h1>
          <p className="text-sm text-slate-500">
            Solo se muestran las lecturas disponibles hasta {clock(t)} (causalidad). Banda inferior roja: alertas de {SHORT[own]}; banda superior gris: alertas de R1.
            Celeste: actividad reconocida; amarillo: información insuficiente.
          </p>
        </div>
        <select value={p.pid} onChange={(e) => router.push(`/paciente/?id=${e.target.value}`)} className="text-sm font-semibold border border-slate-200 rounded-lg px-2 py-1.5 bg-white" aria-label="Paciente">
          {sc.patients.map((q) => <option key={q.pid} value={q.pid}>{q.bed}</option>)}
        </select>
      </div>
      {evaluator && (
        <div className="card p-3 text-sm bg-amber-50 border-amber-200">
          <b>Etiquetas del generador (no visibles para el detector): </b>
          {events.length === 0 ? 'este paciente no tiene eventos inyectados.' : events.map((e) => (
            <span key={e.id} className="mr-3">evento {e.cls} {clock(e.start)}–{clock(e.end)} en {e.vars.join(', ')} ({Object.entries(e.deltas).map(([k, d]) => `${k} ${d! > 0 ? '+' : ''}${String(d).replace('.', ',')}`).join(', ')})</span>
          ))}
        </div>
      )}
      <div className="grid lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 space-y-3">
          {VARS.map((v) => <VarChart key={v} sc={sc} pid={p.pid} v={v} t={t} evaluator={evaluator} own={own} onPick={(m) => setPicked(m)} />)}
        </div>
        <div className="space-y-4">
          {listed && (
            <section className="card p-4">
              <h2 className="font-bold mb-2">Atención de la alerta activa</h2>
              <EpisodeControls pid={p.pid} bed={p.bed} />
            </section>
          )}
          <section className="card p-4">
            <h2 className="font-bold mb-2">Por qué alertó</h2>
            {detail2 && sel !== null ? <TraceV2 d={detail2} minute={sel} det={sc.det2} /> : detail && sel !== null ? <Trace d={detail} minute={sel} det={sc.det} /> : (
              <p className="text-sm text-slate-500">{SHORT[own]} no ha emitido alertas para este paciente hasta {clock(t)}. R1 emitió {r1Count} tramo(s) de alerta en el mismo periodo.</p>
            )}
          </section>
          <section className="card p-4">
            <h2 className="font-bold mb-2">Episodios de {SHORT[own]} hasta {clock(t)}</h2>
            {episodes.length === 0 ? <p className="text-sm text-slate-500">Ninguno.</p> : (
              <ul className="space-y-1.5">
                {episodes.map((m) => {
                  const d = vc.details?.[`${p.pid}:${m}`];
                  const d2 = vc.details2?.[`${p.pid}:${m}`];
                  return (
                    <li key={m}>
                      <button onClick={() => { setPicked(m); }} className={`w-full text-left text-sm rounded-lg border px-2.5 py-1.5 hover:bg-slate-50 ${sel !== null && sel >= m && sel < m + 60 ? 'border-teal-300 bg-teal-50' : 'border-slate-200'}`}>
                        <b>{clock(m)}</b> · {d2 ? d2.ev.map((e) => e.v).join(' + ') : `${d?.primary} · S = ${d?.S}`}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            <button onClick={() => setT(sc.T - 1)} className="mt-3 text-xs text-teal-700 hover:underline">Ver el escenario completo (t = fin)</button>
          </section>
          <ActionLog pid={p.pid} />
          <section className="card p-4 text-xs text-slate-500 space-y-1">
            <div>Parámetros congelados: {own === 'V2' ? `persistencia ${sc.det2.k} de ${sc.det2.w}, larga ${sc.det2.k_long} de ${sc.det2.w_long}; valor habitual con ${sc.det2.W} lecturas, sin las últimas ${sc.det2.lag}` : `k = ${sc.det.k}, w = ${sc.det.w}, S_min = ${sc.det.S_min}, W = ${sc.det.W}`}.</div>
            <div>Lecturas en estado información insuficiente: {inRuns(p.absent, t) ? 'sí, ahora' : 'no en este minuto'}.</div>
          </section>
        </div>
      </div>
    </>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<div className="card p-8 text-slate-500">Cargando…</div>}>
      <PatientView />
    </Suspense>
  );
}
