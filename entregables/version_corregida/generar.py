"""Genera el informe corregido (v2) a partir del entregado y de results/v2/.

    python entregables/version_corregida/generar.py
    xelatex VitalCore_corregido.tex   (dos pasadas, dentro de esta carpeta)

Requiere el artículo entregado (2do_entregable/VitalCore_CFP2026-2.tex), que no está en el
repositorio público porque contiene los correos del equipo. Sin él se generan las tablas y figuras.

Las tablas y figuras salen de los resultados: no se escriben cifras a mano en ellas.
"""
import json
import re
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parents[1]
V2 = ROOT / "results" / "v2"
J = {n: json.load(open(V2 / f"{n}.json", encoding="utf-8"))
     for n in ("prueba", "simultaneos", "risa", "reales", "risa_extendido")}
P = J["prueba"]


def n(x, d=3):
    return f"{x:.{d}f}".replace(".", "{,}").replace("-", "$-$")


def ci(d, k=3):
    return f"{n(d['mean'], k)} ({n(d['lo'], k)}; {n(d['hi'], k)})"


def tabla(nombre, cols, cab, filas, nota=None):
    L = [r"\begin{tabular}{@{}" + cols + "@{}}", r"\toprule",
         " & ".join(rf"\textbf{{{c}}}" for c in cab) + r"\\", r"\midrule"]
    L += [" & ".join(f) + r"\\" for f in filas] + [r"\bottomrule"]
    if nota:
        L.append(rf"\multicolumn{{{len(cab)}}}{{@{{}}p{{0.95\columnwidth}}@{{}}}}{{\scriptsize {nota}}}")
    (AQUI / "tablas" / f"{nombre}.tex").write_text("\n".join(L + [r"\end{tabular}"]) + "\n", encoding="utf-8")


def tablas():
    E, D = P["esquemas"], P["diferencias"]
    lab = {"R1": "R1", "R2": "R2", "R1c": "R1 + calidad y persist.", "V1": "VitalCore v1", "V2": r"\textbf{VitalCore v2}",
           "sin línea base retardada": "~~sin línea base retardada", "sin regla SpO2 corroborada": r"~~sin regla de SpO\textsubscript{2}",
           "sin regla FC+FR": "~~sin regla FC+FR", "sin contexto de actividad": "~~sin actividad",
           "sin control de calidad": "~~sin control de calidad"}
    tabla("esquemas", "lcccc", ["Esquema", r"$\Sev$", "Sutiles", r"$\FA$", "Ret."],
          [[l, n(E[s]["Sev"][0]), n(E[s]["by_class"]["sutil"]["Sev"][0]), n(E[s]["FA_mean"]), n(E[s]["delay"][0], 0)]
           for s, l in lab.items()],
          r"$\FA$ por paciente-hora; Ret.: retraso mediano en minutos.")
    tabla("diferencias", "lccc", ["Frente a", r"$\Delta\FA$", r"$\Delta\Sev$", r"$\Delta R$ (min)"],
          [[l, ci(D[s]["dFA"]), ci(D[s]["dSev"]), ci(D[s]["dR"], 1)] for s, l in
           (("R1", "R1"), ("R2", "R2"), ("R1c", "R1 + c. y p."), ("V1", "v1"))])
    q = P["calidad"]
    tabla("calidad", "lrrc", ["Defecto", "Inyectados", "Detectados", r"$S_{\mathrm{cal}}$"],
          [[l, str(q[k]["injected"]), str(q[k].get("detected", q[k].get("covered"))), n(q[k]["S_cal"][0])]
           for k, l in (("invalida", "Inválida"), ("duplicada", "Duplicada"), ("retrasada", "Retrasada"),
                        ("ruidosa", "Ruidosa"), ("artefacto", "Artefacto"), ("perdida", "Pérdida de señal"))])
    S = J["simultaneos"]
    tabla("simultaneos", "ccccccc", ["$P$", r"Pos$\le n$ R1", "v1", "v2", "Inv R1", "v1", "v2"],
          [[p] + [n(S[p][s]["Pos_n"], 2) for s in ("R1", "V1", "V2")] + [n(S[p][s]["Inv"], 2) for s in ("R1", "V1", "V2")]
           for p in S])
    r, x = J["reales"]["esquemas"], J["risa"]["esquemas"]
    tabla("carga", "lcc", ["Esquema", "UCI real", "RISA (sintético)"],
          [[l, n(r[s]["por_paciente_dia"], 1), n(x[s]["por_paciente_dia"], 3)] for s, l in
           (("R1", "R1"), ("R1c", "R1 + calidad y persistencia"), ("V1", "VitalCore v1"), ("V2", "VitalCore v2"))])
    M = [("OE1", "$R$ (semillas idénticas)", f"{P['reproducibles']}/{P['n']}", "$R=1$", "Cumple"),
         ("OE2", r"$S_{\mathrm{cal}}$ mínimo; $FP_{\mathrm{cal}}$",
          f"{n(q['artefacto']['S_cal'][0])}; {n(100 * q['FP_cal']['rate'][0])}\\,\\%", "Descriptivo", "Reportado"),
         ("OE3", r"$\Sev$; $\FA$; retraso", f"{n(E['V2']['Sev'][0])}; {n(E['V2']['FA_mean'])}; {n(E['V2']['delay'][0], 0)} min",
          "Se juzga en OE5", "Reportado"),
         ("OE4", "Alertas con motivo; auditoría", f"{P['motivos']['con_motivo']}/{P['motivos']['alertas']}; "
          f"{P['auditoria']['reglas_ok']}/{P['auditoria']['n']}", r"100\,\%", "Cumple"),
         ("OE4", r"Pos$\le n$; Inv ($P=20$)", f"{n(S['20']['V2']['Pos_n'])}; {n(S['20']['V2']['Inv'])}", "Descriptivo", "Reportado")]
    for s in ("R1", "R2"):
        c = P["criterios"][s]
        ok = lambda b: "Cumple" if b else "No cumple"
        M += [("OE5", rf"$\Delta\FA$ frente a {s}", ci(D[s]["dFA"]), "IC $>0$", ok(c["i_dFA"])),
              ("OE5", rf"$\Delta R$ frente a {s} (min)", ci(D[s]["dR"], 1), r"IC sup. $\le 5$", ok(c["ii_dR"])),
              ("OE5", rf"$\Delta\Sev$ frente a {s}", ci(D[s]["dSev"]), r"IC inf. $\ge -0{,}10$", ok(c["iii_dSev"]))]
    tabla("matriz", "lllll", ["OE", "Métrica", "Resultado (IC 95 %)".replace("%", r"\,\%"), "Criterio", "Dictamen"],
          [list(m) for m in M])


def figuras():
    for f in ("fig_balance", "fig_margen", "fig_componentes"):
        shutil.copy(V2 / f"{f}.pdf", AQUI / "figuras" / f"{f}.pdf")
    plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42})
    datos = [("Pacientes con 12 h o más en observación\n(5 hospitales de EsSalud, promedio)", 60.0),
             ("Hospitales con enfermería insuficiente\n(149 supervisados)", 60.7),
             ("Emergencias sin equipamiento suficiente\n(supervisión nacional)", 52.3),
             ("Alarmas de arritmia falsas\n(12 671 anotadas, 5 UCI, EE. UU.)", 88.8)]
    fig, ax = plt.subplots(figsize=(3.5, 1.9))
    for i, (l, v) in enumerate(datos[::-1]):
        ax.barh(i, v, color="#2a78d6" if v < 80 else "#666666", height=0.55)
        ax.text(v + 1.5, i, f"{v:.1f}".replace(".", ",") + " %", va="center", fontsize=8)
    ax.set_yticks(range(4), [d[0] for d in datos[::-1]], fontsize=6.6)
    ax.set_xlim(0, 125)
    ax.set_xticks([])
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(pad=0.3)
    fig.savefig(AQUI / "figuras" / "fig_contexto.pdf")
    plt.close(fig)


def entre(t, a, b):
    i = t.index(a)
    return t[i:t.index(b, i)]


NARRATIVAS = ("Smith et al.", "Drew et al.", "Joint Commission", "Andrade-Méndez\net al.", "Orphanidou\net al.",
              "Manzano\nRamos", "Zapata-Paulini", "Rodríguez Riveros", "Vásquez\nUriarte")


def citas(t):
    for a in NARRATIVAS:
        t = t.replace(a + r"~\cite{", a + r" \citeyearpar{")
    t = t.replace("en~\\cite{ponce2017}", "en \\citet{ponce2017}")
    return re.sub(r"~?\\cite\{", r" \\citep{", t)


def documento():
    o = (ROOT / "entregables/2do_entregable/VitalCore_CFP2026-2.tex").read_text(encoding="utf-8")
    N = (AQUI / "nuevo.tex").read_text(encoding="utf-8")
    B = {m[1]: m[2].strip("\n") for m in re.finditer(r"^%%% (\w+)\n(.*?)(?=^%%% |\Z)", N, re.S | re.M)}
    pre = o[:o.index(r"\begin{document}")]
    pre = pre.replace(r"\usepackage{cite}", "\\usepackage[round,authoryear]{natbib}\n\\graphicspath{{figuras/}}")
    pre = pre.replace("Artículo completo, Avance 2", "Informe corregido tras la evaluación del jurado (v2)")
    pre = pre.replace("VitalCore_CFP2026-2.tex", "VitalCore_corregido.tex")
    intro = entre(o, r"\section{Introducción}", "Este trabajo presenta VitalCore, un prototipo de software")
    intro = intro.replace("Incorporar monitores no resuelve", B["fig_contexto"] + "\n\nIncorporar monitores no resuelve")
    normas = entre(o, r"\textbf{Normas y guías relacionadas.}", "El resto del documento se organiza")
    normas = normas.replace("Este trabajo no trata datos de pacientes, pero esas normas\ncondicionarían",
                            "Este trabajo solo usa datos simulados y una base pública desidentificada, pero esas normas\ncondicionarían")
    ant = entre(o, r"\subsection{Puntajes de Alerta Temprana}", r"\subsection{Situación Problemática}")
    ant = re.sub(r"\\subsection\{([^}]*)\}\n", r"\\textbf{\1.} ", ant)
    # se suprime la parte del marco teórico que repite la metodología
    ant = ant.replace(entre(ant, r"\textit{Métricas por evento.}", r"\textit{Inferencia.}"), "")
    sit = entre(o, r"\subsection{Situación Problemática}", r"\subsection{Problema a Resolver}")
    just = entre(o, r"\textit{Técnica:}", r"\subsection{Objetivo General}")
    tab1 = entre(o, r"% ---------- Tabla I (ancho completo)", r"% ====")
    tab1 = tab1.replace(r"\begin{table*}[t]", r"\begin{table*}[!t]")
    tab1 = tab1.replace("aporte\nde cada componente mediante variantes acumuladas", "aporte\nde cada componente al quitarlo")
    tab1 = tab1.replace("auditar una muestra de alertas recalculando $S$ desde su traza", "auditar una muestra con otra implementación")
    tab1 = tab1.replace("muestra auditada con su\ntraza", "muestra auditada")
    tab1 = tab1.replace("los cinco tipos", "los seis tipos")
    req = entre(o, "El diseño cumple cinco requisitos.", r"\subsection{Generador de Escenarios (OE1)}")
    gen = entre(o, r"\subsection{Generador de Escenarios (OE1)}", "Como verificación externa, el detector")
    gen = gen.replace("En los experimentos, cada escenario", "Cada escenario")
    cal = entre(o, r"\subsection{Control de Calidad (OE2)}", r"\subsection{Detección Fisiológica (OE3)}")
    cal = cal.replace("indicador $I_{\\mathrm{cal}}$ de la Sección~III-D", "nivel de confianza de la Sección~III-D")
    news = entre(o, "\\begin{table}[t]\n\\caption{Bandas del NEWS2", "Las referencias de comparación son dos.")
    cuerpo = [r"\begin{document}", B["titulo"], intro + B["presenta"], normas, B["organiza"],
              "\\section{Antecedentes}\n\n\\subsection{Revisión Teórica y Nacional}\n" + ant, sit, B["problema"],
              "\\textbf{Justificación.} " + just, tab1, B["alcance"], req, gen, B["externos"], cal, B["detector"], news,
              B["protocolo"], B["resultados"], B["conclusiones"], B["anexo"], B["referencias"], r"\end{document}"]
    (AQUI / "VitalCore_corregido.tex").write_text(citas(pre + "\n\n".join(cuerpo)) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    tablas()
    figuras()
    if (ROOT / "entregables/2do_entregable/VitalCore_CFP2026-2.tex").exists():
        documento()
    else:
        print("Falta el artículo entregado: se conserva VitalCore_corregido.tex")
