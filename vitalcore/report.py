"""Fragmentos LaTeX con el formato del artículo (coma decimal, espacio fino de miles)."""
from __future__ import annotations

import math

from .config import SCHEMES, SCHEME_LABEL


def num(x, d=3):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "--"
    s = f"{x:.{d}f}"
    neg = s.startswith("-")
    s = s.lstrip("-")
    ent, _, dec = s.partition(".")
    if len(ent) > 3:
        groups = []
        while len(ent) > 3:
            groups.insert(0, ent[-3:])
            ent = ent[:-3]
        groups.insert(0, ent)
        ent = "\\,".join(groups)
    out = ent + ("{,}" + dec if dec else "")
    return ("$-$" if neg else "") + out


def integer(n):
    return num(float(n), 0)


def ci(t, d=3, sep="--"):
    p, lo, hi = t
    return f"{num(p, d)} ({num(lo, d)}{sep}{num(hi, d)})"


def tab_calidad(qagg) -> str:
    names = [("invalida", "Inválida"), ("duplicada", "Duplicada"),
             ("retrasada", "Retrasada"), ("ruidosa", "Ruidosa")]
    lines = []
    for key, label in names:
        r = qagg[key]
        lines.append(f"{label} & {integer(r['injected'])} & {integer(r['detected'])} & "
                     f"{ci(r['S_cal'])}\\\\")
    p = qagg["perdida"]
    lines.append(f"Pérdida de señal & {integer(p['injected'])} & "
                 f"{integer(p['covered'])}\\textsuperscript{{a}} & {ci(p['S_cal'])}\\\\")
    body = "\n".join(lines)
    note = (f"\\textsuperscript{{a}}Cubiertas por "
            f"{integer(p['declarations'] - p['false_declarations'])} "
            f"declaraciones de información insuficiente; otras "
            f"{integer(p['false_declarations'])} declaraciones no tuvieron pérdida asociada.")
    return (
        "\\begin{tabular}{@{}lrrc@{}}\n\\toprule\n"
        "\\textbf{Defecto} & \\textbf{Inyectados} & \\textbf{Detectados} & "
        "$\\boldsymbol{S_{\\mathrm{cal}}}$ \\textbf{(IC 95\\,\\%)}\\\\\n\\midrule\n"
        f"{body}\n\\bottomrule\n"
        f"\\multicolumn{{4}}{{@{{}}p{{0.95\\columnwidth}}@{{}}}}{{\\scriptsize {note}}}\n"
        "\\end{tabular}\n")


def tab_esquemas(agg) -> str:
    lines = []
    for s in SCHEMES:
        a = agg[s]
        d = a["delay"]
        lines.append(f"{SCHEME_LABEL[s]} & {ci(a['Sev'])} & {num(a['FA_mean'])} & "
                     f"{num(d[0], 0)} ({num(d[1], 0)}--{num(d[2], 0)}) & "
                     f"{num(a['pos_le3'], 2)}\\\\")
    return (
        "\\begin{tabular}{@{}lcccc@{}}\n\\toprule\n"
        "\\textbf{Esquema} & $\\boldsymbol{\\Sev}$ \\textbf{(IC 95\\,\\%)} & "
        "$\\boldsymbol{\\FA}$ & $\\boldsymbol{R}$ \\textbf{(min)} & "
        "$\\boldsymbol{\\mathit{Pos}\\le 3}$\\\\\n\\midrule\n"
        + "\n".join(lines) + "\n\\bottomrule\n"
        "\\multicolumn{5}{@{}p{0.97\\columnwidth}@{}}{\\scriptsize $\\Sev$: sensibilidad\n"
        "por evento, con intervalo de Wilson; $\\FA$: falsas alertas por\n"
        "paciente-hora (media de los escenarios); $R$: mediana (rango\n"
        "intercuartílico) del retraso; $\\mathit{Pos}\\le 3$: proporción de eventos\n"
        "entre los tres primeros de la lista.}\n\\end{tabular}\n")


def _d(x, d=3):
    return f"{num(x['mean'], d)} ({num(x['lo'], d)}; {num(x['hi'], d)})"


def tab_diferencias(diffs) -> str:
    r1, r2 = diffs["R1"], diffs["R2"]
    return (
        "\\begin{tabular}{@{}lcc@{}}\n\\toprule\n"
        "\\textbf{Diferencia} & \\textbf{Frente a R1} & \\textbf{Frente a R2}\\\\\n\\midrule\n"
        f"$\\Delta\\FA$ (1/pac$\\cdot$h) & {_d(r1['dFA'])} & {_d(r2['dFA'])}\\\\\n"
        f"$\\Delta\\Sev$ & {_d(r1['dSev'])} & {_d(r2['dSev'])}\\\\\n"
        f"$\\Delta R$ (min) & {_d(r1['dR'], 1)} & {_d(r2['dR'], 1)}\\\\\n"
        "\\bottomrule\n"
        "\\multicolumn{3}{@{}p{0.95\\columnwidth}@{}}{\\scriptsize Definiciones en la\n"
        "Tabla~\\ref{tab:oe} (OE5). $\\Delta R$ promedia, por escenario, la diferencia\n"
        "de las medianas de retraso; por eso difiere de la diferencia entre las\n"
        "medianas globales de la Tabla~\\ref{tab:res}.}\n\\end{tabular}\n")


def tab_estres(stress, schemes=("R1", "R2", "VC")) -> str:
    Ps = sorted(stress.keys())
    lines = []
    for s in schemes:
        cells = []
        for P in Ps:
            a = stress[P]["schemes"][s]
            inv = a["inversion_rate"]
            cells.append(f"{num(a['pos_le_nsim'], 2)} & {num(inv, 2) if inv is not None else '--'}")
        lines.append(f"{SCHEME_LABEL[s]} & " + " & ".join(cells) + "\\\\")
    head = " & ".join(f"\\multicolumn{{2}}{{c}}{{$P={P}$}}" for P in Ps)
    sub = " & ".join("$\\mathit{Pos}\\le n$ & Inv." for _ in Ps)
    cm = " ".join(f"\\cmidrule(lr){{{2 + 2 * j}-{3 + 2 * j}}}" for j in range(len(Ps)))
    return (
        "\\begin{tabular}{@{}l" + "cc" * len(Ps) + "@{}}\n\\toprule\n"
        f" & {head}\\\\\n{cm}\n\\textbf{{Esquema}} & {sub}\\\\\n\\midrule\n"
        + "\n".join(lines) + "\n\\bottomrule\n"
        f"\\multicolumn{{{1 + 2 * len(Ps)}}}{{@{{}}p{{0.97\\columnwidth}}@{{}}}}{{\\scriptsize "
        "$\\mathit{Pos}\\le n$: proporción de eventos cuyo paciente ocupó una de las $n$\n"
        "primeras posiciones, con $n$ el número de eventos simultáneos (3 a 5);\n"
        "Inv.: fracción de minutos-evento en lista con un paciente sin evento por encima.}\n"
        "\\end{tabular}\n")


def tab_sensibilidad(rows) -> str:
    base = next(r for r in rows if r["is_base"])
    ordered = [base] + [r for r in rows if not r["is_base"]]
    lines = []
    last = None
    short = {"noise_scale": "Ruido", "phi": "AR(1) $\\varphi$", "loss_rate": "Pérdidas/pac.",
             "act_recall": "Indicador act.", "subtle_scale": "Ev. sutiles"}
    for r in ordered:
        lab = short[r["param"]] if r["param"] != last else ""
        last = r["param"]
        v = r["value"]
        vs = {"noise_scale": f"$\\times${num(v, 1)}", "phi": num(v, 1),
              "loss_rate": num(v, 1), "act_recall": f"{int(round(v * 100))}\\,\\%",
              "subtle_scale": f"$\\times${num(v, 2)}"}[r["param"]]
        if r is base:
            lab, vs, last = "Base", "--", None
        lines.append(f"{lab} & {vs} & {num(r['Sev_VC'], 2)} & {num(r['FA_VC'], 3)} & "
                     f"{num(r['dFA']['mean'], 2)} & {_d(r['dSev'], 2)}\\\\")
    return (
        "\\begin{tabular}{@{}llcccc@{}}\n\\toprule\n"
        "\\textbf{Parámetro} & \\textbf{Valor} & $\\boldsymbol{\\Sev}$ & "
        "$\\boldsymbol{\\FA}$ & $\\boldsymbol{\\Delta\\FA}$ & $\\boldsymbol{\\Delta\\Sev}$ \\textbf{(IC 95\\,\\%)}\\\\\n\\midrule\n"
        + "\n".join(lines) + "\n\\bottomrule\n"
        "\\multicolumn{6}{@{}p{0.97\\columnwidth}@{}}{\\scriptsize $\\Sev$ y $\\FA$ de VC;\n"
        "diferencias frente a R1 (media e IC 95\\,\\% por bootstrap; 30 semillas, 301--330).\n"
        "Todos los IC de $\\Delta\\FA$ excluyen el 0.}\n"
        "\\end{tabular}\n")


def tab_risa(rs) -> str:
    lines = []
    for s in ("R1", "R2", "+Calidad", "VC"):
        a = rs["schemes"][s]
        lines.append(f"{SCHEME_LABEL[s]} & {integer(a['episodes'])} & "
                     f"{num(a['episodes_per_patient_day'], 3)} & "
                     f"{integer(a['patients_with_alert'])}\\\\")
    note = (f"{integer(rs['patients'])} pacientes de observación hospitalaria, "
            f"{integer(round(rs['patient_hours']))} paciente-hora, una lectura por "
            "variable cada 20~min. Sin etiquetas: no se mide sensibilidad.")
    return (
        "\\begin{tabular}{@{}lccc@{}}\n\\toprule\n"
        "\\textbf{Esquema} & \\textbf{Episodios} & \\textbf{Por pac.-día} & "
        "\\textbf{Pac. con alerta}\\\\\n\\midrule\n"
        + "\n".join(lines) + "\n\\bottomrule\n"
        f"\\multicolumn{{4}}{{@{{}}p{{0.95\\columnwidth}}@{{}}}}{{\\scriptsize {note}}}\n"
        "\\end{tabular}\n")
