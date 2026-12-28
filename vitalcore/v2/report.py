"""Matriz por objetivo y figuras de la v2, generadas solo desde results/v2/."""
import csv
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT, GRID, BLUE = "#191919", "#666666", "#dddddd", "#257de0"
RC = {"font.family": "sans-serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
      "axes.edgecolor": SOFT, "axes.linewidth": 0.6, "xtick.color": SOFT, "ytick.color": INK, "text.color": INK,
      "axes.labelcolor": INK, "pdf.fonttype": 42}
NAMES = {"R1": "R1", "R2": "R2", "R1c": "R1 con calidad y persistencia", "V1": "VitalCore v1", "V2": "VitalCore v2"}


def num(x, d=3):
    s = f"{round(x, d) + 0.0:.{d}f}"          # + 0.0 evita "-0,000"
    return s.replace(".", ",").replace("-", "−")


def ci(d, n=3):
    return f"{num(d['mean'], n)} ({num(d['lo'], n)}; {num(d['hi'], n)})"


def _save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None}, bbox_inches="tight")
    fig.savefig(out / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_balance(P, out):
    """Sensibilidad frente a falsas alertas (escala logarítmica)."""
    fig, ax = plt.subplots(figsize=(5.2, 3.1))
    for s, name in NAMES.items():
        a = P["esquemas"][s]
        c = BLUE if s == "V2" else SOFT
        sev, lo, hi = a["Sev"]
        ax.plot([a["FA_mean"]] * 2, [lo, hi], color=c, lw=1.4)
        ax.plot(a["FA_mean"], sev, "o", color=c, ms=7, mec="white", mew=1.2)
        right = s != "R1"
        ax.annotate(name, (a["FA_mean"], sev), xytext=(9 if right else -9, 14 if s == "R1c" else 0), textcoords="offset points",
                    ha="left" if right else "right", va="center", weight="bold" if s == "V2" else "normal")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 1.2)
    ax.set_ylim(0.55, 1.03)
    ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.01, 0.03, 0.1, 0.3, 1]))
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ","))
    ax.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} %")
    ax.grid(axis="y", color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    ax.set_xlabel("Falsas alertas por paciente-hora (escala logarítmica)")
    ax.set_ylabel("Eventos detectados")
    _save(fig, out, "fig_balance")


def fig_margen(P, H, sens, out):
    """Diferencia de sensibilidad frente a R1 y margen de no inferioridad."""
    rows = [("v1, prueba", P["diferencias"]["V1 frente a R1"]["dSev"], SOFT),
            ("v2, prueba", P["diferencias"]["R1"]["dSev"], BLUE)]
    rows += [("v2, " + v["etiqueta"][0].lower() + v["etiqueta"][1:], v["dSev_R1"], BLUE) for k, v in H.items()
             if not k.startswith("spo2")]
    s = next(r for r in sens if r["param"] == "noise_scale" and float(r["valor"]) == 2)
    rows.append(("v2, ruido ×2", dict(mean=float(s["dSev"]), lo=float(s["dSev_lo"]), hi=float(s["dSev_hi"])), BLUE))
    rows = [(a.replace("fC ", "FC "), b, c) for a, b, c in rows]
    fig, ax = plt.subplots(figsize=(5.2, 0.27 * len(rows) + 0.8))
    for y, (_, d, c) in enumerate(rows[::-1]):
        ax.plot([d["lo"], d["hi"]], [y, y], color=c, lw=2)
        ax.plot(d["mean"], y, "o", color=c, ms=6, mec="white", mew=1)
    ax.axvline(0, color=SOFT, lw=0.7)
    ax.axvline(-0.10, color=INK, lw=0.9, ls="--")
    ax.annotate("margen −0,10", (-0.10, len(rows) - 0.45), ha="center", va="bottom", fontsize=7)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.05))
    ax.xaxis.set_major_formatter(lambda v, _: num(v, 2))
    ax.set_xlabel("Diferencia de sensibilidad frente a R1 (IC 95 %)")
    _save(fig, out, "fig_margen")


def fig_componentes(P, out):
    """Qué cambia al quitar cada componente de la v2."""
    keys = [k for k in P["esquemas"] if k.startswith("sin ")]
    fig, axes = plt.subplots(1, 2, figsize=(6.2, 2.1), sharey=True)
    E = P["esquemas"]
    for ax, get, fmt, title in (
            (axes[0], lambda a: a["by_class"]["sutil"]["Sev"][0], lambda v: f"{100 * v:.0f} %", "Eventos sutiles detectados"),
            (axes[1], lambda a: a["FA_mean"], lambda v: num(v), "Falsas alertas por paciente-hora")):
        base = get(E["V2"])
        ax.axvline(base, color=BLUE, lw=1.2)
        for y, k in enumerate(keys[::-1]):
            v = get(E[k])
            ax.plot([base, v], [y, y], color=SOFT, lw=1.4)
            ax.plot(v, y, "o", color=SOFT, ms=6, mec="white", mew=1)
            left = v < base
            ax.annotate(fmt(v), (v, y), xytext=(-6 if left else 6, 0), textcoords="offset points",
                        ha="right" if left else "left", va="center", fontsize=7)
        ax.set_title(f"{title}\n(línea azul: v2 completa, {fmt(base)})", fontsize=7.5, loc="left")
        ax.set_yticks(range(len(keys)), [k[0].upper() + k[1:] for k in keys[::-1]])
        ax.set_ylim(-0.6, len(keys) - 0.4)
        ax.tick_params(axis="y", length=0)
        ax.margins(x=0.3)
    axes[0].xaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f} %")
    axes[1].xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.02))
    axes[1].xaxis.set_major_formatter(lambda v, _: num(v, 2))
    fig.tight_layout(w_pad=1.5)
    _save(fig, out, "fig_componentes")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
                     ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def build(out, frozen):
    J = lambda n: json.load(open(out / n, encoding="utf-8"))
    P, H, S, R = J("prueba.json"), J("dificiles.json"), J("simultaneos.json"), J("risa.json")
    sens = list(csv.DictReader(open(out / "sensibilidad.csv", encoding="utf-8")))
    det = json.load(open(frozen, encoding="utf-8"))["det_config"]
    with plt.rc_context(RC):
        fig_balance(P, out)
        fig_margen(P, H, sens, out)
        fig_componentes(P, out)
    E, D, q, a = P["esquemas"], P["diferencias"], P["calidad"], P["auditoria"]
    ok = lambda c: "Cumple" if c else "No cumple"
    tipos = ("invalida", "duplicada", "retrasada", "ruidosa", "artefacto", "perdida")
    peor = min(tipos, key=lambda k: q[k]["S_cal"][0])
    cab = ("OE", "Métrica", "Resultado", "Criterio", "Dictamen")
    filas = [
        ("OE1", "Semillas reproducibles", f"{P['reproducibles']}/{P['n']}", "R = 1", ok(P["reproducibles"] == P["n"])),
        ("OE2", "Defectos detectados", f"mínimo {num(q[peor]['S_cal'][0])} ({peor}); falsos {num(100 * q['FP_cal']['rate'][0], 3)} %",
         "Descriptivo", "Reportado; los defectos siguen reglas conocidas"),
        ("OE3", "Sensibilidad y retraso", f"{num(E['V2']['Sev'][0])}; mediana {E['V2']['delay'][0]:.0f} min", "Se juzga en OE5", "Reportado"),
        ("OE4", "Alertas con motivo", f"{P['motivos']['con_motivo']}/{P['motivos']['alertas']}", "C_mot = 1",
         ok(P["motivos"]["con_motivo"] == P["motivos"]["alertas"])),
        ("OE4", "Auditoría independiente", f"reglas {a['reglas_ok']}/{a['n']}, puntaje {a['puntaje_ok']}/{a['n']}", "Coincidencia total",
         ok(a["reglas_ok"] == a["puntaje_ok"] == a["n"])),
        ("OE4", "Orden con 3–5 eventos simultáneos (P = 20)",
         f"Pos ≤ n: {num(S['20']['V2']['Pos_n'])}; inversiones {num(S['20']['V2']['Inv'])}", "Descriptivo", "Reportado"),
        *[("OE5", f"{t} frente a {r}", ci(D[r][k], n), crit, ok(P["criterios"][r][c]))
          for r in ("R1", "R2") for t, k, c, crit, n in (
              ("ΔFA", "dFA", "i_dFA", "IC > 0", 3), ("ΔR (min)", "dR", "ii_dR", f"IC sup. ≤ {det['w']}", 2),
              ("ΔSev", "dSev", "iii_dSev", "IC inf. ≥ −0,10", 3))]]
    matriz = table(cab, filas)
    (out / "matriz.json").write_text(json.dumps([dict(zip(cab, f)) for f in filas], ensure_ascii=False, indent=1),
                                     encoding="utf-8", newline="\n")
    esquemas = table(("Esquema", "Sev", "Sutiles", "FA por paciente-hora", "FA por paciente-día", "Retraso (min)", "Inversiones"), [
        (NAMES.get(k, k), num(e["Sev"][0]), num(e["by_class"]["sutil"]["Sev"][0]), num(e["FA_mean"]), num(e["FA_dia"], 2),
         f"{e['delay'][0]:.0f}", num(e["inversion_rate"])) for k, e in E.items()])
    difs = table(("Referencia", "ΔFA (ref. − v2)", "ΔSev (v2 − ref.)", "ΔR (v2 − ref.)"), [
        (NAMES[r], ci(D[r]["dFA"]), ci(D[r]["dSev"]), ci(D[r]["dR"], 2)) for r in ("R1", "R2", "R1c", "V1")])
    dific = table(("Escenario", "Sev v1", "Sev v2", "FA R1", "FA v1", "FA v2", "ΔSev frente a R1", "Margen"), [
        (v["etiqueta"], *(num(v["esquemas"][s]["Sev"][0]) for s in ("V1", "V2")), *(num(v["esquemas"][s]["FA"]) for s in ("R1", "V1", "V2")),
         ci(v["dSev_R1"]), ok(v["dSev_R1"]["lo"] >= -0.10)) for v in H.values()])
    simul = table(("Pacientes", "Pos ≤ n: R1", "R2", "R1c", "v1", "v2", "Inversiones: R1", "R2", "R1c", "v1", "v2"), [
        (p, *(num(x[s]["Pos_n"]) for s in ("R1", "R2", "R1c", "V1", "V2")), *(num(x[s]["Inv"]) for s in ("R1", "R2", "R1c", "V1", "V2")))
        for p, x in S.items()])
    sensi = table(("Cambio", "Valor", "Sev", "FA", "ΔSev frente a R1", "Margen"), [
        (r["param"], num(float(r["valor"]), 2), num(float(r["Sev"])), num(float(r["FA"])),
         f"{num(float(r['dSev']))} ({num(float(r['dSev_lo']))}; {num(float(r['dSev_hi']))})", ok(float(r["dSev_lo"]) >= -0.10)) for r in sens])
    ris = table(("Esquema", "Episodios", "Pacientes con alerta", "Episodios por paciente-día"), [
        (NAMES[k], v["episodios"], v["pacientes"], num(v["por_paciente_dia"])) for k, v in R["esquemas"].items()])
    conf = table(("Confianza", "Episodios verdaderos", "Episodios falsos"), [(k, v["verdaderos"], v["falsos"]) for k, v in P["confianza"].items()])
    md = f"""# Resultados de VitalCore v2

Generado por `python -m vitalcore.v2.run informe` desde `results/v2/`. No editar a mano.
Datos simulados; no demuestra beneficio clínico. R1 y R2 son referencias parciales basadas en NEWS2 (FC, SpO2 y FR).

Parámetros congelados: k={det['k']}, w={det['w']}, persistencia larga {det['k_long']} de {det['w_long']}, línea base de {det['W']} lecturas sin las últimas {det['lag']}.
Prueba: semillas {P['semillas'][0]}–{P['semillas'][1]}, {E['V2']['by_class']['evidente']['n'] + E['V2']['by_class']['sutil']['n']} eventos.

## Matriz por objetivo específico
{matriz}

## Esquemas y aporte de cada componente
{esquemas}

![Balance](../results/v2/fig_balance.png)

![Componentes](../results/v2/fig_componentes.png)

## Diferencias pareadas (IC 95 %)
{difs}

R1 alerta en el {num(100 * P['azar']['R1'], 1)} % de ventanas equivalentes de pacientes sin evento; la v2, en el {num(100 * P['azar']['V2'], 1)} %.

## Escenarios difíciles
{dific}

![Margen](../results/v2/fig_margen.png)

## Eventos simultáneos
{simul}

## Sensibilidad al simulador
{sensi}

## Nivel de confianza
{conf}

## RISA (sintético y sin etiquetas: solo carga de alertas)
{ris}

Reglas que iniciaron los episodios de la v2: {', '.join(f'{k} {v}' for k, v in R['reglas_v2'].items())}.
"""
    path = out.parent.parent / "docs" / "resultados_v2.md"
    path.write_text(md, encoding="utf-8", newline="\n")
    print("escrito", path)
