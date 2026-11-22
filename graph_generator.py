import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from utils import numeric_frame, safe_filename

# Configure Seaborn theme with academic serif typography (Times New Roman)
sns.set_theme(
    style="whitegrid",
    context="paper",
    rc={
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
        "mathtext.fontset": "stix",
        "axes.edgecolor": "#334155",
        "axes.linewidth": 0.9,
        "grid.color": "#CBD5E1",
        "grid.linestyle": "-",
        "grid.linewidth": 0.65,
    },
)

# Colorblind-safe academic palette (high contrast on screen and grayscale print)
COL_DATA = "#0B3C5D"    # Deep Academic Navy for primary experimental series
COL_FIT = "#C0392B"     # Burnt Crimson for regression trendline / secondary axis
COL_PEAK = "#0E7C7B"    # Emerald Teal for peak operating point highlight

_PRETTY_NAMES = {
    "v": "Voltage", "voltage": "Voltage",
    "i": "Current", "current": "Current",
    "r": "Resistance", "resistance": "Resistance",
    "p": "Pressure", "pressure": "Pressure",
    "power": "Power", "pin": "Input Power", "powerin": "Input Power",
    "pout": "Output Power", "powerout": "Output Power",
    "t": "Time", "time": "Time",
    "temp": "Temperature", "temperature": "Temperature",
    "q": "Flow Rate", "flow": "Flow Rate", "flowrate": "Flow Rate",
    "h": "Head", "head": "Head",
    "n": "Speed", "rpm": "Rotational Speed", "speed": "Speed",
    "eta": "Efficiency", "eff": "Efficiency", "efficiency": "Efficiency",
    "stress": "Stress", "strain": "Strain",
    "load": "Load", "force": "Force", "deflection": "Deflection",
    "torque": "Torque", "mass": "Mass", "vol": "Volume", "volume": "Volume",
}

_UNIT_MAP = {
    "v": "V", "mv": "mV", "kv": "kV",
    "a": "A", "ma": "mA", "ua": "µA",
    "ohm": "Ω", "ohms": "Ω", "kohm": "kΩ", "mohm": "MΩ",
    "w": "W", "kw": "kW", "mw": "MW",
    "hz": "Hz", "khz": "kHz", "mhz": "MHz",
    "f": "F", "uf": "µF", "nf": "nF", "pf": "pF",
    "h": "H", "mh": "mH",
    "m": "m", "cm": "cm", "mm": "mm", "km": "km",
    "m2": "m²", "cm2": "cm²", "mm2": "mm²", "m3": "m³",
    "l": "L", "ml": "mL", "lpm": "LPM", "lps": "L/s", "m3s": "m³/s", "m3h": "m³/h",
    "kg": "kg", "g": "g", "mg": "mg",
    "n": "N", "kn": "kN",
    "pa": "Pa", "kpa": "kPa", "mpa": "MPa", "gpa": "GPa", "bar": "bar", "psi": "psi",
    "rpm": "RPM", "rad": "rad", "deg": "°",
    "c": "°C", "degc": "°C", "k": "K",
    "j": "J", "kj": "kJ",
    "s": "s", "ms": "ms", "min": "min", "hr": "hr",
    "pct": "%", "percent": "%", "%": "%",
}

_NON_UNIT_SUFFIXES = {
    "in", "out", "min", "max", "avg", "mean", "std", "total", "net", "gross",
    "exp", "th", "theo", "calc", "meas", "actual", "rated", "nominal", "ref",
    "x", "y", "z", "1", "2", "3", "4", "5",
}

_SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _format_unit_exponents(unit: str) -> str:
    u = re.sub(r"\^\{?([0-9-]+)\}?", lambda m: m.group(1).translate(_SUPERSCRIPTS), unit)
    u = re.sub(r"(?<=[A-Za-z])([23])(?=$|[^0-9])", lambda m: m.group(1).translate(_SUPERSCRIPTS), u)
    return u


def _pretty_name(raw_name: str) -> str:
    clean = raw_name.replace("_", " ").strip()
    key = clean.lower().replace(" ", "")
    if key in _PRETTY_NAMES:
        return _PRETTY_NAMES[key]
    return clean.title() if clean.islower() else clean


def _parse_col_and_unit(col: str) -> tuple[str, str, str]:
    """Parse any column header into (parameter_name, unit, formatted_axis_label)."""
    raw = str(col).strip()
    bracket_match = re.match(r"^(.+?)\s*[\(\[]([^\)\]]+)[\)\]]\s*$", raw)
    if bracket_match:
        name = _pretty_name(bracket_match.group(1))
        unit = _format_unit_exponents(bracket_match.group(2).strip())
        return name, unit, f"{name} ({unit})"

    tokens = [t for t in raw.split("_") if t]
    if len(tokens) >= 2:
        suffix = tokens[-1]
        suffix_low = suffix.lower()
        base_name = _pretty_name(" ".join(tokens[:-1]))
        if suffix_low in _UNIT_MAP:
            unit = _UNIT_MAP[suffix_low]
            return base_name, unit, f"{base_name} ({unit})"
        is_compound_unit = ("/" in suffix or "-" in suffix) and len(suffix) <= 12
        is_custom_unit = suffix_low not in _NON_UNIT_SUFFIXES and not suffix.isdigit() and len(suffix) <= 7
        if is_compound_unit or is_custom_unit:
            unit = _format_unit_exponents(suffix)
            return base_name, unit, f"{base_name} ({unit})"

    name = _pretty_name(raw)
    return name, "", name


def _resolve_col(requested: str, columns) -> str | None:
    """Fuzzily match an AI-suggested column name against the DataFrame's actual columns."""
    if not requested:
        return None
    req = str(requested).strip()
    if req in columns:
        return req
    req_low = req.lower()
    for c in columns:
        if str(c).strip().lower() == req_low:
            return c
    req_norm = re.sub(r"[^a-z0-9]", "", req_low)
    for c in columns:
        if re.sub(r"[^a-z0-9]", "", str(c).lower()) == req_norm and req_norm:
            return c
    return None


def _annotate_points(ax, x: np.ndarray, y: np.ndarray):
    """Add crisp, non-overlapping numerical value callouts beside plotted points."""
    n = len(x)
    if n <= 14:
        indices = list(range(n))
    else:
        peak_idx = int(np.argmax(y))
        indices = sorted(set([0, peak_idx, n - 1]))

    y_span = float(np.ptp(y)) or 1.0
    for idx in indices:
        xi, yi = x[idx], y[idx]
        y_offset = 8 if idx % 2 == 0 or yi <= np.median(y) else -14
        if yi >= np.max(y) - 0.05 * y_span:
            y_offset = 8

        val_txt = f"{yi:.4g}" if n > 8 else f"({xi:.3g}, {yi:.4g})"
        ax.annotate(
            val_txt,
            xy=(xi, yi),
            xytext=(0, y_offset),
            textcoords="offset points",
            ha="center",
            va="bottom" if y_offset > 0 else "top",
            fontsize=7.8,
            color="#1E293B",
            fontweight="semibold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor="#CBD5E1", alpha=0.9),
        )


def _style_axes(ax, title: str, x_label: str, y_label: str, x: np.ndarray, y: np.ndarray, is_log_x: bool = False):
    """Apply consistent academic titles, labels, margins, gridlines, and legend styling."""
    ax.set_title(title, fontsize=13, fontweight="bold", color="#0B1F33", pad=12)
    ax.set_xlabel(x_label, fontsize=10.5, fontweight="bold", color="#1E293B", labelpad=6)
    ax.set_ylabel(y_label, fontsize=10.5, fontweight="bold", color="#1E293B", labelpad=6)

    y_min, y_max = float(np.min(y)), float(np.max(y))
    y_pad = (y_max - y_min) * 0.18 if y_max > y_min else max(abs(y_max) * 0.15, 1.0)
    ax.set_ylim(y_min - y_pad * 0.45, y_max + y_pad * 1.15)

    if not is_log_x:
        x_min, x_max = float(np.min(x)), float(np.max(x))
        x_pad = (x_max - x_min) * 0.06 if x_max > x_min else 0.5
        ax.set_xlim(x_min - x_pad, x_max + x_pad)

    ax.minorticks_on()
    ax.grid(True, which="major", linestyle="-", linewidth=0.65, color="#CBD5E1", alpha=0.85)
    ax.grid(True, which="minor", linestyle=":", linewidth=0.45, color="#E2E8F0", alpha=0.8)
    ax.tick_params(axis="both", which="major", labelsize=9.5, colors="#1E293B")
    sns.despine(ax=ax, top=True, right=True)

    leg = ax.legend(
        fontsize=8.5,
        loc="best",
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        framealpha=0.95,
    )
    for text in leg.get_texts():
        text.set_color("#0F172A")


def _render_single_spec(df: pd.DataFrame, spec: dict, outdir: str, prefix: str, idx: int) -> dict | None:
    """Render a single AI-planned chart specification using Seaborn or Matplotlib."""
    x_col = _resolve_col(spec.get("x_col", ""), df.columns)
    y_col = _resolve_col(spec.get("y_col", ""), df.columns)
    if not x_col or not y_col or x_col == y_col:
        return None

    library = str(spec.get("library", "seaborn")).strip().lower()
    chart_type = str(spec.get("chart_type", "linear_fit")).strip().lower()

    x_name, x_unit, default_x_label = _parse_col_and_unit(x_col)
    y_name, y_unit, default_y_label = _parse_col_and_unit(y_col)

    title = str(spec.get("title") or f"{y_name} vs. {x_name}").strip()
    x_label = str(spec.get("x_label") or default_x_label).strip()
    y_label = str(spec.get("y_label") or default_y_label).strip()

    fig, ax = plt.subplots(figsize=(7.4, 4.5), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    try:
        # 1. Categorical / Specimen Bar Chart
        if chart_type == "bar":
            sub = df[[x_col, y_col]].dropna().copy()
            sub[y_col] = pd.to_numeric(sub[y_col], errors="coerce")
            sub = sub.dropna(subset=[y_col])
            if len(sub) < 2:
                plt.close(fig)
                return None

            x_vals = sub[x_col].astype(str).tolist()
            y_vals = sub[y_col].to_numpy(float)

            if library == "seaborn":
                sns.barplot(x=x_vals, y=y_vals, ax=ax, color=COL_DATA, edgecolor="#0B1F33", width=0.55)
            else:
                ax.bar(x_vals, y_vals, color=COL_DATA, edgecolor="#0B1F33", width=0.55)

            mean_val = float(np.mean(y_vals))
            unit_suffix = f" {y_unit}" if y_unit else ""
            ax.axhline(
                mean_val,
                color=COL_FIT,
                linestyle="--",
                linewidth=1.5,
                label=f"Mean {y_name}: {mean_val:.4g}{unit_suffix}",
            )

            for bar, val in zip(ax.patches, y_vals):
                ax.annotate(
                    f"{val:.4g}",
                    xy=(bar.get_x() + bar.get_width() / 2.0, bar.get_height()),
                    xytext=(0, 5),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8.2,
                    fontweight="semibold",
                    color="#0F172A",
                )

            ax.set_title(title, fontsize=13, fontweight="bold", color="#0B1F33", pad=12)
            ax.set_xlabel(x_label, fontsize=10.5, fontweight="bold", color="#1E293B", labelpad=6)
            ax.set_ylabel(y_label, fontsize=10.5, fontweight="bold", color="#1E293B", labelpad=6)
            ax.set_ylim(0, float(np.max(y_vals)) * 1.22)
            if len(x_vals) > 6:
                ax.tick_params(axis="x", rotation=25)
            sns.despine(ax=ax, top=True, right=True)
            ax.legend(fontsize=8.5, loc="best", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

        # 2. Dual-Axis Engineering Characteristic Curve (e.g., Head & Efficiency vs. Flow Rate)
        elif chart_type == "dual_axis":
            y2_col = _resolve_col(spec.get("y2_col", ""), df.columns)
            if not y2_col or y2_col == y_col:
                plt.close(fig)
                return None

            y2_name, y2_unit, default_y2_label = _parse_col_and_unit(y2_col)
            y2_label = str(spec.get("y2_label") or default_y2_label).strip()

            sub = df[[x_col, y_col, y2_col]].apply(pd.to_numeric, errors="coerce").dropna()
            if len(sub) < 2:
                plt.close(fig)
                return None

            x = sub[x_col].to_numpy(float)
            y1 = sub[y_col].to_numpy(float)
            y2 = sub[y2_col].to_numpy(float)

            ax2 = ax.twinx()
            l1 = ax.plot(
                x, y1, "o-", color=COL_DATA, lw=2.0, ms=6.0,
                markeredgecolor="#FFFFFF", markeredgewidth=0.9, label=y_label,
            )
            l2 = ax2.plot(
                x, y2, "s--", color=COL_FIT, lw=2.0, ms=5.8,
                markeredgecolor="#FFFFFF", markeredgewidth=0.9, label=y2_label,
            )

            ax.set_title(title, fontsize=13, fontweight="bold", color="#0B1F33", pad=12)
            ax.set_xlabel(x_label, fontsize=10.5, fontweight="bold", color="#1E293B", labelpad=6)
            ax.set_ylabel(y_label, fontsize=10.5, fontweight="bold", color=COL_DATA, labelpad=6)
            ax2.set_ylabel(y2_label, fontsize=10.5, fontweight="bold", color=COL_FIT, labelpad=6)

            ax.tick_params(axis="y", colors=COL_DATA, labelsize=9.5)
            ax2.tick_params(axis="y", colors=COL_FIT, labelsize=9.5)
            ax.spines["top"].set_visible(False)
            ax2.spines["top"].set_visible(False)
            ax2.grid(False)

            lines = l1 + l2
            labels = [ln.get_label() for ln in lines]
            ax.legend(lines, labels, fontsize=8.5, loc="best", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

        # 3. Continuous XY Plots: linear_fit, poly_fit, line, semilogx
        else:
            sub = df[[x_col, y_col]].apply(pd.to_numeric, errors="coerce").dropna()
            if len(sub) < 2:
                plt.close(fig)
                return None

            x = sub[x_col].to_numpy(float)
            y = sub[y_col].to_numpy(float)
            is_log_x = chart_type == "semilogx" and np.all(x > 0)

            if is_log_x:
                ax.semilogx(
                    x, y, "o-", color=COL_DATA, lw=2.0, ms=6.2,
                    markeredgecolor="#FFFFFF", markeredgewidth=1.0, zorder=3,
                    label=f"Experimental Data ({y_name})",
                )
            elif library == "seaborn":
                sns.lineplot(
                    x=x, y=y, ax=ax, color=COL_DATA, linewidth=2.0, marker="o",
                    markersize=6.2, markerfacecolor=COL_DATA, markeredgecolor="#FFFFFF",
                    markeredgewidth=1.0, zorder=3, label=f"Experimental Data ({y_name})",
                )
            else:
                ax.plot(
                    x, y, "o-", color=COL_DATA, lw=2.0, ms=6.2,
                    markeredgecolor="#FFFFFF", markeredgewidth=1.0, zorder=3,
                    label=f"Experimental Data ({y_name})",
                )

            # Curve fitting for linear_fit and poly_fit
            if chart_type in ("linear_fit", "poly_fit") and len(sub) >= 3 and np.ptp(x) > 0:
                ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1.0
                x_smooth = np.linspace(x.min(), x.max(), 200)

                if chart_type == "poly_fit" and len(sub) >= 4:
                    a2, b2, c2 = np.polyfit(x, y, 2)
                    y_poly = a2 * x**2 + b2 * x + c2
                    r2_poly = 1.0 - float(np.sum((y - y_poly) ** 2)) / ss_tot
                    y_fit_curve = a2 * x_smooth**2 + b2 * x_smooth + c2
                    fit_label = f"Polynomial Fit: y = {a2:.3g}x² + {b2:.3g}x + {c2:.3g} (R² = {r2_poly:.3f})"
                else:
                    m, c = np.polyfit(x, y, 1)
                    y_lin = m * x + c
                    r2_lin = 1.0 - float(np.sum((y - y_lin) ** 2)) / ss_tot
                    y_fit_curve = m * x_smooth + c
                    sign = "+" if c >= 0 else "-"
                    fit_label = f"Linear Fit: y = {m:.4g}x {sign} {abs(c):.4g} (R² = {r2_lin:.3f})"

                ax.plot(
                    x_smooth, y_fit_curve, linestyle="--", color=COL_FIT,
                    linewidth=1.6, zorder=2, label=fit_label,
                )

            # Highlight Peak Operating Point
            if np.ptp(y) > 0:
                peak_idx = int(np.argmax(y))
                unit_suffix = f" {y_unit}" if y_unit else ""
                x_unit_suffix = f" {x_unit}" if x_unit else ""
                ax.scatter(
                    [x[peak_idx]], [y[peak_idx]], s=75, marker="D", color=COL_PEAK,
                    edgecolors="#FFFFFF", linewidths=1.0, zorder=4,
                    label=f"Peak {y_name}: {y[peak_idx]:.4g}{unit_suffix} at {x[peak_idx]:.4g}{x_unit_suffix}",
                )

            _annotate_points(ax, x, y)
            _style_axes(ax, title, x_label, y_label, x, y, is_log_x=is_log_x)

        fig.tight_layout()
        slug = safe_filename(f"{idx}_{y_col}_{chart_type}")
        path = os.path.join(outdir, f"{prefix}_{slug}.png")
        fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="#FFFFFF")
        plt.close(fig)
        return {"path": path, "title": title}

    except Exception:
        plt.close(fig)
        return None


def _default_graphs(df, outdir, max_graphs=4, prefix="graph") -> list[dict]:
    """Deterministic fallback plotter when no AI chart blueprint is supplied."""
    num = numeric_frame(df).dropna(how="all")
    if num.shape[1] < 2 or len(num) < 2:
        return []

    xcol = num.columns[0]
    graphs = []
    for idx, ycol in enumerate(list(num.columns[1:])[:max_graphs], start=1):
        d = num[[xcol, ycol]].dropna()
        if len(d) < 2:
            continue
        x = d[xcol].to_numpy(float)
        y = d[ycol].to_numpy(float)
        ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1.0
        m, c = np.polyfit(x, y, 1)
        r2_lin = 1.0 - float(np.sum((y - (m * x + c)) ** 2)) / ss_tot
        chart_type = "poly_fit" if (len(d) >= 4 and r2_lin < 0.985) else "linear_fit"
        rendered = _render_single_spec(
            df,
            {"library": "seaborn", "chart_type": chart_type, "x_col": xcol, "y_col": ycol},
            outdir,
            prefix,
            idx,
        )
        if rendered:
            graphs.append(rendered)
    return graphs


def generate_graphs(df, outdir, max_graphs=4, prefix="graph", chart_specs=None):
    """Render AI-planned charts (Seaborn/Matplotlib) with automatic fallback to smart default plotting.

    Returns a list of {"path", "title"} dicts.
    """
    if df is None or len(df) < 2:
        return []

    os.makedirs(outdir, exist_ok=True)
    graphs = []

    if chart_specs:
        for idx, spec in enumerate(chart_specs[:max_graphs], start=1):
            if isinstance(spec, dict):
                rendered = _render_single_spec(df, spec, outdir, prefix, idx)
                if rendered:
                    graphs.append(rendered)

    if not graphs:
        graphs = _default_graphs(df, outdir, max_graphs=max_graphs, prefix=prefix)

    return graphs