export type VarName = 'FC' | 'SpO2' | 'FR';
export const VARS: VarName[] = ['FC', 'SpO2', 'FR'];
export const UNITS: Record<VarName, string> = { FC: 'lpm', SpO2: '%', FR: 'rpm' };
export type SchemeName = 'V2' | 'VC' | 'R1' | 'R2';
export type Run = [number, number]; // [inicio, fin)

export interface AlertDetail {
  S: number;
  s_max: number;
  I_per: number;
  c: number;
  I_act: number;
  I_cal: number;
  primary: VarName;
  value: number;
  per: Partial<Record<VarName, string>>;
  corroborating: VarName[];
  z: Partial<Record<VarName, number | null>>;
  s: Partial<Record<VarName, number>>;
  motives: string[];
}

export type RuleName = 'critico' | 'spo2_corroborada' | 'fc_fr_sostenida';

export interface EvidenceV2 {
  v: VarName;
  x: number;
  base: number | null; // valor habitual del paciente
  s: number;
  desv: boolean;
  n: number; // lecturas alteradas entre las últimas w
  nl: number; // lecturas alteradas entre las últimas w_long
}

export interface AlertDetailV2 {
  rules: RuleName[];
  ev: EvidenceV2[];
  s_max: number;
  c: number;
  dudosas: boolean;
}

export interface SchemeData {
  alerts: Run[][];
  rank: number[][];
  score: number[][];
  n_alert_minutes: number;
  details?: Record<string, AlertDetail>;
  details2?: Record<string, AlertDetailV2>;
}

export interface PatientData {
  pid: number;
  bed: string;
  series: Record<VarName, (number | null)[]>;
  quality: Record<VarName, number[]>; // -1 sin lectura, 0 válida, 1 dudosa, 2 inválida
  delay: Record<VarName, Record<string, number>>;
  activity: Run[];
  absent: Run[];
  scale2: boolean; // escala 2 de SpO2 indicada en el perfil
  baseline: Record<VarName, (number | null)[]>;
}

export interface EventLabel {
  id: string;
  pid: number;
  cls: 'evidente' | 'sutil';
  vars: VarName[];
  deltas: Partial<Record<VarName, number>>;
  start: number;
  end: number;
}

export interface Scenario {
  id: string;
  title: string;
  description: string;
  seed: number;
  P: number;
  T: number;
  det: { k: number; w: number; S_min: number; W: number };
  det2: { k: number; w: number; k_long: number; w_long: number; W: number; lag: number };
  start_t: number;
  patients: PatientData[];
  schemes: Record<SchemeName, SchemeData>;
  labels: { events: EventLabel[]; losses: [number, number, number][]; artifacts: [number, VarName, number, number][] };
}

export interface ScenarioIndexItem {
  id: string;
  title: string;
  description: string;
  seed: number;
  P: number;
  T: number;
}

export const MOTIVE_LABEL: Record<string, string> = {
  umbral: 'Umbral NEWS2',
  desviacion: 'Desviación del historial',
  persistencia: 'Persistencia',
  corroboracion: 'Corroboración',
  actividad: 'Actividad',
  calidad: 'Calidad',
};

export const RULE_LABEL: Record<RuleName, string> = {
  critico: 'Valor crítico sostenido',
  spo2_corroborada: 'SpO2 y otro signo alterados',
  fc_fr_sostenida: 'FC y FR alteradas largo tiempo',
};

/** Nombre corto en pantalla: VC es la versión 1, la del informe entregado. */
export const SHORT: Record<SchemeName, string> = { V2: 'V2', VC: 'V1', R1: 'R1', R2: 'R2' };

export const SCHEME_LABEL: Record<string, string> = {
  R1: 'R1 · umbral individual',
  R2: 'R2 · agregado ≥ 5',
  V2: 'VitalCore V2',
  VC: 'VitalCore V1 (informe entregado)',
  '+Calidad': '+ Calidad',
  '+Persistencia': '+ Persistencia',
  '+Historial': '+ Historial',
  '+Corroboracion': '+ Corroboración',
};

export function inRuns(runs: Run[], t: number): boolean {
  for (const [a, b] of runs) if (t >= a && t < b) return true;
  return false;
}

export function lastValue(arr: (number | null)[], q: number[], t: number): { v: number | null; at: number } {
  for (let k = t; k >= Math.max(0, t - 5); k--) {
    if (arr[k] !== null && q[k] === 0) return { v: arr[k], at: k };
  }
  return { v: null, at: -1 };
}

export function clock(t: number): string {
  // reloj del escenario: inicia a las 07:00
  const m = 7 * 60 + t;
  const h = Math.floor(m / 60) % 24;
  const mm = m % 60;
  return `${String(h).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
}

export function newsScore(v: VarName, x: number, scale2 = false): number {
  if (v === 'SpO2' && scale2) return x <= 83 ? 3 : x <= 85 ? 2 : x <= 87 ? 1 : 0;
  if (v === 'FC') return x <= 40 ? 3 : x <= 50 ? 1 : x <= 90 ? 0 : x <= 110 ? 1 : x <= 130 ? 2 : 3;
  if (v === 'SpO2') return x <= 91 ? 3 : x <= 93 ? 2 : x <= 95 ? 1 : 0;
  return x <= 8 ? 3 : x <= 11 ? 1 : x <= 20 ? 0 : x <= 24 ? 2 : 3;
}

/** Número tal como se lee, con coma decimal. */
export function dec(x: number): string {
  return String(x).replace('.', ',');
}

export function fmt(x: number | null | undefined, d = 3): string {
  if (x === null || x === undefined || Number.isNaN(x)) return '—';
  return x.toFixed(d).replace('.', ',');
}
