'use client';

import React, { useState } from 'react';
import EvaluacionV1 from '@/components/EvaluacionV1';
import EvaluacionV2 from '@/components/EvaluacionV2';

export default function Evaluacion() {
  const [v, setV] = useState<'V2' | 'V1'>('V2');
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight">Evaluación del prototipo</h1>
        <div className="flex rounded-lg border border-slate-300 overflow-hidden text-sm font-semibold" role="group" aria-label="Versión evaluada">
          {([['V2', 'Versión 2'], ['V1', 'Versión 1 (informe entregado)']] as const).map(([k, l]) => (
            <button key={k} onClick={() => setV(k)} aria-pressed={v === k} className={`px-3 py-1.5 ${v === k ? 'bg-slate-900 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}>{l}</button>
          ))}
        </div>
      </div>
      {v === 'V2' ? <EvaluacionV2 /> : <EvaluacionV1 />}
    </>
  );
}
