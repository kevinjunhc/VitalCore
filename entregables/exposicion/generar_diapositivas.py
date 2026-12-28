"""Diapositivas sobre la plantilla oficial de la FIEE.

    python entregables/exposicion/generar_diapositivas.py            # versión pública, sin datos personales
    python entregables/exposicion/generar_diapositivas.py privado    # lee equipo.json (no versionado)

Las cifras salen de results/v2/.
"""
import copy
import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches as I, Pt

from guion import GUION

AQUI = Path(__file__).resolve().parent
V2 = AQUI.parents[1] / "results" / "v2"
P, U, X, S = (json.load(open(V2 / f"{n}.json", encoding="utf-8")) for n in ("prueba", "reales", "risa_extendido", "simultaneos"))
E, D = P["esquemas"], P["diferencias"]
ROJO, GRIS, TINTA, BLANCO, SUAVE, ROSA = (RGBColor.from_string(c) for c in ("AE000B", "7A7A7A", "262626", "FFFFFF", "D9D9D9", "F7E3E4"))


def n(x, d=1):
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


prs = Presentation(AQUI / "plantilla_FIEE.pptx")
T = list(prs.slides)
LAY = T[3].slide_layout


def borrar(shape):
    shape._element.getparent().remove(shape._element)


def titulo(s, t):
    ph = s.shapes.title
    p = ph.text_frame.paragraphs[0]
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    r = p.runs[0] if p.runs else p.add_run()
    r.text = t
    r.font.size, r.font.bold, r.font.color.rgb = Pt(34), True, BLANCO


def nueva(t, base=None):
    s = base or prs.slides.add_slide(LAY)
    titulo(s, t)
    for sh in list(s.shapes):
        if sh != s.shapes.title and not sh.is_placeholder or (sh.is_placeholder and sh.placeholder_format.idx != 0):
            borrar(sh)
    return s


def texto(s, x, y, w, h, parrafos, size=18, color=TINTA, align=None, anchor=MSO_ANCHOR.TOP, vineta=False, sep=8):
    tb = s.shapes.add_textbox(I(x), I(y), I(w), I(h))
    llenar(tb.text_frame, parrafos, size, color, align, anchor, vineta, sep)
    return tb


def llenar(tf, parrafos, size=18, color=TINTA, align=None, anchor=MSO_ANCHOR.TOP, vineta=False, sep=8):
    tf.word_wrap, tf.vertical_anchor = True, anchor
    for m in ("margin_left", "margin_right"):
        setattr(tf, m, I(0.08))
    for i, p in enumerate([parrafos] if isinstance(parrafos, str) else parrafos):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.space_after = Pt(sep)
        if align:
            par.alignment = align
        if vineta:
            pPr = par._p.get_or_add_pPr()
            pPr.set("marL", "285750"); pPr.set("indent", "-285750")
            b = pPr.makeelement(qn("a:buChar"), {"char": "•"}); pPr.append(b)
        for j, trozo in enumerate(p.split("**")):
            if trozo:
                r = par.add_run(); r.text = trozo
                r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(size), j % 2 == 1, color, "Calibri"


def caja(s, x, y, w, h, parrafos, size=16, fondo=BLANCO, color=TINTA, align=PP_ALIGN.CENTER, forma=MSO_SHAPE.ROUNDED_RECTANGLE, sep=4):
    c = s.shapes.add_shape(forma, I(x), I(y), I(w), I(h))
    if forma == MSO_SHAPE.ROUNDED_RECTANGLE:
        c.adjustments[0] = 0.06
    c.fill.solid(); c.fill.fore_color.rgb = fondo
    c.line.color.rgb = SUAVE if fondo in (BLANCO, ROSA) else fondo
    c.line.width = Pt(0.75); c.shadow.inherit = False
    llenar(c.text_frame, parrafos, size, color, align, MSO_ANCHOR.MIDDLE, sep=sep)
    return c


def flecha(s, x1, y1, x2, y2):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
    c.line.color.rgb, c.line.width = TINTA, Pt(2)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))


def tabla(s, x, y, anchos, filas, size=14, alto=0.42, resaltar=(), centro=()):
    t = s.shapes.add_table(len(filas), len(anchos), I(x), I(y), I(sum(anchos)), I(alto * len(filas))).table
    tp = t._tbl.tblPr
    tp.set("bandRow", "0")
    for j, a in enumerate(anchos):
        t.columns[j].width = I(a)
    for i, f in enumerate(filas):
        t.rows[i].height = I(alto)
        for j, v in enumerate(f):
            c = t.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = TINTA if i == 0 else ROSA if i in resaltar else BLANCO
            c.margin_top = c.margin_bottom = I(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            llenar(c.text_frame, f"**{v}**" if i == 0 or i in resaltar else v, size, BLANCO if i == 0 else TINTA,
                   PP_ALIGN.CENTER if j in centro else None, MSO_ANCHOR.MIDDLE, sep=0)
    return t


def barras(s, x, y, w, h, tit, cats, vals, fmt, rojos=(), maxi=None, size=14, horizontal=True):
    cd = CategoryChartData(); cd.categories = cats; cd.add_series(tit, vals)
    ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED,
                            I(x), I(y), I(w), I(h), cd).chart
    ch.has_legend, ch.has_title = False, True
    ch.chart_title.include_in_layout = False
    r = ch.chart_title.text_frame.paragraphs[0].add_run()
    r.text = tit; r.font.size, r.font.bold, r.font.color.rgb = Pt(16), True, TINTA
    ch.font.size, ch.font.name, ch.font.color.rgb = Pt(size), "Calibri", TINTA
    ca, va = ch.category_axis, ch.value_axis
    ca.reverse_order = horizontal
    ca.format.line.color.rgb = GRIS
    ca.has_major_gridlines = va.has_major_gridlines = False
    va.visible, va.minimum_scale = False, 0
    if maxi:
        va.maximum_scale = maxi
    pl = ch.plots[0]
    pl.gap_width, pl.has_data_labels = 55, True
    dl = pl.data_labels
    dl.number_format, dl.number_format_is_linked, dl.position = fmt, False, XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold = Pt(size + 2), True
    for i in range(len(vals)):
        punto = pl.series[0].points[i]
        punto.format.fill.solid()
        punto.format.fill.fore_color.rgb = ROJO if i in rojos else GRIS
        # etiqueta fija: PowerPoint usaría el separador decimal de cada computadora
        et = punto.data_label
        run = et.text_frame.paragraphs[0].add_run()
        run.text = n(vals[i], fmt.split('"')[0].count("0") - 1) + (" %" if "%" in fmt else "")
        run.font.size, run.font.bold, run.font.color.rgb = Pt(size + 2), True, TINTA
        et.position = XL_LABEL_POSITION.OUTSIDE_END
    return ch


def pie(s, t):
    texto(s, 1.15, 6.88, 11.6, 0.4, t, size=12, color=RGBColor.from_string("595959"))


# ---- datos personales: solo en la versión privada
priv = len(sys.argv) > 1 and sys.argv[1] == "privado"
EQ = json.load(open(AQUI / "equipo.json", encoding="utf-8")) if priv else dict(
    correo="", equipo=[["Kevin Junnior", "Huaripata Campos", ""], ["Cesar Augusto", "Caqui Vásquez", ""], ["Piero Alessandro", "Nuñez Jara", ""]])

# 1. Portada
s = T[0]
s.shapes.title.text_frame.paragraphs[0].runs[0].text = ("VitalCore: Simulación y Evaluación de Alertas Fisiológicas y Priorización de "
                                                       "Pacientes en Salas de Observación del Perú Frente a Umbrales NEWS2")
s.shapes.title.text_frame.paragraphs[0].runs[0].font.size = Pt(28)
s.shapes.title.text_frame.paragraphs[0].runs[0].font.bold = True
s.shapes.title.top, s.shapes.title.height = I(1.5), I(1.95)
sub = [x for x in s.placeholders if x.placeholder_format.idx == 1][0]
for p in list(sub.text_frame.paragraphs)[1:]:
    p._p.getparent().remove(p._p)
sub.text_frame._txBody.bodyPr.clear()
lin = ["Escuela profesional: **Ingeniería de Telecomunicaciones**", "Feria y Concurso de Proyectos FIEE 2026-2",
       "Categoría: **1A** · Área: **TIC**"] + ([f"Correo de coordinación: {EQ['correo']}"] if EQ["correo"] else []) + ["Semestre: 2026-2"]
llenar(sub.text_frame, lin, 20, align=PP_ALIGN.CENTER, sep=6)
sub.top, sub.height = I(3.75), I(2.4)

# 2. Integrantes (tabla de la plantilla, sin las filas sobrantes)
s = T[2]
titulo(s, "Integrantes")
g = [x for x in s.shapes if x.has_table][0]
tb = g.table
while len(tb.rows) > 4:
    tb._tbl.remove(tb._tbl.tr_lst[-1])
for i, f in enumerate(EQ["equipo"], 1):
    tb.rows[i].height = I(1.25)
    for j, v in enumerate(f):
        llenar(tb.cell(i, j).text_frame, v, 18, anchor=MSO_ANCHOR.MIDDLE, sep=0)
        tb.cell(i, j).vertical_anchor = MSO_ANCHOR.MIDDLE
g.top = I(1.95)
# La foto se toma de fotos/<primer nombre>.jpg|png. Una columna sin ningún dato no se muestra.
FOTOS = [next((q for q in sorted((AQUI / "fotos").glob(f[0].split()[0] + ".*"))), None) if priv else None for f in EQ["equipo"]]
quedan = [j for j in range(5) if (any(FOTOS) if j == 4 else j < 2 or any(len(f) > j and f[j] for f in EQ["equipo"]))]
for j in reversed([j for j in range(5) if j not in quedan]):
    tb._tbl.tblGrid.remove(tb._tbl.tblGrid.gridCol_lst[j])
    for tr in tb._tbl.tr_lst:
        tr.remove(tr.tc_lst[j])
ancho = 11.86 / len(quedan)
for c in tb.rows[0].cells:
    t_ = c.text_frame.text
    c.text_frame.clear()
    llenar(c.text_frame, f"**{t_}**", 18, align=PP_ALIGN.CENTER, sep=0)
for c in tb.columns:
    c.width = I(ancho)
g.width = I(11.86)
for i, q in enumerate(FOTOS):
    if q:
        foto = ImageOps.fit(ImageOps.exif_transpose(Image.open(q)).convert("RGB"), (500, 500), centering=(0.5, 0.3))
        mem = BytesIO()
        foto.save(mem, "JPEG", quality=90)
        im = s.shapes.add_picture(mem, 0, 0, I(1.13), I(1.13))
        im.left, im.top = I(1.12 + ancho * (len(quedan) - 0.5) - 0.565), I(1.95) + tb.rows[0].height + I(1.25 * i + 0.06)
        im._element.nvPicPr.cNvPr.set("descr", "Foto de " + EQ["equipo"][i][0])
texto(s, 1.12, 6.45, 11.8, 0.4, "Exponen: **Kevin Huaripata** y **Piero Nuñez**", 18)

# 3. Introducción
s = nueva("Introducción: muchas alarmas y poco personal", T[3])
barras(s, 1.1, 1.75, 7.6, 4.9, "Porcentajes publicados (cada barra, una población distinta)",
       ["Pacientes con 12 h o más en observación, EsSalud", "Hospitales con enfermería insuficiente, Perú",
        "Emergencias sin equipamiento suficiente, Perú", "Alarmas de arritmia falsas, UCI de EE. UU."],
       [60.0, 60.7, 52.3, 88.8], '0.0" %"', rojos=(3,), maxi=105)
caja(s, 9.0, 2.0, 3.8, 1.95, ["**Fatiga de alarmas**", "Cuando casi todo suena, el personal puede dejar de responder"], 18, ROJO, BLANCO)
caja(s, 9.0, 4.25, 3.8, 1.95, ["**La pregunta**", "¿A qué paciente reviso primero, y por qué?"], 18)
pie(s, "Fuentes: Gestión (2026a); Ponce-Varillas (2017); Drew et al. (2014).")

# 4. Antecedentes
s = nueva("Antecedentes: qué existe y qué falta", T[4])
tabla(s, 1.12, 1.95, [3.3, 4.6, 3.8], [
    ["Trabajo", "Qué aporta", "Qué no cubre"],
    ["NEWS (Smith et al., 2013)", "Puntaje que predice deterioro; AUROC 0,894 para muerte en 24 h", "Mira un instante, no la evolución"],
    ["Reto PhysioNet (Clifford et al., 2016)", "Menos falsas alarmas de arritmia en UCI", "No ordena a varios pacientes"],
    ["Bejarano y Manzano (2021), Trujillo", "Prototipo de bajo costo: pulso, SpO₂ y temperatura", "Sin alarmas"],
    ["Rodríguez (2025), U. Continental", "Detecta anomalías en signos vitales", "Sin prioridad entre pacientes"],
    ["VitalCore", "Calidad, persistencia, historial y actividad", "Falta validación clínica"]], 16, 0.7, resaltar=(5,))
pie(s, "Búsqueda en ALICIA (CONCYTEC), diciembre de 2026.")

# 5. Problema y objetivos
s = nueva("Problema y objetivos")
caja(s, 1.12, 1.9, 5.5, 2.1, ["**Problema**", "Excesiva generación de alertas no accionables al priorizar varios pacientes a la vez"], 18, ROJO, BLANCO)
caja(s, 1.12, 4.3, 5.5, 2.3, ["**Objetivo general**", "Reducir las falsas alertas y medir su efecto en la detección y el retraso, frente a referencias basadas en NEWS2"], 18)
for i, (a, b) in enumerate((("OE1", "Simular pacientes con eventos conocidos"), ("OE2", "Revisar la calidad de las lecturas"),
                            ("OE3", "Detectar cambios que persisten"), ("OE4", "Ordenar pacientes y explicar el motivo"),
                            ("OE5", "Comparar con dos referencias"))):
    y = 1.9 + i * 0.96
    caja(s, 7.0, y, 0.95, 0.76, f"**{a}**", 16, TINTA, BLANCO)
    caja(s, 8.05, y, 4.8, 0.76, b, 17, align=PP_ALIGN.LEFT)

# 6. Cómo funciona
s = nueva("Metodología: cómo decide VitalCore", T[5])
for i, (a, b) in enumerate((("1. Calidad", "¿La lectura es confiable?"), ("2. Historial", "¿Es distinta a lo habitual del paciente?"),
                            ("3. Persistencia", "¿Se mantiene en 4 de 5 lecturas?"), ("4. Prioridad", "¿A quién ver primero y por qué?"))):
    x = 1.12 + i * 3.0
    caja(s, x, 2.6, 2.6, 1.7, [f"**{a}**", b], 17, ROJO if i == 3 else BLANCO, BLANCO if i == 3 else TINTA)
    if i < 3:
        flecha(s, x + 2.63, 3.45, x + 2.97, 3.45)
texto(s, 1.12, 1.95, 11.6, 0.5, "Entradas: **pulso (FC)**, **oxígeno (SpO₂)**, **respiración (FR)** y actividad, una lectura por minuto", 18)
flecha(s, 2.42, 4.33, 2.42, 5.2)
caja(s, 1.12, 5.25, 5.6, 1.3, ["**Aviso técnico**", "Sin señal no significa «paciente estable»"], 17, ROSA)
caja(s, 7.12, 5.25, 5.6, 1.3, ["**Actividad**", "Caminar explica un alza de pulso y respiración, nunca una caída de oxígeno"], 17, ROSA)

# 7. Simulador
s = nueva("Metodología: el simulador")
caja(s, 1.12, 1.85, 11.7, 0.95, "x(t)  =  **b**  +  **ε(t)**  +  **α · a(t)**  +  **Δ · g(t)**", 28)
for i, (a, b) in enumerate((("b", "valor normal del paciente"), ("ε", "ruido del sensor y del cuerpo"), ("α · a", "efecto de la actividad"), ("Δ · g", "evento que insertamos"))):
    caja(s, 1.12 + i * 2.95, 3.0, 2.8, 0.95, [f"**{a}**", b], 15, ROSA, sep=0)
tabla(s, 1.12, 4.2, [2.3, 9.4], [
    ["Recurso", "Detalle"], ["Software", "Python (numpy, scipy) para el cálculo; Next.js para el tablero"],
    ["Equipo", "Una laptop; sin sensores ni conexión a equipos médicos"],
    ["Cada escenario", "20 pacientes, 12 horas, 5 eventos: 3 evidentes y 2 sutiles"],
    ["Defectos insertados", "Lecturas imposibles, repetidas, tardías, ruidosas y pérdidas de señal"],
    ["Pruebas", "56 pruebas automáticas del cálculo y 5 del tablero"]], 15, 0.43)

# 8. Reglas
s = nueva("Metodología: tres reglas de alerta")
for i, (a, b, c) in enumerate((("Crítica", "Un signo con puntaje 3 que persiste 4 de 5 lecturas", "Ejemplo: SpO₂ de 88 %"),
                               ("Oxígeno acompañado", "SpO₂ persiste alterado junto con FC o FR", "Aunque ninguno llegue a 3"),
                               ("FC y FR juntas", "Persisten 9 de 10 lecturas, sin actividad que lo explique", "Evita alertar por caminar"))):
    x = 1.12 + i * 3.97
    caja(s, x, 1.9, 3.75, 2.35, [f"**{a}**", b, c], 17, sep=8)
texto(s, 1.12, 4.4, 11.7, 0.5, "Basta una regla para alertar. Después, el puntaje solo **ordena** la lista:", 18)
caja(s, 1.12, 5.0, 6.6, 1.55, "S = 10 · s_max + 20 + 15 · min(c, 2)", 25, ROJO, BLANCO)
texto(s, 8.0, 5.0, 4.8, 1.6, ["**s_max**: puntaje NEWS2 más grave (0 a 3)", "**c**: otros signos que también persisten",
                             "Ejemplo: s_max = 3 y c = 1 → **S = 65**"], 17, sep=5)

# 9. Evaluación
s = nueva("Metodología: cómo lo evaluamos")
for i, (a, b) in enumerate((("30 escenarios", "Calibrar y congelar parámetros"), ("60 escenarios nuevos", "Probar una sola vez: 300 eventos"),
                            ("Otros nuevos", "Casos difíciles y eventos simultáneos"))):
    x = 1.12 + i * 4.0
    caja(s, x, 1.9, 3.6, 1.25, [f"**{a}**", b], 17, ROJO if i == 1 else BLANCO, BLANCO if i == 1 else TINTA)
    if i < 2:
        flecha(s, x + 3.63, 2.52, x + 3.97, 2.52)
texto(s, 1.12, 3.45, 5.6, 0.45, "**Referencias parciales basadas en NEWS2**", 18)
tabla(s, 1.12, 3.95, [0.9, 4.7], [["", "Cuándo alerta"], ["R1", "Una lectura con puntaje 3"], ["R2", "FC, SpO₂ y FR suman 5 o más"]], 16, 0.55)
texto(s, 1.12, 5.7, 5.6, 0.9, "No incluyen presión, temperatura, conciencia ni oxígeno suplementario.", 15)
texto(s, 7.2, 3.45, 5.6, 0.45, "**Tres criterios fijados antes de probar**", 18)
tabla(s, 7.2, 3.95, [2.2, 3.4], [["Medida", "Exigencia (IC 95 %)"], ["Falsas alertas", "Menos que la referencia"], ["Retraso", "No más de 5 min extra"],
                               ["Detección", "No perder más de 10 puntos"]], 16, 0.55)

# 10. Demostración
s = nueva("Demostración: el tablero en vivo")
pic = s.shapes.add_picture(str(AQUI / "img" / "dashboard.png"), I(1.12), I(1.75), width=I(8.95))
pic.line.color.rgb = SUAVE
pic._element.nvPicPr.cNvPr.set("descr", "Tablero de VitalCore a las 13:21: lista de cinco pacientes por prioridad y un aviso técnico en la cama 13")
for i, (a, b) in enumerate((("Lista ordenada", "5 de 20 pacientes, con su motivo"), ("Aviso técnico", "Cama 13 sin señal"),
                            ("Hasta las 13:21", "R1: 108 episodios\nVitalCore: 5"))):
    caja(s, 10.3, 1.75 + i * 1.6, 2.55, 1.42, [f"**{a}**"] + b.split("\n"), 15, ROJO if i == 2 else BLANCO, BLANCO if i == 2 else TINTA)
pie(s, "Pacientes simulados, escenario con eventos simultáneos (semilla 205).")

# 11. Balance
s = nueva("Resultados: menos ruido, sin perder detección", T[6])
cats = ["R1", "R2", "VitalCore v1", "VitalCore v2"]
barras(s, 1.05, 1.8, 5.8, 3.6, "Eventos detectados (%)", cats, [round(100 * E[k]["Sev"][0], 1) for k in ("R1", "R2", "V1", "V2")], '0.0', rojos=(3,), maxi=118)
barras(s, 7.0, 1.8, 5.8, 3.6, "Falsas alertas por paciente-día", cats, [round(24 * E[k]["FA_mean"], 2) for k in ("R1", "R2", "V1", "V2")], '0.00', rojos=(3,), maxi=24)
caja(s, 1.12, 5.6, 5.65, 1.1, f"Detecta **{E['V2']['detected']} de 300** eventos; R1, {E['R1']['detected']}", 18)
caja(s, 7.1, 5.6, 5.65, 1.1, f"Retraso típico: **{n(E['V2']['delay'][0], 0)} min**; R1, {n(E['R1']['delay'][0], 0)} min", 18)
pie(s, "60 escenarios simulados, semillas 3001–3060. La v2 da algo más de falsas alertas que la v1 (0,57 frente a 0,42 por día).")

# 12. Matriz
s = nueva("Resultados: cumplimiento por objetivo")


def ci(r, m, d):
    x = D[r][m]
    return f"{n(x['mean'], d)} ({n(x['lo'], d)}; {n(x['hi'], d)})"


q = P["calidad"]
tabla(s, 1.12, 1.8, [0.8, 4.4, 3.4, 3.1], [
    ["OE", "Medida", "Resultado", "Dictamen"],
    ["OE1", "Escenarios que se repiten idénticos", f"{P['reproducibles']} de {P['n']}", "Cumple"],
    ["OE2", "Defectos detectados (mínimo por tipo)", f"{n(100 * q['artefacto']['S_cal'][0])} %", "Reportado"],
    ["OE3", "Detección y retraso típico", f"{n(100 * E['V2']['Sev'][0])} %; {n(E['V2']['delay'][0], 0)} min", "Se juzga en OE5"],
    ["OE4", "Alertas con motivo", "100 %", "Cumple"],
    ["OE4", "Auditoría con otra implementación", f"{P['auditoria']['reglas_ok']} de {P['auditoria']['n']}", "Cumple"],
    ["OE5", "Falsas alertas/h menos que R1", ci("R1", "dFA", 2), "Cumple"],
    ["OE5", "Diferencia de detección con R1", ci("R1", "dSev", 3), "Cumple (límite −0,10)"],
    ["OE5", "Retraso extra frente a R1, min", ci("R1", "dR", 1), "Cumple (límite 5)"],
    ["OE5", "Los tres criterios frente a R2", "Sí", "Cumple"]], 15, 0.48, resaltar=(6, 7, 8))
pie(s, "Entre paréntesis, intervalo de confianza de 95 %. Resultados en simulación.")

# 13. Dónde falla
R = U["esquemas"]
s = nueva("Resultados: con señales reales aún alerta mucho")
barras(s, 1.05, 1.8, 6.3, 3.5, "Alertas por paciente-día, 38 registros de UCI", ["R1", "VitalCore v2", "VitalCore v2 en simulación*"],
       [round(R["R1"]["por_paciente_dia"], 1), round(R["V2"]["por_paciente_dia"], 1), round(24 * E["V2"]["FA_mean"], 1)], '0.0', rojos=(1, 2), maxi=54)
caja(s, 1.12, 5.45, 6.2, 1.25, [f"**{n(100 * (1 - R['V2']['por_paciente_dia'] / R['R1']['por_paciente_dia']), 0)} % menos que R1**, pero muy lejos de la simulación"], 18, ROJO, BLANCO)
texto(s, 7.7, 1.85, 5.1, 4.9, ["**Qué significa**", "El resultado simulado no se traslada a pacientes reales", "Son pacientes graves y sin etiquetas: no se sabe qué alertas eran correctas",
                              "**Dónde más falla (simulación)**", "Artefactos de 5 a 12 min: 0,156 falsas alertas por hora, contra 0,024", "Ruido duplicado: no cumple el margen de detección"], 18, sep=10)
pie(s, "Datos: MIMIC-III Waveform Database, PhysioNet, 807 paciente-horas. *Solo falsas alertas.")

# 14. Alcances y limitaciones
s = nueva("Alcances y limitaciones")
for x, t, c, ls in ((1.12, "Lo que sí es", TINTA, ["Prototipo de software reproducible", "Ordena a 20 pacientes a la vez", "Explica cada alerta y su prioridad",
                                                  "Probado con 300 eventos simulados", "Código publicado en GitHub"]),
                    (7.1, "Lo que no es", ROJO, ["No es un equipo médico ni diagnostica", "No está validado con pacientes", "No mide presión ni temperatura",
                                               "El simulador y el detector comparten supuestos", "No hay datos propios de un hospital peruano"])):
    caja(s, x, 1.9, 5.7, 0.7, f"**{t}**", 20, c, BLANCO)
    texto(s, x, 2.8, 5.7, 3.0, ls, 19, vineta=True, sep=9)
caja(s, 1.12, 5.75, 11.68, 0.95, f"En los datos sintéticos RISA, **{X['puntos']['sbp3']} de {X['con_5_variables']}** momentos de alerta tenían la presión en puntaje 3", 18, ROSA)

# 15. Conclusiones
s = nueva("Conclusiones y recomendaciones", T[7])
for i, (g_, t) in enumerate(((f"{n(E['R1']['FA_mean'], 2)} → {n(E['V2']['FA_mean'], 3)}", "falsas alertas por paciente-hora, sin perder detección (simulación)"),
                             ("100 %", "de alertas con motivo que se puede revisar"),
                             (f"{n(R['V2']['por_paciente_dia'])} al día", "alertas por paciente con señales reales: todavía son muchas"))):
    x = 1.12 + i * 3.97
    caja(s, x, 1.9, 3.75, 2.05, [f"**{g_}**", t], 18, ROJO if i == 0 else BLANCO, BLANCO if i == 0 else TINTA)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.size = Pt(28)
texto(s, 1.12, 4.2, 11.7, 0.5, "**Recomendaciones**", 20)
texto(s, 1.12, 4.75, 11.7, 2.0, ["**Equipo:** sumar la presión, límites por paciente y silencio tras atender", "**FIEE-UNI:** convenio con un hospital y revisión de un comité de ética",
                                "**Hospitales:** medir primero cuántas alertas reciben y cuánto tardan en revisarlas"], 19, vineta=True, sep=9)

# 16. Agradecimientos
s = nueva("Agradecimientos y reconocimientos", T[8])
texto(s, 1.12, 2.0, 11.6, 3.0, ["**Unidad de Calidad y Acreditación, FIEE-UNI**, por organizar la feria", "**Dr. Dinau** y el **jurado**, por las observaciones que llevaron a la versión 2",
                               "**HealthSignal LATAM**, por los datos sintéticos RISA", "**PhysioNet**, por la base abierta MIMIC-III"], 21, vineta=True, sep=12)
caja(s, 1.12, 5.1, 11.68, 1.4, ["**Gracias. ¿Preguntas?**", "github.com/kevinjunhc/VitalCore"], 24, ROJO, BLANCO)

# 17. Referencias
s = nueva("Referencias bibliográficas", T[9])
texto(s, 1.12, 1.85, 11.75, 5.1, [
    "Bejarano Reyes, M. A., y Manzano Ramos, E. A. (2021). Implementación de un sistema de monitoreo a nivel de prototipo de signos vitales: pulso, temperatura y saturación de oxígeno para pacientes. Interfases, (14), 17–40.",
    "Clifford, G. D., et al. (2016). False alarm reduction in critical care. Physiological Measurement, 37(8), E5–E23.",
    "Drew, B. J., et al. (2014). Insights into the problem of alarm fatigue with physiologic monitor devices. PLoS ONE, 9(10), e110274.",
    "Gestión. (2026a, 5 de febrero). Servicios de emergencia de hospitales de Lima Metropolitana carecen de medicinas y equipos.",
    "Moody, B., et al. (2020). MIMIC-III Waveform Database (versión 1.0) [Conjunto de datos]. PhysioNet. https://doi.org/10.13026/c2607m",
    "Ponce-Varillas, T. I. (2017). Hacinamiento en los servicios de emergencia. Anales de la Facultad de Medicina, 78(2), 218–223.",
    "Rodríguez Riveros, G. J. (2025). Notificador de anomalías en signos vitales usando HL7 FHIR, Pandas y Kafka [Tesis de bachiller, Universidad Continental].",
    "Royal College of Physicians. (2017). National Early Warning Score (NEWS) 2.",
    "Smith, G. B., et al. (2013). The ability of the National Early Warning Score (NEWS) to discriminate patients at risk. Resuscitation, 84(4), 465–470.",
    "Lista completa en el informe."], 14, sep=6)

# ---- quitar la lámina de lineamientos y ordenar
ids = prs.slides._sldIdLst
el = {sl.slide_id: x for sl, x in zip(prs.slides, list(ids))}
orden = ["Integrantes", "Introducción", "Antecedentes", "Problema", "Metodología: cómo decide", "Metodología: el sim", "Metodología: tres", "Metodología: cómo lo",
         "Demostración", "Resultados: menos", "Resultados: cumpl", "Resultados: con", "Alcances", "Conclusiones", "Agradecimientos", "Referencias"]
todas = {sl.shapes.title.text_frame.text: sl for sl in list(prs.slides)[1:]}
sec = [T[0]] + [next(v for k, v in todas.items() if k.startswith(o)) for o in orden]
rid = T[1]
x = el[rid.slide_id]
prs.part.drop_rel(x.rId); ids.remove(x)
for sl in sec:
    e = el[sl.slide_id]; ids.remove(e); ids.append(e)
assert len(sec) == len(ids) == len(GUION) <= 20
for i, (sl, (quien, seg, t)) in enumerate(zip(sec, GUION), 1):
    sl.notes_slide.notes_text_frame.text = f"{quien.upper()} · {seg} s\n{t}"
    if i > 1:
        nb = sl.shapes.add_textbox(I(12.35), I(6.95), I(0.7), I(0.35))
        llenar(nb.text_frame, str(i), 12, GRIS, PP_ALIGN.RIGHT)
prs.core_properties.title = "VitalCore, Feria y Concurso de Proyectos FIEE 2026-2"
prs.core_properties.author = "Kevin Huaripata, César Caqui, Piero Nuñez"
prs.save(AQUI / ("VitalCore_CFP2026-2.pptx" if priv else "VitalCore_diapositivas.pptx"))
