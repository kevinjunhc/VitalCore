// Atención de alertas: registro local de lo que hace el personal con cada
// episodio. No envía mensajes ni modifica la detección o la evaluación.
import type { Run } from './types';

export type ActionKind = 'atendida' | 'escalada' | 'reabierta';
export type Status = 'nueva' | 'atendida' | 'escalada' | 'empeoro';

export interface Action {
  id: number;
  scenario: string;
  scheme: string;
  pid: number;
  onset: number; // minuto en que empezó el episodio
  t: number; // minuto simulado de la acción
  score: number; // puntaje al actuar
  kind: ActionKind;
  to?: string;
}

export interface EpisodeKey {
  scenario: string;
  scheme: string;
  pid: number;
  onset: number;
}

export const DESTINOS = ['Jefatura de enfermería', 'Médico de guardia'];

/** Inicio de la permanencia continua en la lista que incluye el minuto t. */
export function onsetOf(rank: number[], t: number): number {
  let k = t;
  while (k > 0 && rank[k - 1] > 0) k--;
  return k;
}

/** Último minuto con alerta, hasta t. -1 si no hubo. */
export function lastAlertMinute(alerts: Run[], t: number): number {
  let best = -1;
  for (const [a, b] of alerts) if (a <= t) best = Math.min(b - 1, t);
  return best;
}

/** Acciones de un episodio realizadas hasta el minuto t, de la primera a la última. */
export function actionsOf(log: Action[], k: EpisodeKey, t: number): Action[] {
  return log
    .filter((a) => a.scenario === k.scenario && a.scheme === k.scheme && a.pid === k.pid && a.onset === k.onset && a.t <= t)
    .sort((a, b) => a.t - b.t || a.id - b.id);
}

/** Una alerta ya vista vuelve a pedir atención si su puntaje sube después. */
export function statusOf(actions: Action[], score: number): Status {
  const last = actions.at(-1);
  if (!last || last.kind === 'reabierta') return 'nueva';
  return score > last.score ? 'empeoro' : last.kind;
}

export function isPending(s: Status): boolean {
  return s === 'nueva' || s === 'empeoro';
}

/** Minutos que la alerta lleva sin atención. */
export function waiting(actions: Action[], score: number[], onset: number, t: number): number {
  const last = actions.at(-1);
  if (!last) return t - onset;
  if (last.kind === 'reabierta') return t - last.t;
  for (let k = last.t + 1; k <= t; k++) if (score[k] > last.score) return t - k;
  return 0;
}

export function toCsv(log: Action[], clock: (t: number) => string, bed: (pid: number) => string): string {
  const rows = log.map((a) => [a.scenario, a.scheme, bed(a.pid), clock(a.onset), clock(a.t), a.t - a.onset, a.kind, a.to ?? '', a.score]);
  const head = ['escenario', 'esquema', 'paciente', 'inicio_alerta', 'hora_accion', 'min_desde_inicio', 'accion', 'destino', 'puntaje'];
  return '\ufeff' + [head, ...rows].map((r) => r.map((c) => `"${String(c).replaceAll('"', '""')}"`).join(',')).join('\r\n');
}
