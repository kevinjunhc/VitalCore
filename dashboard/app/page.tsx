'use client';

import React, { useMemo, useState } from 'react';
import Link from 'next/link';
import { AlertTriangle, WifiOff, Users, Filter, BellRing, Footprints, ShieldAlert } from 'lucide-react';
import { ActionLog, EpisodeControls, LoadState, useEpisode } from '@/components/Status';
import { useSim } from '@/lib/simulation';
import { isPending, lastAlertMinute } from '@/lib/workflow';
import {
  VARS, UNITS, MOTIVE_LABEL, RULE_LABEL, SCHEME_LABEL, clock, dec, inRuns, lastValue, newsScore,
  type Scenario, type SchemeName, type VarName, type AlertDetail,
} from '@/lib/types';

const SCORE_CLS = ['text-slate-800', 'text-amber-600', 'text-orange-600', 'text-red-600'];

function episodesUntil(sc: Scenario, scheme: SchemeName, t: number): number {
  let n = 0;
  for (const runs of sc.schemes[scheme].alerts) {
    let last = -1e9;
    for (const [a, b] of runs) {
      if (a > t) break;
      if (a - last >= 10) n++;
      last = Math.min(b - 1, t);
    }
  }
  return n;
}

function Kpi({ icon: Icon, label, value, sub, tone = 'slate' }: { icon: React.ElementType; label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: string }) {
  const tones: Record<string, string> = {
    slate: 'bg-slate-50 text-slate-700 border-slate-200',
    red: 'bg-red-50 text-red-700 border-red-200',
    amber: 'bg-amber-50 text-amber-700 border-amber-200',
    teal: 'bg-teal-50 text-teal-700 border-teal-200',
  };
  return (
    <div className="card p-4 flex items-start gap-3">
      <div className={`p-2 rounded-xl border ${tones[tone]}`}><Icon className="h-5 w-5" /></div>
      <div>
        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">{label}</div>
        <div className="text-2xl font-extrabold text-slate-900 tabular-nums">{value}</div>
        {sub && <div className="text-xs text-slate-500">{sub}</div>}
      </div>
    </div>
  );
}

export default function Monitor() {
  const { scenario: sc, t, scheme, evaluator } = useSim();
  const [onlyPending, setOnlyPending] = useState(false);
  const episode = useEpisode();

  const discarded = useMemo(() => {
    if (!sc) return null;
    // lecturas no válidas por minuto de medición (acumulado)
    const T = sc.T;
    const acc = new Int32Array(T);
    for (const p of sc.patients) for (const v of VARS) p.quality[v].forEach((q, k) => { if (q > 0) acc[k]++; });
    for (let k = 1; k < T; k++) acc[k] += acc[k - 1];
    return acc;
  }, [sc]);

  if (!sc) return <LoadState />;

  const S = sc.schemes[scheme];
  const listed = sc.patients
    .map((p) => ({ p, rank: S.rank[p.pid][t] }))
    .filter((x) => x.rank > 0)
    .map((x) => ({ ...x, ep: episode(x.p.pid) }))
    .sort((a, b) => a.rank - b.rank);
  const pending = listed.filter((x) => isPending(x.ep.status));
  const shown = onlyPending ? pending : listed;
  const technical = sc.patients.filter((p) => inRuns(p.absent, t));
  const evActive = (pid: number) => sc.labels.events.find((e) => e.pid === pid && t >= e.start && t <= e.end + 10);

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Centro de monitoreo</h1>
          <p className="text-sm text-slate-500">{sc.description} Esquema mostrado: <b>{SCHEME_LABEL[scheme]}</b>.</p>
        </div>
        {evaluator && (
          <div className="chip bg-amber-50 border-amber-300 text-amber-800">Modo evaluador: se muestran etiquetas que el detector no ve</div>
        )}
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Kpi icon={Users} label="Pacientes" value={sc.P} sub={`reloj ${clock(t)} · Δt = 1 min`} />
        <Kpi icon={BellRing} label="En lista de prioridad" value={listed.length} tone={pending.length ? 'red' : 'slate'} sub={`${pending.length} sin atender · alerta en los últimos 10 min`} />
        <Kpi icon={WifiOff} label="Alertas técnicas" value={technical.length} tone={technical.length ? 'amber' : 'slate'} sub="información insuficiente" />
        <Kpi
          icon={Filter}
          label="Episodios de alerta hasta t"
          value={<span>{episodesUntil(sc, scheme, t)}</span>}
          sub={<span>V2 {episodesUntil(sc, 'V2', t)} · V1 {episodesUntil(sc, 'VC', t)} · R1 {episodesUntil(sc, 'R1', t)} · R2 {episodesUntil(sc, 'R2', t)} · lecturas descartadas {discarded ? discarded[t] : 0}</span>}
          tone="teal"
        />
      </div>

      <div className="grid lg:grid-cols-4 gap-5">
        <section className="card lg:col-span-3 overflow-hidden self-start">
          <div className="px-4 py-3 border-b border-slate-200 flex items-center gap-2">
            <AlertTriangle className="h-4.5 w-4.5 text-red-600" />
            <h2 className="font-bold">Lista de prioridades</h2>
            <span className="text-xs text-slate-500">orden: mayor puntaje de los últimos 10 min, luego inicio más antiguo</span>
            <label className="ml-auto flex items-center gap-1.5 text-xs font-semibold text-slate-600"><input type="checkbox" checked={onlyPending} onChange={(e) => setOnlyPending(e.target.checked)} className="accent-teal-700" />Solo sin atender</label>
          </div>
          {shown.length === 0 ? (
            <div className="p-6 text-sm text-slate-500">{listed.length ? 'Todas las alertas activas ya fueron atendidas.' : 'Ningún paciente con alerta fisiológica activa en este minuto.'}</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-3 py-2 text-left">#</th>
                    <th className="px-3 py-2 text-left">Paciente</th>
                    <th className="px-3 py-2 text-right">Puntaje</th>
                    <th className="px-3 py-2 text-left">Variable · valor</th>
                    <th className="px-3 py-2 text-left">Evidencias / motivos</th>
                    <th className="px-3 py-2 text-left">Desde</th>
                    <th className="px-3 py-2 text-left">Atención</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map(({ p, rank, ep }) => {
                    const am = lastAlertMinute(S.alerts[p.pid], t);
                    const det: AlertDetail | undefined = scheme === 'VC' ? S.details?.[`${p.pid}:${am}`] : undefined;
                    const d2 = scheme === 'V2' ? S.details2?.[`${p.pid}:${am}`] : undefined;
                    const ev = evaluator ? evActive(p.pid) : undefined;
                    let varTxt = '';
                    if (d2) varTxt = d2.ev.map((e) => `${e.v} ${dec(e.x)} ${UNITS[e.v]}`).join('\n');
                    else if (det) varTxt = `${det.primary} ${det.value} ${UNITS[det.primary]}`;
                    else {
                      const parts = VARS.map((v) => {
                        const { v: x } = lastValue(p.series[v], p.quality[v].map(() => 0), am);
                        return x !== null && newsScore(v, x, false) >= 2 ? `${v} ${x}` : null;
                      }).filter(Boolean);
                      varTxt = parts.join(' · ') || '—';
                    }
                    return (
                      <tr key={p.pid} className="border-t border-slate-100 hover:bg-slate-50">
                        <td className="px-3 py-2.5 font-extrabold text-slate-900">{rank}</td>
                        <td className="px-3 py-2.5">
                          <Link href={`/paciente/?id=${p.pid}`} className="font-semibold text-teal-700 hover:underline">{p.bed}</Link>
                          {ev && <div className="chip mt-1 bg-amber-50 border-amber-300 text-amber-800">evento {ev.cls}</div>}
                          {evaluator && !ev && <div className="chip mt-1 bg-slate-50 border-slate-200 text-slate-500">sin evento</div>}
                        </td>
                        <td className="px-3 py-2.5 text-right font-bold tabular-nums">{S.score[p.pid][t]}</td>
                        <td className="px-3 py-2.5 whitespace-pre">{varTxt}</td>
                        <td className="px-3 py-2.5">
                          {d2 ? (
                            <div className="space-y-1">
                              <div className="flex flex-wrap gap-1">
                                {d2.rules.map((r) => <span key={r} className="chip bg-teal-50 border-teal-200 text-teal-800">{RULE_LABEL[r]}</span>)}
                              </div>
                              <div className="text-xs text-slate-500">
                                {d2.ev.filter((e) => e.base !== null).map((e) => `${e.v} habitual ${dec(e.base!)}`).join(' · ')}
                              </div>
                            </div>
                          ) : det ? (
                            <div className="space-y-1">
                              <div className="flex flex-wrap gap-1">
                                {det.motives.map((m) => (
                                  <span key={m} className={`chip ${m === 'actividad' || m === 'calidad' ? 'bg-slate-50 border-slate-300 text-slate-600' : 'bg-teal-50 border-teal-200 text-teal-800'}`}>{MOTIVE_LABEL[m]}</span>
                                ))}
                              </div>
                              <div className="text-[11px] text-slate-500">
                                persistencia {Object.entries(det.per).map(([k, v]) => `${k} ${v}`).join(', ')}
                                {det.corroborating.length > 0 && <> · corrobora {det.corroborating.join(', ')}</>}
                              </div>
                            </div>
                          ) : (
                            <span className="text-[11px] text-slate-500">{scheme === 'R1' ? 'una lectura con puntaje 3' : 'suma de puntajes ≥ 5'} · sin control de calidad ni persistencia</span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-xs text-slate-500 tabular-nums">{clock(ep.key.onset)}</td>
                        <td className="px-3 py-2.5 min-w-52"><EpisodeControls pid={p.pid} bed={p.bed} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card overflow-hidden self-start">
          <div className="px-4 py-3 border-b border-slate-200 flex items-center gap-2">
            <ShieldAlert className="h-4.5 w-4.5 text-amber-600" />
            <h2 className="font-bold">Alertas técnicas</h2>
          </div>
          <p className="px-4 pt-3 text-xs text-slate-500">Pérdida de señal: el paciente queda en estado de información insuficiente. No se interpreta como estabilidad ni como deterioro.</p>
          {technical.length === 0 ? (
            <div className="p-4 text-sm text-slate-500">Sin alertas técnicas.</div>
          ) : (
            <ul className="p-3 space-y-2">
              {technical.map((p) => {
                const run = p.absent.find(([a, b]) => t >= a && t < b)!;
                return (
                  <li key={p.pid} className="flex flex-wrap items-center justify-between gap-x-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2">
                    <Link href={`/paciente/?id=${p.pid}`} className="font-semibold text-amber-900 hover:underline">{p.bed}</Link>
                    <span className="text-xs text-amber-800">sin lecturas válidas desde {clock(Math.max(0, run[0] - 3))} ({t - run[0] + 3} min)</span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>

      <ActionLog />

      <section className="card p-4">
        <h2 className="font-bold mb-3">Mosaico de camas <span className="text-xs font-normal text-slate-500">— última lectura válida; color según puntaje NEWS2 de la variable</span></h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-3">
          {sc.patients.map((p) => {
            const listedNow = S.rank[p.pid][t] > 0;
            const abs = inRuns(p.absent, t);
            const act = inRuns(p.activity, t);
            const ev = evaluator ? evActive(p.pid) : undefined;
            return (
              <Link
                key={p.pid}
                href={`/paciente/?id=${p.pid}`}
                className={`rounded-xl border p-3 transition hover:shadow-md ${listedNow ? 'border-red-300 bg-red-50/60' : abs ? 'border-amber-300 bg-amber-50/60' : 'border-slate-200 bg-white'} ${ev ? 'ring-2 ring-amber-400' : ''}`}
              >
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-bold text-sm">{p.bed}</span>
                  <span className="flex gap-1">
                    {act && <Footprints className="h-3.5 w-3.5 text-sky-600" aria-label="actividad" />}
                    {abs && <WifiOff className="h-3.5 w-3.5 text-amber-600" aria-label="sin señal" />}
                    {listedNow && <BellRing className="h-3.5 w-3.5 text-red-600" aria-label="en lista" />}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-1 text-center">
                  {VARS.map((v: VarName) => {
                    const { v: x } = lastValue(p.series[v], p.quality[v], t);
                    const s = x === null ? 0 : newsScore(v, x, scheme === 'V2' && p.scale2);
                    return (
                      <div key={v}>
                        <div className="text-[10px] text-slate-400 font-semibold">{v}</div>
                        <div className={`text-base font-extrabold tabular-nums ${abs || x === null ? 'text-slate-300' : SCORE_CLS[s]}`}>{abs || x === null ? '--' : x}</div>
                      </div>
                    );
                  })}
                </div>
              </Link>
            );
          })}
        </div>
      </section>
    </>
  );
}
