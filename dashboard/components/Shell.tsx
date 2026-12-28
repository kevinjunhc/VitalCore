'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  Activity, LayoutDashboard, LineChart, ShieldCheck, FlaskConical, Database, Info, Menu, X,
  Play, Pause, SkipBack, SkipForward, Eye, EyeOff,
} from 'lucide-react';
import { SimulationProvider, useSim } from '@/lib/simulation';
import { clock, SCHEME_LABEL, SHORT, type SchemeName } from '@/lib/types';

const NAV = [
  { label: 'Centro de monitoreo', href: '/', icon: LayoutDashboard },
  { label: 'Evolución del paciente', href: '/paciente/', icon: LineChart },
  { label: 'Calidad de datos', href: '/calidad/', icon: ShieldCheck },
  { label: 'Evaluación (OE1–OE5)', href: '/evaluacion/', icon: FlaskConical },
  { label: 'Verificación RISA', href: '/risa/', icon: Database },
  { label: 'Acerca del prototipo', href: '/acerca/', icon: Info },
];

function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  return (
    <>
      {open && <div className="fixed inset-0 z-40 bg-slate-900/40 md:hidden" onClick={onClose} aria-hidden />}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-64 bg-white border-r border-slate-200 flex flex-col transition-transform md:static md:translate-x-0 ${open ? 'translate-x-0 shadow-2xl' : '-translate-x-full'}`}
      >
        <div className="h-16 px-5 border-b border-slate-200 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-teal-50 text-teal-700 border border-teal-200">
              <Activity className="h-6 w-6" />
            </div>
            <div className="leading-tight">
              <div className="font-extrabold text-lg text-slate-900 tracking-tight">VitalCore</div>
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Prototipo académico</div>
            </div>
          </Link>
          <button onClick={onClose} className="md:hidden p-1.5 rounded-lg text-slate-400 hover:bg-slate-100" aria-label="Cerrar menú">
            <X className="h-5 w-5" />
          </button>
        </div>
        <nav className="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
          {NAV.map(({ label, href, icon: Icon }) => {
            const active = href === '/' ? pathname === '/' : pathname.startsWith(href.replace(/\/$/, ''));
            return (
              <Link
                key={href}
                href={href}
                onClick={onClose}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold transition-colors ${active ? 'bg-teal-50 text-teal-800 border border-teal-200' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900 border border-transparent'}`}
              >
                <Icon className="h-4.5 w-4.5" />
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="p-4 border-t border-slate-200 text-[11px] leading-snug text-slate-500">
          Pacientes simulados. No es un dispositivo médico ni emite diagnósticos.
          <div className="mt-1 text-slate-400">Feria y Concurso de Proyectos 2026-2 · FIEE-UNI</div>
        </div>
      </aside>
    </>
  );
}

function ClockBar({ onMenu }: { onMenu: () => void }) {
  const { index, scenarioId, setScenarioId, scenario, t, setT, playing, setPlaying, speed, setSpeed, scheme, setScheme, evaluator, setEvaluator } = useSim();
  const T = scenario?.T ?? 720;
  return (
    <header className="bg-white border-b border-slate-200 px-4 md:px-6 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-2">
      <button onClick={onMenu} className="md:hidden p-2 rounded-lg hover:bg-slate-100" aria-label="Abrir menú">
        <Menu className="h-5 w-5" />
      </button>
      <select
        value={scenarioId}
        onChange={(e) => setScenarioId(e.target.value)}
        className="text-sm font-semibold border border-slate-200 rounded-lg px-2 py-1.5 bg-slate-50"
        aria-label="Escenario"
      >
        {index.map((s) => (
          <option key={s.id} value={s.id}>{s.title}</option>
        ))}
      </select>
      <div className="flex items-center gap-1">
        <button onClick={() => setT(t - 30)} className="p-1.5 rounded-lg hover:bg-slate-100" aria-label="Retroceder 30 min"><SkipBack className="h-4 w-4" /></button>
        <button
          onClick={() => setPlaying(!playing)}
          className="p-2 rounded-full bg-teal-600 text-white hover:bg-teal-700"
          aria-label={playing ? 'Pausar' : 'Reproducir'}
        >
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button onClick={() => setT(t + 30)} className="p-1.5 rounded-lg hover:bg-slate-100" aria-label="Avanzar 30 min"><SkipForward className="h-4 w-4" /></button>
      </div>
      <div className="flex items-center gap-2 flex-1 min-w-[230px]">
        <span className="font-mono text-lg font-bold text-slate-900 tabular-nums w-14">{clock(t)}</span>
        <input type="range" min={0} max={T - 1} value={t} onChange={(e) => setT(Number(e.target.value))} className="flex-1 min-w-0 accent-teal-600" aria-label="Minuto del escenario" />
        <span className="text-xs text-slate-500 tabular-nums whitespace-nowrap shrink-0">t = {t} min</span>
      </div>
      <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="text-xs border border-slate-200 rounded-lg px-2 py-1.5" aria-label="Velocidad">
        {[1, 2, 4, 10, 30].map((s) => (
          <option key={s} value={s}>×{s} min/s</option>
        ))}
      </select>
      <div className="flex rounded-lg border border-slate-200 overflow-hidden text-xs font-semibold" role="group" aria-label="Esquema de alerta">
        {(['V2', 'VC', 'R1', 'R2'] as SchemeName[]).map((s) => (
          <button key={s} onClick={() => setScheme(s)} title={SCHEME_LABEL[s]} aria-pressed={scheme === s} className={`px-2.5 py-1.5 ${scheme === s ? 'bg-slate-900 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}>
            {SHORT[s]}
          </button>
        ))}
      </div>
      <button
        onClick={() => setEvaluator(!evaluator)}
        className={`flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1.5 rounded-lg border ${evaluator ? 'bg-amber-50 border-amber-300 text-amber-800' : 'border-slate-200 text-slate-600'}`}
        title="Muestra las etiquetas del generador. El detector nunca las ve."
      >
        {evaluator ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
        Modo evaluador
      </button>
    </header>
  );
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <SimulationProvider>
      <div className="min-h-screen flex flex-col md:flex-row bg-slate-50 text-slate-900">
        <Sidebar open={open} onClose={() => setOpen(false)} />
        <div className="flex-1 flex flex-col min-w-0 h-screen overflow-hidden">
          <ClockBar onMenu={() => setOpen(true)} />
          <main className="flex-1 overflow-y-auto p-4 md:p-6">
            <div className="max-w-7xl mx-auto space-y-5">{children}</div>
          </main>
        </div>
      </div>
    </SimulationProvider>
  );
}
