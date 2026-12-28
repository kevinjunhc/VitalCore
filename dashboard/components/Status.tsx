'use client';

import React, { useState } from 'react';
import { Check, Clock3, Download, RotateCcw, Trash2, TrendingUp, UserRoundPlus } from 'lucide-react';
import { useSim } from '@/lib/simulation';
import { clock } from '@/lib/types';
import { actionsOf, DESTINOS, isPending, onsetOf, statusOf, toCsv, waiting, type Action, type ActionKind } from '@/lib/workflow';

/** Aviso y espera mientras se carga un escenario, o si falla. */
export function LoadState() {
  const { error, retry } = useSim();
  if (!error) return <div className="card p-8 text-slate-500">Cargando escenario…</div>;
  return (
    <div className="card p-8 text-sm" role="alert">
      <p className="font-semibold">{error}</p>
      <button onClick={retry} className="mt-3 rounded-lg bg-teal-700 text-white font-semibold px-3 py-1.5 hover:bg-teal-800">Reintentar</button>
    </div>
  );
}

/** Estado del episodio que tiene el paciente en el minuto actual. */
export function useEpisode() {
  const { scenario: sc, scheme, t, log } = useSim();
  return (pid: number) => {
    const S = sc!.schemes[scheme];
    const onset = onsetOf(S.rank[pid], t);
    const key = { scenario: sc!.id, scheme, pid, onset };
    const actions = actionsOf(log, key, t);
    const status = statusOf(actions, S.score[pid][t]);
    return { key, actions, status, wait: isPending(status) ? waiting(actions, S.score[pid], onset, t) : 0, score: S.score[pid][t] };
  };
}

const TEXT: Record<ActionKind, string> = { atendida: 'Atendida', escalada: 'Escalada', reabierta: 'Reabierta' };

export function describe(a: Action) {
  return `${TEXT[a.kind]}${a.to ? ` a ${a.to.toLowerCase()}` : ''}`;
}

export function EpisodeControls({ pid, bed }: { pid: number; bed: string }) {
  const { t, addAction } = useSim();
  const { key, actions, status, wait, score } = useEpisode()(pid);
  const act = (kind: ActionKind, to?: string) => addAction({ ...key, t, score, kind, to });
  const last = actions.at(-1);
  const btn = 'inline-flex items-center gap-1 rounded-lg border text-xs font-semibold px-2 py-1.5';
  return (
    <div className="space-y-1.5">
      {status === 'nueva' && <div className="text-xs font-semibold text-red-700 flex items-center gap-1"><Clock3 className="h-3.5 w-3.5" />Sin atender · {wait} min</div>}
      {status === 'empeoro' && <div className="text-xs font-semibold text-red-700 flex items-center gap-1"><TrendingUp className="h-3.5 w-3.5" />Empeoró tras atenderla · {wait} min</div>}
      {!isPending(status) && last && <div className="text-xs text-slate-600"><b>{describe(last)}</b> · {clock(last.t)}</div>}
      <div className="flex flex-wrap gap-1.5">
        {isPending(status) && (
          <button onClick={() => act('atendida')} aria-label={`Atender ${bed}`} className={`${btn} bg-teal-700 border-teal-700 text-white hover:bg-teal-800`}><Check className="h-3.5 w-3.5" />Atender</button>
        )}
        {status !== 'escalada' && (
          <label className={`${btn} border-slate-300 bg-white text-slate-700 hover:bg-slate-50 relative focus-within:ring-2 focus-within:ring-teal-600`}>
            <UserRoundPlus className="h-3.5 w-3.5" />Escalar
            <select value="" onChange={(e) => act('escalada', e.target.value)} aria-label={`Escalar ${bed}`} className="absolute inset-0 w-full opacity-0 cursor-pointer">
              <option value="" disabled>Escalar a…</option>
              {DESTINOS.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          </label>
        )}
        {!isPending(status) && (
          <button onClick={() => act('reabierta')} aria-label={`Reabrir ${bed}`} className={`${btn} border-transparent text-slate-600 hover:bg-slate-100`}><RotateCcw className="h-3.5 w-3.5" />Reabrir</button>
        )}
      </div>
    </div>
  );
}

export function ActionLog({ pid }: { pid?: number }) {
  const { scenario: sc, log, clearLog } = useSim();
  const [confirm, setConfirm] = useState(false);
  if (!sc) return null;
  const all = log.filter((a) => a.scenario === sc.id);
  const rows = all.filter((a) => pid === undefined || a.pid === pid).sort((a, b) => b.id - a.id);
  const save = () => {
    const url = URL.createObjectURL(new Blob([toCsv(all, clock, (i) => sc.patients[i].bed)], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `acciones-${sc.id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <section className="card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <h2 className="font-bold">Registro de atención</h2>
        {pid === undefined && all.length > 0 && (
          <div className="flex gap-1.5 text-xs font-semibold">
            <button onClick={save} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1.5 hover:bg-slate-50"><Download className="h-3.5 w-3.5" />Descargar CSV</button>
            {confirm ? (
              <>
                <button onClick={() => { clearLog(sc.id); setConfirm(false); }} className="rounded-lg bg-red-700 text-white px-2 py-1.5">Borrar {all.length}</button>
                <button onClick={() => setConfirm(false)} className="rounded-lg border border-slate-300 px-2 py-1.5">Cancelar</button>
              </>
            ) : (
              <button onClick={() => setConfirm(true)} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1.5 hover:bg-slate-50"><Trash2 className="h-3.5 w-3.5" />Borrar</button>
            )}
          </div>
        )}
      </div>
      {rows.length === 0 ? <p className="text-sm text-slate-500">Aún no hay acciones{pid === undefined ? ' en este escenario' : ' para este paciente'}.</p> : (
        <ul className="text-sm divide-y divide-slate-100 max-h-64 overflow-y-auto">
          {rows.map((a) => (
            <li key={a.id} className="py-1.5 flex flex-wrap gap-x-3">
              <span className="font-mono tabular-nums">{clock(a.t)}</span>
              {pid === undefined && <b>{sc.patients[a.pid].bed}</b>}
              <span>{describe(a)}</span>
              <span className="text-slate-500">{a.t - a.onset} min después del inicio · {a.scheme === 'VC' ? 'V1' : a.scheme}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-slate-500 mt-2">Se guarda solo en este navegador. Escalar deja constancia; no envía avisos.</p>
    </section>
  );
}
