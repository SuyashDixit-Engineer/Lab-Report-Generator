import os
from utils import df_to_rows, to_bullets

DEPARTMENTS = ["Mechanical", "Electrical", "Civil", "Electronics", "Chemical"]


def build_blocks(report):
    m, s = report["meta"], report["sections"]
    out = []
    fig_num = 1
    tbl_num = 1

    def add(heading, blocks):
        cleaned = [b for b in blocks if b and (b[0] != "text" or str(b[1]).strip())]
        if cleaned:
            out.append((heading, cleaned))

    # 1. Aim & 2. Objectives
    add("Aim", [("text", m.get("aim", ""))])
    add("Objectives", [("text", s.get("objectives") or m.get("objectives", ""))])

    # 3. Problem Statement & 4. Introduction
    add(
        "Problem Statement / Description",
        [("text", s.get("problem_statement") or m.get("problem_statement", ""))],
    )
    add("Introduction", [("text", s.get("introduction") or m.get("introduction", ""))])

    # 5. Theory -> 6. Mathematical Modeling -> 7. Assumptions & Specifications
    add("Theory", [("text", s.get("theory") or m.get("theory", ""))])

    math_content = s.get("mathematical_modeling") or m.get("math_modeling", "")
    if math_content.strip():
        add("Mathematical Modeling", [("latex", math_content)])

    add(
        "Assumptions & Specifications",
        [("text", s.get("assumptions") or m.get("assumptions", ""))],
    )

    # 8. Apparatus / Equipment / Setup (+ Setup Image)
    app_blocks = [("text", to_bullets(m.get("apparatus", "")))]
    setup_img = m.get("setup_image_path")
    if setup_img and os.path.exists(setup_img):
        app_blocks.append(("image", setup_img, f"Figure {fig_num}: Experimental Apparatus / Setup"))
        fig_num += 1
    add("Apparatus / Equipment / Setup", app_blocks)

    # 9. Procedure
    add("Procedure", [("text", s.get("procedure") or m.get("procedure", ""))])

    # 10. Observations & Statistical Summary (Formally Numbered Tables)
    obs_blocks = []
    df = report.get("df")
    if df is not None and len(df):
        max_rows = 40
        header, rows = df_to_rows(df, max_rows=max_rows)
        obs_blocks.append(("sub", f"Table {tbl_num}: Experimental Observation Readings"))
        tbl_num += 1
        obs_blocks.append(("table", header, rows))
        if len(df) > max_rows:
            obs_blocks.append((
                "text",
                f"Note: Table 1 displays the first {max_rows} of {len(df)} total recorded observations.",
            ))

    st_ = report.get("stats") or {}
    if st_.get("columns"):
        header = ["Parameter", "Mean", "Max", "Min", "Std Dev"]
        rows = [
            [c, f"{v['mean']:.4g}", f"{v['max']:.4g}", f"{v['min']:.4g}", f"{v['std']:.4g}"]
            for c, v in st_["columns"].items()
        ]
        obs_blocks.append(("sub", f"Table {tbl_num}: Statistical Summary of Measured Parameters"))
        tbl_num += 1
        obs_blocks.append(("table", header, rows))
        eff = st_.get("efficiency")
        if eff:
            obs_blocks.append((
                "text",
                f"Computed Efficiency ({eff['method']}): mean = {eff['mean']:.2f} %, "
                f"maximum = {eff['max']:.2f} %, minimum = {eff['min']:.2f} %.",
            ))

    add("Observations & Statistical Summary", obs_blocks)

    # 11. Graphical Analysis (Dedicated Section for Characteristic Curves)
    graphs = report.get("graphs") or []
    if graphs:
        graph_blocks = []
        for g in graphs:
            graph_blocks.append(("image", g["path"], f"Figure {fig_num}: {g['title']}"))
            fig_num += 1
        add("Graphical Analysis", graph_blocks)

    # 12. Calculations
    add("Calculations", [("text", s.get("calculations", ""))])

    # 13. Results
    add("Results", [("text", s.get("results", ""))])

    # 14. Discussion (Mandatory Core Section)
    add("Discussion", [("text", s.get("discussion", ""))])

    # 15. Error Analysis (Optional via UI Checkbox)
    if s.get("error_analysis", "").strip():
        add("Error Analysis", [("text", s["error_analysis"])])

    # 16. Conclusion
    add("Conclusion", [("text", s.get("conclusion", ""))])

    # 17. References & Standards (Optional)
    if s.get("references", "").strip():
        add("References & Standards", [("text", s["references"])])

    return out