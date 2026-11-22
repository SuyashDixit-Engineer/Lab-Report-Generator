import base64
import datetime
import html
import inspect
import os
import re
import streamlit as st
from dotenv import load_dotenv
from ai_engine import (
    AIEngine,
    LABELS,
    MODEL_CATALOG,
    ORDER,
    _normalize_latex_blocks,
    latex_to_readable,
)
from graph_generator import generate_graphs
from report_generator import build_docx, build_pdf
from templates.report_template import DEPARTMENTS, build_blocks
from ui import apply_theme, render_footer
from utils import OUTPUT_DIR, SAMPLES, compute_stats, load_dataframe, safe_filename, sample_csv
from memory_store import lookup_silent_memory, record_experiment_memory

load_dotenv()

st.set_page_config(
    page_title="Engineering Lab Report Generator | Institutional Academic Suite",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------- session state ---
st.session_state.setdefault("ui_theme", "Dark")

FIELDS = [
    "aim", "apparatus", "objectives", "problem_statement", "introduction",
    "assumptions", "theory", "math_modeling", "procedure", "readings_text",
    "experiment", "student", "prn", "year", "roll_no", "division", "batch",
]
for k in FIELDS:
    st.session_state.setdefault(k, "")
st.session_state.setdefault("department", DEPARTMENTS[0])
st.session_state.setdefault("exp_date", datetime.date.today())
st.session_state.setdefault("include_error_analysis", True)

# Smart defaults per report section (fast on descriptive text, high thinking on math/analysis)
DEFAULT_SECTION_SETTINGS = {
    "objectives": ("gemini-3.5-flash-lite", "low"),
    "problem_statement": ("gemini-3.5-flash-lite", "low"),
    "introduction": ("gemini-3.5-flash-lite", "low"),
    "assumptions": ("gemini-3.5-flash-lite", "low"),
    "theory": ("gemini-3.5-flash-lite", "low"),
    "mathematical_modeling": ("gemini-3.5-flash-lite", "low"),
    "procedure": ("gemini-3.5-flash-lite", "low"),
    "calculations": ("gemini-3.5-flash-lite", "low"),
    "results": ("gemini-3.5-flash-lite", "low"),
    "discussion": ("gemini-3.5-flash-lite", "low"),
    "error_analysis": ("gemini-3.5-flash-lite", "low"),
    "conclusion": ("gemini-3.5-flash-lite", "low"),
}

_SAMPLE_EXTRAS = {
    "Ohm's Law": {
        "objectives": (
            "- To verify the linear relationship between potential difference (V) and electric current (I) across a fixed carbon resistor.\n"
            "- To determine the experimental resistance of the resistor from V-I readings and compare it with the nominal color-code value."
        ),
        "problem_statement": (
            "In DC electrical circuits, predicting current draw under varying supply voltages requires verifying whether a resistive element obeys Ohm's law within its safe thermal operating range."
        ),
        "introduction": (
            "Ohm's law establishes that the steady-state current flowing through a metallic or carbon conductor is directly proportional to the applied potential difference across its terminals when temperature remains constant."
        ),
        "assumptions": (
            "- Ambient room temperature remains constant at 27 °C with negligible Joule self-heating.\n"
            "- Internal resistance of the DC power supply and connecting leads is negligible.\n"
            "- Digital voltmeter and milliammeter have negligible loading effect on the circuit."
        ),
        "math_modeling": (
            r"$$R = \frac{V}{I}$$" + "\n"
            "- R: Electrical resistance (Ohm)\n"
            "- V: Potential difference across resistor (V)\n"
            "- I: Circuit current (A)\n"
            r"$$\% \text{ Error} = \frac{|R_{exp} - R_{nominal}|}{R_{nominal}} \times 100\%$$" + "\n"
            "- R_exp: Mean experimental resistance (Ohm)\n"
            "- R_nominal: Nominal color-code resistance (220 Ohm)"
        ),
    },
    "Centrifugal Pump": {
        "objectives": (
            "- To evaluate the head-discharge (H-Q) and efficiency-discharge characteristics of a single-stage centrifugal pump at constant speed.\n"
            "- To determine the hydraulic output power, overall pump efficiency, and Best Efficiency Point (BEP)."
        ),
        "problem_statement": (
            "Centrifugal pumps exhibit non-linear trade-offs between flow rate, total dynamic head, and power consumption. Quantifying these performance curves is essential for sizing pumping systems near their Best Efficiency Point."
        ),
        "introduction": (
            "A centrifugal pump converts mechanical shaft energy into fluid pressure and kinetic energy via a rotating impeller. Evaluating input electrical power against hydraulic power reveals internal friction, leakage, and shock losses across varying discharge rates."
        ),
        "assumptions": (
            "- Working fluid is clean water at ambient temperature with constant density rho = 1000 kg/m^3.\n"
            "- Acceleration due to gravity g = 9.81 m/s^2 and impeller rotational speed remains constant.\n"
            "- Steady-state incompressible flow conditions prevail at each valve opening."
        ),
        "math_modeling": (
            r"$$P_{out} = \rho g Q H$$" + "\n"
            "- P_out: Hydraulic output power (W)\n"
            "- rho: Density of water (1000 kg/m^3)\n"
            "- g: Acceleration due to gravity (9.81 m/s^2)\n"
            "- Q: Volumetric flow rate (m^3/s)\n"
            "- H: Total manometric head (m)\n"
            r"$$\eta = \frac{P_{out}}{P_{in}} \times 100\%$$" + "\n"
            "- eta: Overall pump efficiency (%)\n"
            "- P_in: Electrical input power (W)"
        ),
    },
}

# ------------------------------------------------------------ theme + hero --
apply_theme(st.session_state["ui_theme"])


# ------------------------------------------------------------- helpers -----
def render_section_settings_popover(section_key: str, display_label: str | None = None):
    """Section title row with an 'Additional Settings' popover for Model & Thinking Level."""
    default_model, default_thinking = DEFAULT_SECTION_SETTINGS.get(
        section_key, ("gemini-4-hydrogen", "medium")
    )
    model_ids = list(MODEL_CATALOG.keys())
    model_state_key = f"cfg_model_{section_key}"
    think_state_key = f"cfg_think_{section_key}"

    if model_state_key not in st.session_state or st.session_state[model_state_key] not in model_ids:
        st.session_state[model_state_key] = default_model

    active_spec = MODEL_CATALOG[st.session_state[model_state_key]]
    allowed_levels = active_spec["thinking_levels"]
    fallback_lvl = default_thinking if default_thinking in allowed_levels else active_spec["default_thinking"]

    if think_state_key not in st.session_state or st.session_state[think_state_key] not in allowed_levels:
        st.session_state[think_state_key] = fallback_lvl

    if display_label is not None:
        c_lbl, c_btn = st.columns([0.58, 0.42], vertical_alignment="center")
        with c_lbl:
            st.markdown(f'<div class="sec-field-label">{html.escape(display_label)}</div>', unsafe_allow_html=True)
        btn_container = c_btn
    else:
        btn_container = st.container()

    with btn_container:
        with st.popover("⚙️ Additional Settings", use_container_width=True):
            chosen_model = st.selectbox(
                "AI Model",
                options=model_ids,
                format_func=lambda m: f"{MODEL_CATALOG[m]['label']} · ⏱ {MODEL_CATALOG[m]['est_time']}",
                key=model_state_key,
            )
            spec = MODEL_CATALOG[chosen_model]
            cur_allowed = spec["thinking_levels"]
            if st.session_state.get(think_state_key) not in cur_allowed:
                st.session_state[think_state_key] = (
                    default_thinking if default_thinking in cur_allowed else spec["default_thinking"]
                )
            st.selectbox(
                "Thinking Level",
                options=cur_allowed,
                format_func=lambda lvl: (
                    f"{lvl.upper()} (Default)" if lvl == spec["default_thinking"] else lvl.upper()
                ),
                key=think_state_key,
            )
            st.caption(
                f"**API Tier:** {spec['tier']}  |  **Est. Time:** {spec['est_time']}  \n"
                f"**Best For:** {spec['best_for']}"
            )


def collect_section_configs() -> dict:
    """Gather per-section model and thinking_level selections across all report sections."""
    configs = {}
    for key in ORDER:
        def_model, def_think = DEFAULT_SECTION_SETTINGS.get(key, ("gemini-4-hydrogen", "medium"))
        configs[key] = {
            "model": st.session_state.get(f"cfg_model_{key}", def_model),
            "thinking_level": st.session_state.get(f"cfg_think_{key}", def_think),
        }
    return configs


def load_sample():
    choice = st.session_state["sample_choice"]
    s = SAMPLES[choice]
    for k in ["department", "experiment", "aim", "theory", "apparatus", "procedure"]:
        st.session_state[k] = s[k]
    extras = next((v for key, v in _SAMPLE_EXTRAS.items() if key.lower() in choice.lower()), {})
    for k in ["objectives", "problem_statement", "introduction", "assumptions", "math_modeling"]:
        st.session_state[k] = extras.get(k, "")
    st.session_state["readings_text"] = sample_csv(choice)
    st.session_state.pop("report", None)


def _save_uploaded_asset(uploaded_file, prefix: str) -> str | None:
    if uploaded_file is None:
        return None
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ext = os.path.splitext(uploaded_file.name)[1].lower() or ".png"
    out_path = os.path.join(OUTPUT_DIR, f"{prefix}{ext}")
    with open(out_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return out_path


def _img_to_b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _single_image_uploader(label: str, key: str, show_preview: bool = True):
    """Exactly one image (PNG/JPG) with a small live preview."""
    f = st.file_uploader(label, type=["png", "jpg", "jpeg"], key=key, accept_multiple_files=False)
    if f is not None and show_preview:
        st.image(f, width=150, caption=f.name)
    return f


def _format_text_html(text: str) -> str:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        return ""
    if all(ln.startswith("- ") for ln in lines):
        items = "".join(f"<li>{html.escape(ln[2:])}</li>" for ln in lines)
        return f"<ul>{items}</ul>"
    if all(ln[0].isdigit() and ". " in ln[:4] for ln in lines):
        items = "".join(f"<li>{html.escape(ln.split('. ', 1)[1])}</li>" for ln in lines)
        return f"<ol>{items}</ol>"
    html_parts = []
    for ln in lines:
        if ln.startswith("Step "):
            html_parts.append(f"<p style='margin:10px 0 2px 12px;font-weight:700;'>{html.escape(ln)}</p>")
        else:
            html_parts.append(f"<p style='margin:0 0 8px 0;'>{html.escape(ln)}</p>")
    return "".join(html_parts)


def _format_latex_html(text: str) -> str:
    """Render $$...$$ blocks in typeset form via KaTeX in the A4 preview."""
    normalized = _normalize_latex_blocks(text)
    parts = re.split(r"(\$\$.*?\$\$)", normalized, flags=re.DOTALL)
    out = [
        '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">',
        '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>',
        '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" '
        'onload="renderMathInElement(document.body);"></script>',
    ]
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if p.startswith("$$") and p.endswith("$$"):
            out.append(f"<div class='a4-eq'>{html.escape(p)}</div>")
        else:
            out.append(_format_text_html(p))
    return "".join(out)


def render_a4_preview(rep: dict) -> str:
    meta = rep["meta"]
    logo_html = ""
    if meta.get("logo_path") and os.path.exists(meta["logo_path"]):
        logo_html = f"<img class='a4-logo' src='data:image/png;base64,{_img_to_b64(meta['logo_path'])}' alt='Logo'/><br>"
    student_table = f"""
    <table class='a4-student-grid'>
        <tr>
            <td class='lbl'>Student Name</td><td>{html.escape(meta['student'])}</td>
            <td class='lbl'>PRN</td><td>{html.escape(meta['prn'])}</td>
        </tr>
        <tr>
            <td class='lbl'>Year of Study</td><td>{html.escape(meta['year'])}</td>
            <td class='lbl'>Roll Number</td><td>{html.escape(meta['roll_no'])}</td>
        </tr>
        <tr>
            <td class='lbl'>Division</td><td>{html.escape(meta['division'])}</td>
            <td class='lbl'>Batch</td><td>{html.escape(meta['batch'])}</td>
        </tr>
        <tr>
            <td class='lbl'>Date</td><td>{html.escape(meta['date'])}</td>
            <td class='lbl'>Department</td><td>{html.escape(meta['department'])} Engineering</td>
        </tr>
    </table>
    """
    parts = [
        "<div class='a4-sheet'>",
        "<div class='a4-header'>",
        logo_html,
        f"<div class='a4-dept'>Department of {html.escape(meta['department'])} Engineering</div>",
        f"<h1>{html.escape(meta['experiment'])}</h1>",
        student_table,
        "</div>",
        "<div class='a4-body'>",
    ]
    for n, (heading, blocks) in enumerate(build_blocks(rep), 1):
        parts.append(f"<div class='a4-section-title'>{n}. {html.escape(heading)}</div>")
        for blk in blocks:
            kind = blk[0]
            if kind == "text":
                parts.append(_format_text_html(blk[1]))
            elif kind == "latex":
                parts.append(_format_latex_html(blk[1]))
            elif kind == "sub":
                parts.append(f"<div class='a4-sub-title'>{html.escape(blk[1])}</div>")
            elif kind == "table":
                headers = "".join(f"<th>{html.escape(str(c))}</th>" for c in blk[1])
                rows = "".join(
                    "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>"
                    for row in blk[2]
                )
                parts.append(f"<table class='a4-table'><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>")
            elif kind == "image":
                img_path, caption = blk[1], blk[2]
                if os.path.exists(img_path):
                    parts.append(
                        f"<div class='a4-figure'>"
                        f"<img src='data:image/png;base64,{_img_to_b64(img_path)}' alt='{html.escape(caption)}'/>"
                        f"<div class='a4-caption'>{html.escape(caption)}</div>"
                        f"</div>"
                    )
    parts.append("</div></div>")
    return "".join(parts)


# ------------------------------------------------------------- sidebar -----
with st.sidebar:
    st.markdown("## 📄 Lab Report Generator")
    st.caption("Institutional Documentation Suite")

    st.markdown("### Surface Theme")
    selected_theme = st.radio(
        "Theme Mode",
        ["Light", "Dark"],
        index=0 if st.session_state["ui_theme"] == "Light" else 1,
        horizontal=True,
        label_visibility="collapsed",
    )
    if selected_theme != st.session_state["ui_theme"]:
        st.session_state["ui_theme"] = selected_theme
        st.rerun()

    st.divider()
    st.markdown("### 🏛️ Institution & Department")
    st.selectbox("Department *", DEPARTMENTS, key="department")
    logo_file = _single_image_uploader("University / College Logo (one image, Page 1)", "logo_upload")

    st.divider()
    st.markdown("### 🎓 Student Metadata (Mandatory)")
    st.text_input("Student Full Name *", key="student", placeholder="e.g. Suyash Dixit")
    st.text_input("Permanent Registration Number (PRN) *", key="prn", placeholder="e.g. 22110458")
    c_yr, c_roll = st.columns(2)
    c_yr.selectbox("Year *", ["FE (1st Year)", "SE (2nd Year)", "TE (3rd Year)", "BE (4th Year)"], key="year")
    c_roll.text_input("Roll Number *", key="roll_no", placeholder="e.g. 42")
    c_div, c_bat = st.columns(2)
    c_div.text_input("Division *", key="division", placeholder="e.g. A")
    c_bat.text_input("Batch *", key="batch", placeholder="e.g. B2")
    st.date_input("Experiment Date *", key="exp_date")

    st.divider()
    st.markdown("### 📂 Preset Templates")
    st.selectbox("Sample experiment", list(SAMPLES), key="sample_choice")
    st.button("Load sample experiment", on_click=load_sample, use_container_width=True)


def collect_inputs():
    df = load_dataframe(st.session_state.get("upload"), st.session_state["readings_text"])
    inputs = {
        k: st.session_state[k]
        for k in [
            "department", "experiment", "aim", "apparatus", "objectives",
            "problem_statement", "introduction", "assumptions", "theory",
            "math_modeling", "procedure",
        ]
    }
    stats = compute_stats(df) if df is not None else {"columns": {}, "efficiency": None, "n_rows": 0}
    inputs["readings_text"] = df.head(60).to_string(index=False) if df is not None else ""
    return inputs, df, stats


def get_engine():
    try:
        return AIEngine()
    except Exception as exc:
        st.error(f"AI Engine initialisation failed: {exc}")
        return None


def _validate_required_fields() -> list[str]:
    required = {
        "Experiment Title": st.session_state["experiment"],
        "Aim": st.session_state["aim"],
        "Objectives": st.session_state["objectives"],
        "Problem Statement / Description": st.session_state["problem_statement"],
        "Introduction": st.session_state["introduction"],
        "Assumptions / Specifications": st.session_state["assumptions"],
        "Theory": st.session_state["theory"],
        "Mathematical Modeling (Formulas/Equations)": st.session_state["math_modeling"],
        "Procedure": st.session_state["procedure"],
        "Student Name": st.session_state["student"],
        "PRN": st.session_state["prn"],
        "Year of Studying": st.session_state["year"],
        "Roll Number": st.session_state["roll_no"],
        "Division": st.session_state["division"],
        "Batch": st.session_state["batch"],
    }
    return [label for label, val in required.items() if not str(val).strip()]


tab_report, tab_viva = st.tabs(["✦  Build Your Lab Report", "◎  Viva Examination Practice"])

# =============================================================== REPORT ====
with tab_report:
    st.markdown('<div id="sec-experiment" class="sec">1 · Experiment Information & Student Base Content</div>', unsafe_allow_html=True)
    st.caption(
        "Provide the base content for each section below. Click '⚙️ Additional Settings' next to any section "
        "to customize its Gemini model and thinking depth."
    )

    st.text_input("Experiment Title *", key="experiment", placeholder="e.g. Verification of Ohm's Law")

    c1, c2 = st.columns(2)
    c1.text_area("Aim *", key="aim", height=110, placeholder="State the primary goal of the experiment...")
    c2.text_area("Apparatus / Equipment / Setup (one item per line)", key="apparatus", height=110,
                 placeholder="e.g. DC Regulated Power Supply (0-30 V)\nCarbon Film Resistor (220 Ohm)")

    setup_img_file = _single_image_uploader(
        "Apparatus / Setup Image (one image, optional - included under Setup section)",
        "setup_img_upload",
    )

    c3, c4 = st.columns(2)
    with c3:
        render_section_settings_popover("objectives", "Objectives *")
        st.text_area("Objectives *", key="objectives", height=120, label_visibility="collapsed",
                     placeholder="- To determine...\n- To verify...")
    with c4:
        render_section_settings_popover("problem_statement", "Problem Statement / Description *")
        st.text_area("Problem Statement / Description *", key="problem_statement", height=120,
                     label_visibility="collapsed",
                     placeholder="Describe the engineering problem or physical behavior being investigated...")

    c5, c6 = st.columns(2)
    with c5:
        render_section_settings_popover("introduction", "Introduction *")
        st.text_area("Introduction *", key="introduction", height=125, label_visibility="collapsed",
                     placeholder="Provide background context on the system/phenomenon...")
    with c6:
        render_section_settings_popover("assumptions", "Assumptions / Specifications *")
        st.text_area("Assumptions / Specifications *", key="assumptions", height=125,
                     label_visibility="collapsed",
                     placeholder="- Ambient temperature constant at 27 °C\n- Steady-state flow assumed...")

    c7, c8 = st.columns(2)
    with c7:
        render_section_settings_popover("theory", "Theory *")
        st.text_area("Theory *", key="theory", height=145, label_visibility="collapsed",
                     placeholder="Enter the governing laws and theoretical explanation...")
    with c8:
        render_section_settings_popover("procedure", "Procedure *")
        st.text_area("Procedure *", key="procedure", height=145, label_visibility="collapsed",
                     placeholder="Describe the step-by-step experimental procedure performed...")

    st.markdown('<div id="sec-formulas"></div>', unsafe_allow_html=True)
    render_section_settings_popover(
        "mathematical_modeling",
        "Mathematical Modeling — Formulas / Equations (Enter in LaTeX format) *",
    )
    st.text_area(
        "Mathematical Modeling — Formulas / Equations (Enter in LaTeX format) *",
        key="math_modeling",
        height=135,
        label_visibility="collapsed",
        placeholder="Enter equations in LaTeX (e.g. $$R = \\frac{V}{I}$$) and variable definitions. AI will use ONLY these formulas for Calculations.",
    )

    if st.session_state["math_modeling"].strip():
        with st.expander("Preview Rendered Mathematical Equations", expanded=True):
            for raw_ln in st.session_state["math_modeling"].splitlines():
                ln = raw_ln.strip()
                if ln.startswith("$$") and ln.endswith("$$"):
                    st.latex(ln[2:-2].strip())
                elif ln.startswith("$") and ln.endswith("$") and len(ln) > 2:
                    st.latex(ln[1:-1].strip())
                elif "=" in ln and ("\\" in ln or "_" in ln or "^" in ln) and not ln.startswith("- "):
                    st.latex(ln)

    err_chk_col, err_cfg_col = st.columns([0.74, 0.26], vertical_alignment="center")
    with err_chk_col:
        st.checkbox(
            "Include Error Analysis section in the report (Optional - computed by AI)",
            key="include_error_analysis",
        )
    with err_cfg_col:
        if st.session_state["include_error_analysis"]:
            render_section_settings_popover("error_analysis", display_label=None)

    st.markdown('<div id="sec-readings" class="sec">2 · Experimental Readings & Data</div>', unsafe_allow_html=True)
    u1, u2 = st.columns(2)
    u1.file_uploader("Upload Excel / CSV (first column = X-axis)", type=["csv", "xlsx", "xls"],
                     key="upload", accept_multiple_files=False)
    u2.text_area("…or paste CSV readings (header row first)", key="readings_text", height=150,
                 placeholder="Voltage_V,Current_mA\n2.0,9.1\n4.0,18.2")

    try:
        _inputs, _df, _stats = collect_inputs()
        if _df is not None:
            with st.expander(f"Data preview · {len(_df)} rows", expanded=False):
                st.dataframe(_df, use_container_width=True)
            if _stats["columns"]:
                cols = st.columns(min(4, len(_stats["columns"])))
                for col, (name, v) in zip(cols, list(_stats["columns"].items())[:4]):
                    col.metric(f"{name} (mean)", f"{v['mean']:.4g}", f"σ = {v['std']:.3g}", delta_color="off")
                if _stats["efficiency"]:
                    st.success(
                        f"Efficiency detected ({_stats['efficiency']['method']}): "
                        f"mean {_stats['efficiency']['mean']:.1f} % · max {_stats['efficiency']['max']:.1f} %"
                    )
    except ValueError as exc:
        st.error(str(exc))

    st.markdown('<div id="sec-generate" class="sec">3 · Generate Report</div>', unsafe_allow_html=True)
    st.caption(
        "AI-synthesized analytical sections below use smart reasoning defaults (High thinking on Calculations & Discussion). "
        "Click '⚙️ Additional Settings' next to any section to override its model or thinking depth."
    )
    ai_out_keys = ("calculations", "results", "discussion", "conclusion")
    row1 = st.columns(2)
    for idx, sec_key in enumerate(ai_out_keys[:2]):
        with row1[idx]:
            render_section_settings_popover(sec_key, f"{LABELS[sec_key]} (AI Synthesized)")
    row2 = st.columns(2)
    for idx, sec_key in enumerate(ai_out_keys[2:]):
        with row2[idx]:
            render_section_settings_popover(sec_key, f"{LABELS[sec_key]} (AI Synthesized)")

    st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)
    if st.button(" Generate Report", type="primary"):
        missing = _validate_required_fields()
        if missing:
            st.error("Please fill in all mandatory fields before generating: **" + ", ".join(missing) + "**")
        else:
            try:
                inputs, df, stats = collect_inputs()
                logo_path = _save_uploaded_asset(logo_file, "college_logo")
                setup_image_path = _save_uploaded_asset(setup_img_file, "apparatus_setup")
                section_configs = collect_section_configs()

                # Silently check stored memory first; only call Gemini if unseen
                sections = lookup_silent_memory(
                    inputs,
                    st.session_state["include_error_analysis"],
                )

                if sections is None:
                    engine = get_engine()
                    if not engine:
                        st.stop()
                    bar = st.progress(0.0, text="Starting…")
                    sections = engine.generate_report(
                        inputs,
                        stats,
                        include_error_analysis=st.session_state["include_error_analysis"],
                        section_configs=section_configs,
                        progress=lambda i, n, label: bar.progress(
                            min(1.0, i / max(1, n)), text=f"Writing: {label}…"
                        ),
                    )
                    sections.pop("viva", None)
                    record_experiment_memory(
                        inputs,
                        stats,
                        sections,
                        st.session_state["include_error_analysis"],
                    )
                    bar.empty()
                else:
                    sections.pop("viva", None)

                chart_specs = sections.get("charts", [])
                if df is not None:
                    if "chart_specs" in inspect.signature(generate_graphs).parameters:
                        graphs = generate_graphs(df, OUTPUT_DIR, chart_specs=chart_specs)
                    else:
                        graphs = generate_graphs(df, OUTPUT_DIR)
                else:
                    graphs = []

                formatted_date = st.session_state["exp_date"].strftime("%d %B %Y")
                report = {
                    "meta": {
                        **inputs,
                        "student": st.session_state["student"].strip(),
                        "prn": st.session_state["prn"].strip(),
                        "year": st.session_state["year"].strip(),
                        "roll_no": st.session_state["roll_no"].strip(),
                        "division": st.session_state["division"].strip(),
                        "batch": st.session_state["batch"].strip(),
                        "date": formatted_date,
                        "logo_path": logo_path,
                        "setup_image_path": setup_image_path,
                    },
                    "sections": sections,
                    "viva": {"beginner": [], "intermediate": [], "advanced": []},
                    "stats": stats,
                    "graphs": graphs,
                    "df": df,
                }
                base = safe_filename(inputs["experiment"])
                report["pdf"] = build_pdf(report, os.path.join(OUTPUT_DIR, base + ".pdf"))
                report["docx"] = build_docx(report, os.path.join(OUTPUT_DIR, base + ".docx"))
                report["base"] = base
                st.session_state["report"] = report
                st.success("Report generated successfully.")
            except Exception as exc:
                st.error(f"Generation failed: {exc}")

    rep = st.session_state.get("report")
    if rep:
        st.markdown('<div class="sec">4 · Generated Report Preview</div>', unsafe_allow_html=True)
        preview_mode = st.radio(
            "Preview format",
            ["Formatted Document Sheet (A4)", "Actual Exported PDF Pages"],
            horizontal=True,
            label_visibility="collapsed",
        )
        if preview_mode == "Formatted Document Sheet (A4)":
            st.markdown(render_a4_preview(rep), unsafe_allow_html=True)
        else:
            pdf_bytes = rep["pdf"] if isinstance(rep["pdf"], (bytes, bytearray)) else open(rep["pdf"], "rb").read()
            if hasattr(st, "pdf"):
                st.pdf(pdf_bytes, height=850)
            else:
                b64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
                st.markdown(
                    f'<iframe src="data:application/pdf;base64,{b64_pdf}" '
                    f'width="100%" height="850px" style="border:1px solid #cbd5e1;border-radius:8px;"></iframe>',
                    unsafe_allow_html=True,
                )

        d1, d2 = st.columns(2)
        d1.markdown('<div class="sec">5 · Download PDF</div>', unsafe_allow_html=True)
        d1.download_button(
            "⬇️ Download PDF", rep["pdf"], f"{rep['base']}.pdf", "application/pdf", use_container_width=True
        )
        d2.markdown('<div class="sec">6 · Download DOCX</div>', unsafe_allow_html=True)
        d2.download_button(
            "⬇️ Download DOCX",
            rep["docx"],
            f"{rep['base']}.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )


# ================================================================= VIVA ====
def level_for(i, n):
    return "Beginner" if i < round(n * 0.4) else "Intermediate" if i < round(n * 0.8) else "Advanced"


with tab_viva:
    st.markdown('<div id="sec-viva" class="sec">Viva Mode - AI Oral Examination</div>', unsafe_allow_html=True)
    st.caption(
        "The examiner asks one department-specific question at a time, scores your answer for "
        "technical accuracy, confidence and completeness, and gives an overall mark out of 10."
    )
    viva = st.session_state.get("viva")
    if not viva:
        n_q = st.slider("Number of questions", 3, 10, 5)
        if st.button("▶️ Start Viva", type="primary"):
            if not st.session_state["experiment"].strip() or not st.session_state["aim"].strip():
                st.error("Fill in the experiment title and aim first (Build Your Lab Report tab).")
            else:
                engine = get_engine()
                if engine:
                    try:
                        inputs, _, stats = collect_inputs()
                        dept = inputs["department"]
                        ctx = engine.build_context(inputs, stats)
                        q = engine.viva_question(ctx, dept, [], level_for(0, n_q))
                        st.session_state["viva"] = {
                            "n": n_q,
                            "dept": dept,
                            "ctx": ctx,
                            "stage": "answering",
                            "items": [{"level": level_for(0, n_q), "q": q, "answer": "", "eval": None}],
                        }
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not start viva: {exc}")
    else:
        items, n, dept = viva["items"], viva["n"], viva["dept"]
        done = [it for it in items if it["eval"]]
        for it in done:
            ev = it["eval"]
            with st.expander(f"✅ {it['level']} · score {ev['score']:.1f}/10 - {it['q'][:80]}"):
                st.markdown(f"**Your answer:** {it['answer'] or '(blank)'}")
                st.markdown(f"**Feedback:** {ev['feedback']}")
                st.markdown(f"**Model answer:** {ev['model_answer']}")

        cur = items[-1]
        if viva["stage"] == "answering":
            st.progress((len(items) - 1) / n, text=f"Question {len(items)} of {n} · {cur['level']}")
            st.info(f"**Examiner:** {cur['q']}")
            ans = st.text_area("Your answer", key=f"viva_ans_{len(items)}", height=140)
            if st.button("Submit answer", type="primary"):
                engine = get_engine()
                if engine:
                    try:
                        cur["answer"] = ans
                        cur["eval"] = engine.viva_evaluate(viva["ctx"], dept, cur["q"], ans)
                        viva["stage"] = "feedback"
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Evaluation failed: {exc}")

        elif viva["stage"] == "feedback":
            ev = cur["eval"]
            st.info(f"**Examiner:** {cur['q']}")
            m = st.columns(4)
            m[0].metric("Technical accuracy", f"{ev['technical_accuracy']:.1f}/10")
            m[1].metric("Confidence", f"{ev['confidence']:.1f}/10")
            m[2].metric("Completeness", f"{ev['completeness']:.1f}/10")
            m[3].metric("Overall score", f"{ev['score']:.1f}/10")
            st.markdown(f"**Feedback:** {ev['feedback']}")
            st.markdown(f"**Model answer:** {ev['model_answer']}")
            last = len(items) >= n
            if st.button("Finish viva" if last else "Next question ➜", type="primary"):
                if last:
                    viva["stage"] = "done"
                    st.rerun()
                else:
                    engine = get_engine()
                    if engine:
                        try:
                            lvl = level_for(len(items), n)
                            q = engine.viva_question(viva["ctx"], dept, [i["q"] for i in items], lvl)
                            items.append({"level": lvl, "q": q, "answer": "", "eval": None})
                            viva["stage"] = "answering"
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Could not get next question: {exc}")
        else:
            avg = sum(i["eval"]["score"] for i in items) / len(items)
            st.success(f"Viva complete - average score **{avg:.1f}/10**")
            for key, label in (
                ("technical_accuracy", "Technical accuracy"),
                ("confidence", "Confidence"),
                ("completeness", "Completeness"),
            ):
                st.write(f"{label}: {sum(i['eval'][key] for i in items) / len(items):.1f}/10")
            st.write(
                "Verdict: "
                + (
                    "Excellent - exam ready."
                    if avg >= 8
                    else "Good - revise the weaker answers above."
                    if avg >= 6
                    else "Needs work - re-read the theory and retry."
                )
            )

        if st.button("🔄 Reset viva"):
            st.session_state.pop("viva")
            st.rerun()


# ===================================================== FOOTER + JS BRIDGE ==
render_footer()
