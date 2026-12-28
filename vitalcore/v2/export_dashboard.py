"""Exporta la v2 al tablero: añade el esquema V2 a los escenarios y copia sus resultados.

    python -m vitalcore.v2.export_dashboard

Primero ejecuta el exportador de la v1, que genera los escenarios base. Si se
vuelve a correr `vitalcore.run_all`, hay que repetir este paso.
"""
from __future__ import annotations

import csv
import json
import shutil

import numpy as np

from .. import export_dashboard as v1
from ..config import SimConfig, VARS, VAR_LABEL, load_frozen
from ..detector import prepare as prepare_v1
from ..evaluation import priority_ranks
from ..robustness import SENS_GRID
from ..run_all import CONF, RES
from ..simulator import generate
from . import protocol as pr
from .detector import CONF_HIGH, RULES, load_config, rebase, run_v2

NAMES = [VAR_LABEL[v] for v in VARS]
LOW_ID = "epoc-3301"


def detail(tr, i, t, det):
    ev = []
    for v in range(3):
        if tr["per"][i, v, t] or tr["lon"][i, v, t]:
            med = float(tr["med_now"][i, v, t])
            ev.append(dict(v=NAMES[v], x=float(tr["x_now"][i, v, t]), base=None if np.isnan(med) else med,
                           s=int(tr["s_now"][i, v, t]), desv=bool(tr["devc_now"][i, v, t]),
                           n=int(tr["cnt"][i, v, t]), nl=int(tr["cnt_long"][i, v, t])))
    ev.sort(key=lambda e: (-e["s"], -abs(e["x"] - (e["base"] if e["base"] is not None else e["x"]))))
    per = tr["per"][i, :, t]
    s_max = int(np.where(per, tr["s_now"][i, :, t], 0).max())
    return dict(rules=[RULES[r] for r in range(3) if tr["rule"][r, i, t]], ev=ev, s_max=s_max,
                c=int(min(max(per.sum() - 1, 0), 2)), dudosas=bool(tr["confidence"][i, t] != CONF_HIGH))


def add_v2(sid, sim, det, d1, scale2=False):
    path = v1.OUT / "escenarios" / f"{sid}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    st = generate(doc["seed"], sim).stream
    prof = [scale2] * st.P
    prep = rebase(prepare_v1(st, d1), st, det, prof)
    out = run_v2(prep, det)
    rank, act = priority_ranks(out.alert, out.score, det.active_window)
    doc["schemes"]["V2"] = dict(
        alerts=[v1._runs(a) for a in out.alert], rank=rank.tolist(),
        score=[[round(float(x), 1) for x in row] for row in act], n_alert_minutes=int(out.alert.sum()),
        details2={f"{i}:{t}": detail(out.trace, i, t, det) for i, t in np.argwhere(out.alert).tolist()})
    med = out.trace["med_now"]
    for p in doc["patients"]:
        p["scale2"] = scale2
        p["baseline"] = {NAMES[v]: [None if np.isnan(x) else float(x) for x in med[p["pid"], v]] for v in range(3)}
    # Se abre en el primer minuto con la lista más larga; no usa etiquetas
    doc["start_t"] = int(np.argmax((rank > 0).sum(axis=0)))
    doc["det2"] = dict(k=det.k, w=det.w, k_long=det.k_long, w_long=det.w_long, W=det.W, lag=det.lag)
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(sid, "inicio", doc["start_t"], "minutos-alerta", int(out.alert.sum()))


def main():
    v1.main()
    det, d1 = load_config(CONF / "frozen_params_v2.json"), load_frozen(CONF / "frozen_params.json")
    low = SimConfig(**pr.LOW_SPO2)
    idx_path = v1.OUT / "escenarios" / "index.json"
    index = json.loads(idx_path.read_text(encoding="utf-8"))
    index.append(v1.export_scenario(3301, low, d1, LOW_ID, "SpO2 habitual de 88–92 % (semilla 3301)",
                                    "20 pacientes con SpO2 habitual baja y escala 2 indicada en su perfil, 5 eventos evidentes."))
    idx_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    add_v2("prueba-101", SimConfig(), det, d1)
    add_v2("estres-205", SimConfig(n_evident=3, n_subtle=1, overlap_events=True), det, d1)
    add_v2("prueba-102", SimConfig(), det, d1)
    add_v2(LOW_ID, low, det, d1, scale2=True)

    out = v1.OUT / "resultados" / "v2"
    out.mkdir(parents=True, exist_ok=True)
    for n in ("prueba", "dificiles", "simultaneos", "risa", "matriz", "reales", "risa_extendido"):
        shutil.copyfile(RES / "v2" / f"{n}.json", out / f"{n}.json")
    label = {p: t for p, t, _ in SENS_GRID}
    with open(RES / "v2" / "sensibilidad.csv", encoding="utf-8") as fh:
        rows = [dict(etiqueta=label.get(r["param"], "Configuración base"),
                     **{k: (v if k == "param" else float(v)) for k, v in r.items()}) for r in csv.DictReader(fh)]
    (out / "sensibilidad.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
