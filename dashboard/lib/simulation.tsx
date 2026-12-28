'use client';

// Reloj común del tablero (adaptado del GlobalSimulationContext del prototipo
// HealthSignal RISA). Reproduce un escenario ya procesado por el núcleo Python:
// el tablero no detecta ni evalúa, solo muestra el estado en el minuto t.
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { Scenario, ScenarioIndexItem, SchemeName } from './types';
import type { Action } from './workflow';

interface SimState {
  index: ScenarioIndexItem[];
  scenario: Scenario | null;
  scenarioId: string;
  setScenarioId: (id: string) => void;
  t: number;
  setT: (t: number) => void;
  playing: boolean;
  setPlaying: (p: boolean) => void;
  speed: number;
  setSpeed: (s: number) => void;
  scheme: SchemeName;
  setScheme: (s: SchemeName) => void;
  evaluator: boolean;
  setEvaluator: (e: boolean) => void;
  loading: boolean;
  error: string | null;
  retry: () => void;
  log: Action[];
  addAction: (a: Omit<Action, 'id'>) => void;
  clearLog: (scenario: string) => void;
}

const Ctx = createContext<SimState | null>(null);
const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? '';
const VIEW_KEY = 'vitalcore.vista';
const LOG_KEY = 'vitalcore.acciones';
const DEFAULT_ID = 'estres-205';

export function dataUrl(path: string) {
  return `${BASE}/data/${path}`;
}

async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(dataUrl(path));
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

function read<T>(key: string): T | null {
  try {
    return JSON.parse(localStorage.getItem(key) ?? 'null');
  } catch {
    return null;
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // almacenamiento no disponible: el tablero funciona igual, sin recordar la vista
  }
}

export function SimulationProvider({ children }: { children: React.ReactNode }) {
  const [index, setIndex] = useState<ScenarioIndexItem[]>([]);
  const [scenarioId, setScenarioId] = useState(''); // vacío hasta restaurar la última vista
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [t, setTRaw] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(4); // minutos simulados por segundo
  const [scheme, setScheme] = useState<SchemeName>('V2');
  const [evaluator, setEvaluator] = useState(false);
  const [log, setLog] = useState<Action[]>([]);
  const cache = useRef<Record<string, Scenario>>({});
  const resume = useRef<{ id: string; t: number } | null>(null);

  useEffect(() => {
    let alive = true;
    const start = async () => {
      const list = await getJson<ScenarioIndexItem[]>('escenarios/index.json').catch(() => []);
      if (!alive) return;
      const saved = read<{ id: string; t: number; scheme: SchemeName }>(VIEW_KEY);
      const known = saved && list.some((s) => s.id === saved.id) ? saved : null;
      resume.current = known;
      setIndex(list);
      if (known && ['V2', 'VC', 'R1', 'R2'].includes(known.scheme)) setScheme(known.scheme);
      const prev = read<Action[]>(LOG_KEY);
      if (Array.isArray(prev)) setLog(prev);
      setScenarioId(known?.id ?? DEFAULT_ID);
    };
    start();
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!scenarioId) return;
    let alive = true;
    const load = async () => {
      setError(null);
      try {
        const sc = cache.current[scenarioId] ?? (await getJson<Scenario>(`escenarios/${scenarioId}.json`));
        cache.current[scenarioId] = sc;
        if (!alive) return;
        const r = resume.current;
        resume.current = null;
        setPlaying(false);
        setTRaw(r?.id === scenarioId ? Math.max(0, Math.min(sc.T - 1, r.t || 0)) : sc.start_t);
        setScenario(sc);
      } catch {
        if (alive) setError('No se pudo cargar el escenario.');
      }
    };
    load();
    return () => {
      alive = false;
    };
  }, [scenarioId, attempt]);

  const loading = scenario?.id !== scenarioId;
  const T = scenario?.T ?? 720;
  const setT = useCallback((v: number) => setTRaw(Math.max(0, Math.min(T - 1, Math.round(v)))), [T]);

  useEffect(() => {
    if (!loading) write(VIEW_KEY, { id: scenarioId, t, scheme });
  }, [loading, scenarioId, t, scheme]);

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => {
      setTRaw((prev) => {
        if (prev >= T - 1) {
          setPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 1000 / speed);
    return () => clearInterval(id);
  }, [playing, speed, T]);

  const addAction = useCallback((a: Omit<Action, 'id'>) => {
    setLog((prev) => {
      const next = [...prev, { ...a, id: 1 + Math.max(0, ...prev.map((x) => x.id)) }];
      write(LOG_KEY, next);
      return next;
    });
  }, []);
  const clearLog = useCallback((id: string) => {
    setLog((prev) => {
      const next = prev.filter((a) => a.scenario !== id);
      write(LOG_KEY, next);
      return next;
    });
  }, []);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const value = useMemo(
    () => ({
      index, scenario: loading ? null : scenario, scenarioId, setScenarioId, t, setT, playing, setPlaying, speed, setSpeed,
      scheme, setScheme, evaluator, setEvaluator, loading, error, retry, log, addAction, clearLog,
    }),
    [index, scenario, scenarioId, t, setT, playing, speed, scheme, evaluator, loading, error, retry, log, addAction, clearLog],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSim() {
  const c = useContext(Ctx);
  if (!c) throw new Error('useSim fuera de SimulationProvider');
  return c;
}

export function useJson<T>(path: string): T | null {
  const [d, setD] = useState<T | null>(null);
  useEffect(() => {
    getJson<T>(path).then(setD).catch(() => setD(null));
  }, [path]);
  return d;
}
