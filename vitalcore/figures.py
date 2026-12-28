"""Figuras para el artículo (PDF vectorial, tipografía serif)."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "serif", "font.size": 7, "axes.linewidth": 0.6,
                     "pdf.fonttype": 42, "svg.hashsalt": "vitalcore",
                     "axes.formatter.use_locale": False})

_VAL = {"noise_scale": lambda v: f"ruido ×{v:g}", "phi": lambda v: f"φ = {v:g}",
        "loss_rate": lambda v: f"pérdidas {v:g}/pac.", "act_recall": lambda v: f"actividad {v:.0%}",
        "subtle_scale": lambda v: f"sutiles ×{v:g}"}


def _c(x):
    return f"{x}".replace(".", ",")


def fig_sensibilidad(rows, path):
    base = next(r for r in rows if r["is_base"])
    items = [base] + [r for r in rows if not r["is_base"]]
    labels = ["base"] + [_VAL[r["param"]](r["value"]).replace(".", ",") for r in items[1:]]
    fig, axes = plt.subplots(1, 2, figsize=(3.4, 2.5), sharey=True)
    y = list(range(len(items)))[::-1]
    for ax, key, title in ((axes[0], "dFA", "ΔFA frente a R1 (1/pac·h)"),
                           (axes[1], "dSev", "ΔSev frente a R1")):
        for yy, r in zip(y, items):
            d = r[key]
            col = "black" if r is base else "0.35"
            ax.plot([d["lo"], d["hi"]], [yy, yy], color=col, lw=1.0)
            ax.plot(d["mean"], yy, "o", color=col, ms=2.6)
        ax.axvline(0, color="0.6", lw=0.5, ls=":")
        if key == "dSev":
            ax.axvline(-0.10, color="0.3", lw=0.6, ls="--")
        ax.set_title(title, fontsize=7)
        ax.tick_params(length=2, width=0.5)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{v:.2f}".replace(".", ",")))
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(labels)
    fig.tight_layout(pad=0.3, w_pad=0.6)
    fig.savefig(path, metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(str(path).replace(".pdf", ".png"), dpi=200)
    plt.close(fig)
