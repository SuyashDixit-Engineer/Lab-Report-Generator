"""AI layer: Per-section Gemini model & thinking-level routing, autonomous chart planner, and Viva mode."""
import json
import os
import re
import time
from collections import defaultdict

# Prefer the official Google GenAI SDK (supports explicit thinking_level control per request)
try:
    from google import genai as google_genai
    from google.genai import types as genai_types
    _HAS_NEW_SDK = True
except ImportError:
    google_genai = None
    genai_types = None
    _HAS_NEW_SDK = False

# Retain graceful fallback support for the legacy google-generativeai package
try:
    import google.generativeai as legacy_genai
except ImportError:
    legacy_genai = None

from utils import clean_text, extract_json, stats_to_text
from memory_store import build_few_shot_exemplars

# Strictly Free-Tier models from the Gemini 3 and Gemini 4 families
MODEL_CATALOG = {
    "gemini-4-hydrogen": {
        "label": "Gemini 4 Hydrogen (Free · Frontier Reasoning)",
        "tier": "Free & Paid Tier",
        "est_time": "8 – 25 sec",
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "default_thinking": "high",
        "best_for": "Best overall on Free tier; verifies unit conversions, multi-step math, and physical discussion.",
    },
    "gemini-3.8-flash": {
        "label": "Gemini 3.8 Flash (Free · Fast Flagship)",
        "tier": "Free & Paid Tier",
        "est_time": "5 – 10 sec",
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking": "medium",
        "best_for": "Fast, structured academic sections and chart planning with moderate reasoning depth.",
    },
    "gemini-3.6-flash": {
        "label": "Gemini 3.6 Flash (Free · Lightweight)",
        "tier": "Free & Paid Tier",
        "est_time": "4 – 8 sec",
        "thinking_levels": ["minimal", "low", "medium", "high"],
        "default_thinking": "medium",
        "best_for": "Quick formatting of descriptive sections (Objectives, Introduction, Procedure).",
    },
    "gemini-3.5-flash-lite": {
        "label": "Gemini 3.5 Flash-Lite (Free · Ultra-Fast)",
        "tier": "Free & Paid Tier",
        "est_time": "2 – 5 sec",
        "thinking_levels": ["minimal", "low", "medium", "high"],
        "default_thinking": "minimal",
        "best_for": "Instant drafts and straightforward text structuring with minimal latency.",
    },
}

DEFAULT_MODEL = "gemini-3.5-flash-lite"

SYSTEM = (
    "You are an engineering laboratory instructor authoring a rigorous, publication-grade "
    "undergraduate laboratory report in objective, past-tense academic prose tailored to the "
    "specified engineering department. Autonomously identify the exact sub-discipline of the "
    "experiment and apply accurate domain-specific terminology, physical principles, realistic "
    "measurement error mechanisms, and relevant standards (IS/ASTM/IEEE/ASME/IEC)—never force "
    "unrelated concepts.\n\n"
    "NON-NEGOTIABLE RULES:\n"
    "1. PRESERVE & EXPAND USER BASE: Treat the student's supplied text for Objectives, Problem "
    "Statement, Introduction, Assumptions/Specifications, Theory, Procedure, and Mathematical "
    "Modeling as the authoritative skeleton. Expand technical clarity and completeness without "
    "altering or contradicting any user-supplied fact, constant, or formula.\n"
    "2. INPUT EXHAUSTIVENESS (NO OMISSIONS): Account for EVERY element supplied by the user—"
    "every instrument in Apparatus, every constant/rating in Assumptions, every equation in "
    "Mathematical Modeling, and every measured/computed parameter in the data table must be "
    "explicitly addressed in its respective section.\n"
    "3. ZERO FABRICATION: Use ONLY the numbers, readings, and specs provided in the context. "
    "Never invent instrument least counts, ambient conditions, or unrecorded trials.\n"
    "4. ANTI-EXAGGERATION & EPISTEMIC CALIBRATION: Never use unquantified superlatives, hype, "
    "or AI filler ('in today's world', 'delve', 'crucial', 'vital', 'paramount', 'remarkable', "
    "'groundbreaking', 'testament', 'proves beyond doubt'). Replace qualitative praise with "
    "exact numbers and SI units.\n"
    "5. FORMATTING: Except for 'mathematical_modeling' (which keeps LaTeX equations wrapped in "
    "$$ ... $$) and 'charts' (structured JSON array), output clean plain text using '- ' for "
    "bullets and '1. ' for numbered steps (no markdown bold, italics, or '#' headings)."
)

PROMPTS = {
    "objectives": (
        "Refine and structure the student's base Objectives into clear, measurable '- ' bullet "
        "points starting with infinitive action verbs ('To determine...', 'To verify...', "
        "'To evaluate...', 'To analyze...'). Ensure every goal and parameter mentioned by the "
        "student is captured as a distinct, testable objective aligned with {dept} Engineering."
    ),
    "problem_statement": (
        "Write the PROBLEM STATEMENT / DESCRIPTION (130-180 words), expanding directly on the "
        "student's base input. Scope strictly to: (1) the specific engineering problem or "
        "unknown parameter being quantified, (2) why characterizing this behavior is necessary "
        "in practical {dept} Engineering design or operation, and (3) the exact independent-variable "
        "operating range tested (quoting min-to-max values with units from the data). Do not "
        "repeat detailed theory derivations here."
    ),
    "introduction": (
        "Write the INTRODUCTION (160-220 words), building on the student's base input. Scope "
        "strictly to: (1) the physical system, device, or phenomenon under investigation, "
        "(2) how the input (independent) variables govern the output (dependent) responses in "
        "{dept} Engineering applications, and (3) a brief roadmap of how experimental measurements "
        "are validated against theoretical predictions."
    ),
    "assumptions": (
        "Structure the student's base Assumptions / Specifications into a complete bulleted list "
        "('- ...') covering all boundary conditions, idealizations, physical constants, and "
        "rated component/fluid specifications supplied by the student. State exact numerical values "
        "and SI units for every constant or rating provided; do not invent unstated specifications."
    ),
    "theory": (
        "Write a comprehensive THEORY section (240-320 words) expanding the student's base notes. "
        "Explain: (1) the governing physical laws and conservation principles, (2) the physical "
        "meaning of the proportionalities and regime transitions expected in {dept} Engineering, "
        "and (3) how ideal theoretical behavior differs from real physical operation (e.g., losses, "
        "saturation, or non-linearities). Keep the student's core explanation intact; if a note "
        "contains a physical inaccuracy, state the exact law neutrally."
    ),
    "mathematical_modeling": (
        "Format and complete the MATHEMATICAL MODELING section using EVERY formula/equation "
        "supplied by the student. Each equation MUST be written in valid LaTeX display math format "
        "wrapped in $$ ... $$ on its own line (e.g., $$R = \\frac{V}{I}$$ or "
        "$$\\eta = \\frac{\\rho g Q H}{P_{in}} \\times 100\\%$$). "
        "Immediately below each equation, define every symbol with its SI unit using "
        "'- symbol: description (unit)' bullets. Keep all student equations intact."
    ),
    "procedure": (
        "Convert the student's base Procedure into a clear, sequential numbered list ('1. ...') in "
        "past-tense passive voice. Elaborate each student-described action into a complete, "
        "reproducible laboratory step specifying the exact apparatus/instrument used, the variable "
        "adjusted or held constant, and the parameter recorded. Match the natural step count of "
        "the student's workflow—never pad with trivial or fabricated steps."
    ),
    "calculations": (
        "Write the CALCULATIONS section using ONLY the exact formulas supplied in Mathematical "
        "Modeling, fixed constants/ratings in Assumptions / Specifications, and actual values "
        "from the readings table and statistics. Cover EVERY formula provided by the student.\n"
        "CRITICAL LAYOUT RULE — Format every calculation step strictly as two separate lines "
        "followed by a blank line:\n"
        "Line 1: 'Step N — <Parameter>: <Formula> = <Substituted numbers with SI units> = <Final value with SI units>'\n"
        "Line 2: One concise sentence explaining the physical significance of that calculated value.\n\n"
        "Include: (1) first/initial reading calculation, (2) peak or final reading calculation, "
        "(3) mean/overall parameter calculation across all trials, and (4) percentage error or "
        "deviation against any nominal/rated specification in Assumptions. "
        "Use clean, human-readable mathematical notation (e.g., 'R₁ = 1.0 V / 0.0046 A = 217.39 Ω', "
        "'% Error = (|219.70 - 220| / 220) × 100% = 0.14%'). NEVER output raw LaTeX '$', '\\frac', or '\\Omega'."
    ),
    "results": (
        "Write the RESULTS section (130-190 words). Report ALL numerical outcomes determined in "
        "the experiment—quoting exact min, max, mean, standard deviation, slope/R², and percentage "
        "deviation with SI units for every measured and calculated parameter. Follow the summary "
        "paragraph with a concise '- ' bulleted list of final determined values. State only factual "
        "outcomes here; reserve physical explanations for Discussion."
    ),
    "discussion": (
        "Write an in-depth DISCUSSION section (220-300 words) tailored to {dept} Engineering. "
        "Analyze: (1) the physical trends across the full operating range referencing Table 1, "
        "Table 2, and the plotted figures you planned in 'charts', (2) how closely experimental "
        "curves follow the theoretical model (citing R² linearity or deviation percentages), and "
        "(3) the underlying {dept} Engineering physical mechanisms causing any non-linearities, "
        "losses, or drift. Use normal readable notation—never raw LaTeX '$' or '\\frac'."
    ),
    "error_analysis": (
        "Write the ERROR ANALYSIS section (180-240 words). First quantify overall experimental "
        "scatter and accuracy using the computed standard deviation, R², and percentage deviation "
        "from nominal/theoretical values. Then detail 4-6 realistic, setup-specific sources of "
        "error in this {dept} Engineering experiment as '- ' bullets formatted strictly as:\n"
        "'- <Error Source>: <Directional physical effect on measured readings>; <Practical mitigation>'"
    ),
    "conclusion": (
        "Write the CONCLUSION (120-160 words). State directly whether each objective was achieved, "
        "restate the principal quantitative findings with SI units and error margins, define the "
        "valid operating limits observed for the governing law, and state one grounded engineering "
        "implication for {dept} Engineering systems."
    ),
}

CHART_PLANNER_PROMPT = (
    "Inspect the Experimental Readings Table headers and values, and design 1 to 4 publication-grade "
    "engineering plots best suited for this {dept} Engineering experiment. Return a JSON array of "
    "chart specification objects under the key 'charts'. Each object MUST follow this exact schema:\n"
    '{{"library": "seaborn" or "matplotlib", '
    '"chart_type": "linear_fit" | "poly_fit" | "line" | "bar" | "dual_axis" | "semilogx", '
    '"x_col": "<exact column name from table>", '
    '"y_col": "<exact numeric column name from table>", '
    '"y2_col": "<optional second numeric column name ONLY if chart_type is dual_axis, else empty string>", '
    '"title": "<Formal academic title, e.g. Output Head vs. Volumetric Flow Rate>", '
    '"x_label": "<Parameter Name (Unit)>", '
    '"y_label": "<Parameter Name (Unit)>", '
    '"y2_label": "<Second Parameter Name (Unit) if dual_axis, else empty string>"}}\n'
    "Selection rules:\n"
    "- Use 'seaborn' for 'linear_fit', 'poly_fit', 'line', and 'bar' plots.\n"
    "- Use 'matplotlib' for 'dual_axis' (e.g., Head & Efficiency vs Flow Rate) and 'semilogx' (e.g., frequency response).\n"
    "- Use 'linear_fit' for proportional laws (Ohm's law, Hooke's law); 'poly_fit' for curved characteristics (pump/engine curves); "
    "'bar' for discrete specimen/sample comparisons (e.g., concrete cube strength); 'line' for transient/time-series data.\n"
    "- If no readings table is provided, return an empty list []."
)

ORDER = [
    "objectives",
    "problem_statement",
    "introduction",
    "assumptions",
    "theory",
    "mathematical_modeling",
    "procedure",
    "calculations",
    "results",
    "discussion",
    "error_analysis",
    "conclusion",
]

LABELS = {
    "objectives": "Objectives",
    "problem_statement": "Problem Statement",
    "introduction": "Introduction",
    "assumptions": "Assumptions & Specifications",
    "theory": "Theory",
    "mathematical_modeling": "Mathematical Modeling",
    "procedure": "Procedure",
    "calculations": "Calculations",
    "results": "Results",
    "discussion": "Discussion",
    "error_analysis": "Error Analysis",
    "conclusion": "Conclusion",
    "viva": "Viva Q&A",
}

VIVA_Q_PROMPT = (
    "You are a {dept} Engineering external viva examiner conducting an oral exam on this "
    "experiment. Ask exactly ONE sharp, single-concept {level}-level oral question (1-2 sentences "
    "max—never ask multi-part essay questions) calibrated to:\n"
    "- beginner: governing law, SI units, or role of an instrument used in this setup.\n"
    "- intermediate: how changing an independent variable affects the formula/graph, or why a "
    "specific procedural precaution was taken.\n"
    "- advanced: physical cause of experimental deviation, fault/what-if scenario, or engineering "
    "scaling implication grounded in the recorded data.\n\n"
    "Do not repeat or paraphrase any previously asked question:\n{asked}\n\n"
    "Return only the question text in plain readable notation (no raw LaTeX)."
)

VIVA_EVAL_PROMPT = (
    "You are a strict, fair {dept} Engineering external viva examiner evaluating a student's "
    "oral response against the experiment's governing physics, formulas, and recorded data.\n"
    "Question: {question}\n"
    "Student answer: {answer}\n\n"
    "Score each criterion from 0.0 to 10.0 using this strict rubric:\n"
    "- technical_accuracy: Physical and mathematical correctness (0 if blank/wrong; 4-6 if "
    "partially right with missing units/conditions; 8-10 if exact).\n"
    "- confidence: Directness, clarity, and decisiveness of engineering expression without "
    "vague guessing or filler (0 if blank/evasive).\n"
    "- completeness: Coverage of the core mechanism, formula relationship, or physical cause "
    "required by the question.\n"
    "- score: Overall mark calibrated to (0.5 * technical_accuracy + 0.3 * completeness + "
    "0.2 * confidence), rounded to one decimal place.\n\n"
    'Return JSON ONLY: {{"technical_accuracy": <0-10>, "confidence": <0-10>, '
    '"completeness": <0-10>, "score": <0-10>, '
    '"feedback": "2-3 direct, constructive sentences identifying what was accurate and what was missed", '
    '"model_answer": "2-4 sentence technically exact answer with SI units in normal readable text (no raw LaTeX)"}}.'
)


def _normalize_latex_blocks(text: str) -> str:
    """Ensure standalone LaTeX equation lines are properly wrapped in $$ ... $$."""
    out_lines = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            out_lines.append("")
            continue
        if line.startswith("$$") and line.endswith("$$"):
            out_lines.append(line)
        elif line.startswith("$") and line.endswith("$") and len(line) > 2:
            out_lines.append(f"$${line[1:-1].strip()}$$")
        elif ("=" in line and ("\\" in line or "_" in line or "^" in line)) and not line.startswith("- "):
            out_lines.append(f"$${line}$$")
        else:
            out_lines.append(line)
    return "\n".join(out_lines)


_SUBSCRIPTS = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")
_SUPERSCRIPTS = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")

_GREEK_AND_SYMBOLS = {
    r"\Omega": "Ω", r"\omega": "ω", r"\eta": "η", r"\rho": "ρ",
    r"\Delta": "Δ", r"\delta": "δ", r"\sigma": "σ", r"\Sigma": "Σ",
    r"\theta": "θ", r"\alpha": "α", r"\beta": "β", r"\gamma": "γ",
    r"\lambda": "λ", r"\mu": "μ", r"\pi": "π", r"\phi": "φ",
    r"\times": "×", r"\cdot": "·", r"\div": "÷", r"\pm": "±",
    r"\approx": "≈", r"\neq": "≠", r"\leq": "≤", r"\geq": "≥",
    r"\infty": "∞", r"\degree": "°", r"\%": "%",
}


def latex_to_readable(text: str) -> str:
    """Convert any LaTeX expressions ($...$, $$...$$, \\frac, \\Omega, subscripts) into clean readable math."""
    if not text:
        return ""

    s = text.replace("$$", "").replace("$", "")
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit)\{([^{}]*)\}", r"\1", s)

    def _repl_frac(m):
        num, den = m.group(1).strip(), m.group(2).strip()
        num_fmt = num if re.match(r"^[A-Za-z0-9_.]+$", num) else f"({num})"
        den_fmt = den if re.match(r"^[A-Za-z0-9_.]+$", den) else f"({den})"
        return f"{num_fmt} / {den_fmt}"

    for _ in range(3):
        s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", _repl_frac, s)

    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", s)

    for cmd, uni in _GREEK_AND_SYMBOLS.items():
        s = s.replace(cmd, uni)

    s = re.sub(r"_\{([0-9+-=()]+)\}", lambda m: m.group(1).translate(_SUBSCRIPTS), s)
    s = re.sub(r"_([0-9])", lambda m: m.group(1).translate(_SUBSCRIPTS), s)
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)

    s = re.sub(r"\^\{([0-9+-=()]+)\}", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)
    s = re.sub(r"\^([0-9])", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^\1", s)

    s = s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\!", "")
    s = s.replace("{", "").replace("}", "")
    return s


def sanitize_thinking_level(model_name: str, thinking_level: str | None) -> str:
    """Validate and normalize thinking_level for the chosen Gemini model to prevent 400 INVALID_ARGUMENT errors."""
    spec = MODEL_CATALOG.get(model_name)
    if not spec:
        return (thinking_level or "high").strip().lower()
    allowed = spec["thinking_levels"]
    lvl = (thinking_level or spec["default_thinking"]).strip().lower()
    return lvl if lvl in allowed else spec["default_thinking"]


# Define the AIEngine class to encapsulate all Gemini API interactions, per-section model/thinking routing,
# autonomous chart planning, report synthesis, and live Viva oral exam evaluation.
# Importance: Centralizes all LLM orchestration and error recovery in one modular layer decoupled from UI and PDF/DOCX builders.
class AIEngine:
    """Core AI orchestrator supporting per-section model + thinking_level routing and chart planning."""

    # Step-by-step initialization of the AI client, default model, and default thinking depth.
    # Importance: Validates credentials upfront and configures the SDK client once per session.
    def __init__(self, api_key=None, model=None, thinking_level=None):
        # Step 1: Retrieve the API key from the explicit argument or the GEMINI_API_KEY environment variable, trimming whitespace.
        # Importance: Prevents authentication errors caused by accidental spaces or newline characters in .env files.
        key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()

        # Step 2: Check whether the resolved API key string is empty.
        # Importance: Guards against unauthenticated API calls before initializing any client object.
        if not key:
            # Raise a clear ValueError instructing the user to add GEMINI_API_KEY to .env.
            # Importance: Fails fast with a user-friendly message instead of cryptic network errors.
            raise ValueError("GEMINI_API_KEY is missing. Please set it in your .env file.")

        # Step 3: Store the validated API key on the instance for reference.
        # Importance: Keeps credentials encapsulated inside the engine instance.
        self._api_key = key

        # Step 4: Set the fallback model to DEFAULT_MODEL ('gemini-4-hydrogen'), enforcing Free-Tier catalog membership.
        # Importance: 'gemini-4-hydrogen' delivers frontier reasoning on the Free tier and blocks non-free model IDs.
        self.model_name = model if model in MODEL_CATALOG else DEFAULT_MODEL

        # Step 5: Sanitize and store the default thinking level compatible with self.model_name.
        # Importance: Prevents invalid thinking_level combinations (such as 'minimal' on Gemini 4 models).
        self.thinking_level = sanitize_thinking_level(self.model_name, thinking_level)

        # Step 6: Initialize the modern google-genai Client if available, or fall back to legacy google-generativeai.
        # Importance: Enables explicit per-call thinking_level control while staying backward-compatible with older environments.
        if _HAS_NEW_SDK:
            # Instantiate the official google.genai Client bound to the validated API key.
            # Importance: Allows passing a custom model and ThinkingConfig on every individual generate_content() call.
            self._client = google_genai.Client(api_key=key)
        elif legacy_genai is not None:
            # Configure the legacy google-generativeai SDK globally with the API key.
            # Importance: Ensures the app still operates even if 'pip install google-genai' has not been run yet.
            legacy_genai.configure(api_key=key)
            # Mark self._client as None so _complete() knows to use the legacy fallback path.
            self._client = None
        else:
            # Raise an ImportError if neither Google Gemini SDK is installed in the Python environment.
            # Importance: Tells the user the exact pip command required to fix their environment.
            raise ImportError("Install 'google-genai' (pip install -U google-genai) to run AIEngine.")

    # Internal resilient completion method supporting per-call model selection, thinking_level, JSON mode, and rate-limit retries.
    # Importance: Isolates API transport, thinking configuration, and 429 quota backoff so all public methods stay clean.
    def _complete(self, prompt, json_mode=False, model_name=None, thinking_level=None):
        """Execute a Gemini call with explicit model + thinking_level and automatic 429 retry backoff."""
        # Step 1: Resolve the target model against MODEL_CATALOG (Free-Tier only), falling back to self.model_name.
        # Importance: Ensures only approved Free-Tier Gemini 3/4 models are called even if stale session state is passed.
        target_model = model_name if model_name in MODEL_CATALOG else self.model_name

        # Step 2: Resolve and validate the thinking level for target_model using sanitize_thinking_level().
        # Importance: Guarantees the API never rejects a request with a 400 INVALID_ARGUMENT error due to unsupported thinking levels.
        target_thinking = sanitize_thinking_level(target_model, thinking_level or self.thinking_level)

        # Step 3: Initialize 'last' to track the most recent exception across retry attempts.
        # Importance: Preserves the exact root-cause error message if all retries fail.
        last = None

        # Step 4: Attempt the API call up to 3 times to recover from transient network glitches or free-tier rate limits.
        # Importance: Prevents temporary quota spikes from aborting multi-batch report generation.
        for attempt in range(3):
            # Begin a protected try block around the remote inference call.
            # Importance: Catches HTTP 429 rate limits and socket timeouts cleanly without crashing Streamlit.
            try:
                # Check if the modern google-genai SDK client is active.
                # Importance: Uses the official SDK path that supports explicit ThinkingConfig(thinking_level=...).
                if _HAS_NEW_SDK and self._client is not None:
                    # Build the configuration keyword dictionary with SYSTEM instructions and explicit thinking_level.
                    # Importance: Enforces academic rules and routes the exact user-selected reasoning depth to the model.
                    cfg_kwargs = {
                        "system_instruction": SYSTEM,
                        "thinking_config": genai_types.ThinkingConfig(
                            thinking_level=target_thinking.upper()
                        ),
                    }

                    # Enable strict JSON MIME output when json_mode is True.
                    # Importance: Forces the model to emit valid JSON without markdown fences or conversational text.
                    if json_mode:
                        cfg_kwargs["response_mime_type"] = "application/json"

                    # Execute the content generation request against target_model with the assembled configuration.
                    # Importance: Performs the LLM inference and returns the response object.
                    resp = self._client.models.generate_content(
                        model=target_model,
                        contents=prompt,
                        config=genai_types.GenerateContentConfig(**cfg_kwargs),
                    )

                    # Extract and return the generated text payload from the response.
                    # Importance: Delivers the raw string output back to the caller for JSON parsing or text cleaning.
                    return resp.text

                # Fallback execution path when only the legacy google-generativeai SDK is installed.
                # Importance: Maintains uninterrupted functionality across environments with older package versions.
                leg_model = legacy_genai.GenerativeModel(target_model, system_instruction=SYSTEM)
                # Initialize an empty generation config dictionary for the legacy SDK.
                cfg = {}
                # Enforce JSON output mode on the legacy SDK if requested.
                if json_mode:
                    cfg["response_mime_type"] = "application/json"
                # Run inference using the legacy SDK and return its text output.
                return leg_model.generate_content(prompt, generation_config=cfg).text

            # Catch any exception raised during the API request.
            # Importance: Enables smart branching between rate-limit cooldowns and generic transient retries.
            except Exception as exc:
                # Save the exception object for potential re-raising after attempt 3.
                # Importance: Ensures full diagnostic visibility if all attempts fail.
                last = exc

                # Convert the exception into a string for error-code inspection.
                # Importance: Allows detecting HTTP 429 status codes and 'quota' keywords.
                err_str = str(exc)

                # Check whether the failure is a rate-limit / quota exhaustion error.
                # Importance: Quota limits require waiting for the rolling 60-second window to reset before retrying.
                if "429" in err_str or "quota" in err_str.lower():
                    # Parse the server's exact 'retry in Xs' recommendation from the error text.
                    # Importance: Avoids arbitrary delays by waiting the exact cooldown duration requested by the API.
                    match = re.search(r"retry in (\d+(?:\.\d+)?)s", err_str, re.IGNORECASE)

                    # Add a 2-second safety margin to the parsed cooldown, or default to 35 seconds if omitted.
                    # Importance: Ensures the rate-limit bucket has replenished before firing the retry.
                    wait_sec = (float(match.group(1)) + 2.0) if match else 35.0

                    # Pause execution for the calculated duration, capped at 65 seconds maximum.
                    # Importance: Recovers automatically from quota throttling without freezing the UI indefinitely.
                    time.sleep(min(wait_sec, 65.0))
                else:
                    # Apply progressive linear backoff (2s after attempt 0, 4s after attempt 1) for non-quota errors.
                    # Importance: Gives transient network or server hiccups brief breathing room to self-resolve.
                    time.sleep(2 * (attempt + 1))

        # Raise a descriptive RuntimeError if all 3 attempts failed.
        # Importance: Surfaces a clean, actionable error alert in the Streamlit interface.
        raise RuntimeError(f"Gemini request failed after 3 attempts ({target_model}): {last}")

    # Static method to assemble all experiment metadata, user inputs, equations, readings, and stats into one grounded context block.
    # Importance: Provides a single factual source of truth shared identically across all section batches and Viva evaluations.
    @staticmethod
    def build_context(inputs, stats):
        """Assemble all user inputs, constants, formulas, readings, and statistics into one grounded context block."""
        # Extract the selected engineering branch (e.g., Mechanical, Electrical) from user inputs.
        # Importance: Anchors the model's autonomous terminology, standards, and error analysis to the correct department.
        dept = inputs["department"]

        # Construct and return the structured context string wrapping every student input and computed statistic.
        # Importance: Grounds the LLM strictly in actual experiment facts, constants, formulas, and readings to eliminate fabrication.
        return (
            # Mark the start of the grounded dataset.
            f"=== EXPERIMENT DATA & STUDENT BASE INPUTS ===\n"
            # Specify the target engineering department.
            f"Department: Department of {dept} Engineering\n"
            # Specify the official experiment title.
            f"Experiment Title: {inputs['experiment']}\n"
            # Specify the mandatory Aim statement verified in the Conclusion.
            f"Aim: {inputs['aim']}\n"
            # Provide the apparatus/equipment list (or 'not provided' if left blank).
            f"Apparatus / Equipment / Setup: {inputs.get('apparatus') or 'not provided'}\n"
            # Provide the student's base Objectives so the AI refines rather than replaces them.
            f"Student Base Objectives: {inputs.get('objectives') or 'not provided'}\n"
            # Provide the student's base Problem Statement for structured domain expansion.
            f"Student Base Problem Statement / Description: {inputs.get('problem_statement') or 'not provided'}\n"
            # Provide the student's base Introduction for contextual alignment.
            f"Student Base Introduction: {inputs.get('introduction') or 'not provided'}\n"
            # Explicitly flag Assumptions/Specifications so the AI extracts fixed constants/ratings for Calculations.
            f"Student Base Assumptions / Specifications (EXTRACT ANY FIXED CONSTANTS OR RATED VALUES FOR CALCULATIONS):\n"
            f"{inputs.get('assumptions') or 'not provided'}\n"
            # Provide the student's base Theory notes so the AI builds directly upon their conceptual foundation.
            f"Student Base Theory: {inputs.get('theory') or 'not provided'}\n"
            # Lock Calculations strictly to the user-entered LaTeX equations supplied here.
            f"Student Mathematical Modeling Equations (LaTeX - USE THESE EXACT FORMULAS FOR CALCULATIONS):\n"
            f"{inputs.get('math_modeling') or 'not provided'}\n"
            # Provide the student's base Procedure notes to be converted into past-tense numbered laboratory steps.
            f"Student Base Procedure: {inputs.get('procedure') or 'not provided'}\n"
            # Inject the formatted experimental readings table so sample calculations cite exact trial numbers.
            f"Experimental Readings Table:\n{inputs.get('readings_text') or 'none'}\n"
            # Inject deterministic Python-computed statistics (mean, min, max, std, efficiency) so aggregates are 100% exact.
            f"Computed Statistical Summary:\n{stats_to_text(stats)}\n"
            # Mark the end of the grounded dataset.
            f"=== END DATA ==="
        )

    # Generate all active report sections and the autonomous chart plan grouped by (model, thinking_level).
    # Intentionally skips Viva Q&A bank generation during report creation to cut latency and token consumption in half.
    # Importance: Delivers per-section model & thinking customization while batching identical configurations into minimal API calls.
    def generate_report(
        self,
        inputs,
        stats,
        graphs=None,
        include_error_analysis=True,
        progress=None,
        section_configs=None,
    ):
        """Generate all report sections + chart plan grouped by (model, thinking_level).
        Skips upfront Viva Q&A bank generation for fast, low-token execution.
        """
        # Step 1: Read the selected engineering department from user inputs.
        # Importance: Used to customize section instructions, chart rules, and progress bar labels.
        dept = inputs["department"]

        # Step 2: Assemble the master grounded context string from all user inputs and computed statistics.
        # Importance: Ensures every batch operates on the exact same factual dataset.
        ctx = self.build_context(inputs, stats)

        # Step 3: Append titles of any pre-generated graphs if passed by a legacy caller.
        # Importance: Preserves backward compatibility with older call signatures.
        if graphs:
            ctx += "\nPre-generated Graphs: " + "; ".join(g["title"] for g in graphs)

        # Step 4: Determine which report sections are active, omitting 'error_analysis' if unchecked in the UI.
        # Importance: Adapts the JSON schema dynamically to match the user's report configuration.
        active_keys = [k for k in ORDER if k != "error_analysis" or include_error_analysis]

        # Step 5: Retrieve the per-section configuration map ({section_key: {"model": ..., "thinking_level": ...}}).
        # Importance: Allows each section to use the custom model and thinking depth chosen in its Additional Settings popover.
        cfg_map = section_configs or {}

        # Step 6: Group active sections that share the exact same (model, thinking_level) pair into consolidated batches.
        # Importance: Avoids making 12 separate API calls when sections share settings—saving both latency and free-tier RPM/TPM quota.
        batches = defaultdict(list)
        for key in active_keys:
            # Look up the custom settings dictionary for this section, or default to empty dict.
            sec_cfg = cfg_map.get(key) or {}
            # Resolve the chosen model against MODEL_CATALOG, falling back to self.model_name.
            raw_m = sec_cfg.get("model")
            m_name = raw_m if raw_m in MODEL_CATALOG else self.model_name
            # Resolve and sanitize the chosen thinking level for this section's model.
            t_lvl = sanitize_thinking_level(m_name, sec_cfg.get("thinking_level") or self.thinking_level)
            # Append this section key to the batch matching its (model, thinking_level) tuple.
            batches[(m_name, t_lvl)].append(key)

        # Step 7: Convert the grouped batches dictionary into an ordered list of ((model, thinking_level), keys) pairs.
        # Importance: Enables deterministic iteration and step-by-step UI progress tracking.
        batch_items = list(batches.items())

        # Step 8: Identify the batch with the highest thinking level so 'charts' planning piggybacks on the strongest reasoning call.
        # Importance: Ensures chart type and library selection benefits from the highest reasoning tier without an extra API call.
        chart_batch_idx = 0
        rank = {"xhigh": 4, "high": 3, "medium": 2, "low": 1, "minimal": 0}
        for idx, ((_, t_lvl), _) in enumerate(batch_items):
            # Update chart_batch_idx whenever a batch with equal or higher thinking rank is found.
            if rank.get(t_lvl, 0) >= rank.get(batch_items[chart_batch_idx][0][1], 0):
                chart_batch_idx = idx

        # Step 9: Count total batches and initialize a dictionary to merge parsed JSON outputs across all batches.
        # Importance: Prepares progress denominator and unified storage for multi-batch responses.
        total_steps = len(batch_items)
        parsed_all = {}

        # Step 10: Execute each (model, thinking_level) batch sequentially and merge its JSON output into parsed_all.
        # Importance: Respects every section's individual model and thinking preference while keeping JSON parsing strict.
        for step_idx, ((m_name, t_lvl), keys_in_batch) in enumerate(batch_items):
            # Determine whether this batch should also generate the 'charts' visualization blueprint.
            # Importance: Ensures 'charts' is requested exactly once in the highest-thinking batch.
            include_charts = step_idx == chart_batch_idx

            # Update the Streamlit progress bar with the current batch number, section names, model, and thinking level.
            # Importance: Gives the user transparent real-time feedback on which model and thinking level is currently running.
            if progress:
                sec_names = ", ".join(LABELS[k] for k in keys_in_batch[:3])
                if len(keys_in_batch) > 3:
                    sec_names += f" +{len(keys_in_batch) - 3} more"
                progress(
                    step_idx,
                    total_steps,
                    f"Batch {step_idx + 1}/{total_steps}: {sec_names} ({m_name} · {t_lvl})",
                )

            # Build the prompt instructions string for all sections assigned to this batch.
            # Importance: Tailors every section prompt to the selected engineering department.
            section_specs = "\n".join(
                f'- "{key}": {PROMPTS[key].replace("{dept}", dept)}'
                for key in keys_in_batch
            )

            # Initialize the required JSON schema dictionary for this batch's sections.
            # Importance: Anchors the model's response keys so every requested section is returned.
            schema_dict = {key: "..." for key in keys_in_batch}

            # Append CHART_PLANNER_PROMPT and the 'charts' schema template if this is the designated chart-planning batch.
            # Importance: Generates autonomous Seaborn/Matplotlib chart blueprints at zero extra API call cost.
            if include_charts:
                section_specs += f'\n- "charts": {CHART_PLANNER_PROMPT.replace("{dept}", dept)}'
                schema_dict["charts"] = [
                    {
                        "library": "seaborn",
                        "chart_type": "linear_fit",
                        "x_col": "...",
                        "y_col": "...",
                        "y2_col": "",
                        "title": "...",
                        "x_label": "...",
                        "y_label": "...",
                        "y2_label": "",
                    }
                ]
            learned_exemplars = build_few_shot_exemplars(
                inputs, keys_in_batch, max_examples=2
            )

            # Serialize the batch JSON schema into a compact string for prompt injection.
            # Importance: Provides an unambiguous structural template for the model to follow.
            schema_example = json.dumps(schema_dict)
            # Assemble the complete prompt for this batch combining context, JSON schema, instructions, and guardrails.
            # Importance: Enforces formula locking, input preservation, and anti-exaggeration rules in every batch.
            combined_prompt = (
                f"{ctx}"
                f"{learned_exemplars}\n\n"
                f"TASK: Generate the specified laboratory report sections for a "
                f"Department of {dept} Engineering report in a SINGLE valid JSON object.\n"
                f"Exact JSON keys required: {schema_example}\n\n"
                "Section instructions:\n"
                f"{section_specs}\n\n"
                "CRITICAL OUTPUT RULES:\n"
                "1. Return valid JSON only.\n"
                "2. Treat the student's supplied base sections as the foundation—refine and polish them without altering their core facts or formulas.\n"
                "3. In 'calculations', use ONLY the formulas supplied in 'Student Mathematical Modeling Equations' "
                "together with any fixed constants, physical properties, or nominal/rated values stated in "
                "'Student Base Assumptions / Specifications'.\n"
                "4. Escape backslashes properly inside JSON strings (e.g., use \\\\frac instead of \\frac).\n"
                "5. Keep tone authoritative, detailed, and realistic—never over-exaggerated."
            )

            # Execute this batch against its chosen model and thinking level in strict JSON mode.
            # Importance: Runs inference with the exact user-configured reasoning depth for these sections.
            raw = self._complete(
                combined_prompt,
                json_mode=True,
                model_name=m_name,
                thinking_level=t_lvl,
            )

            # Parse the returned JSON string and merge its keys into the master parsed_all dictionary.
            # Importance: Aggregates outputs from all batches into one unified dictionary for post-processing.
            parsed_all.update(extract_json(raw))

        # Step 11: Initialize the cleaned output dictionary that will be consumed by the preview, PDF, and DOCX builders.
        # Importance: Prepares sanitized text and math blocks in canonical academic order.
        sections = {}

        # Step 12: Post-process every active section key in canonical ORDER.
        # Importance: Ensures consistent formatting, LaTeX block normalization, and readable Unicode math across the entire report.
        for key in active_keys:
            # Fetch the raw generated text for this section, defaulting to empty string if absent.
            # Importance: Prevents KeyError crashes if a key is ever missing.
            val = parsed_all.get(key, "")

            # Join list elements with newlines if the model returned a JSON array instead of a single string.
            # Importance: Ensures bullet points and numbered steps render properly line-by-line.
            if isinstance(val, list):
                val = "\n".join(str(item) for item in val)

            # Preserve $$...$$ LaTeX equations in 'mathematical_modeling', and convert all prose sections to readable Unicode math.
            # Importance: Allows KaTeX/matplotlib equation rendering in Section 6 while preventing raw '\Omega' or '$' in prose sections.
            if key == "mathematical_modeling":
                # Fall back to the student's original math_modeling input if the AI output is empty.
                raw_math = str(val).strip() or inputs.get("math_modeling", "").strip()
                # Wrap standalone equations in $$ ... $$ delimiters.
                sections[key] = _normalize_latex_blocks(raw_math)
            else:
                # Strip markdown artifacts and translate inline LaTeX commands to Unicode symbols (Ω, ×, ², ₁).
                sections[key] = latex_to_readable(clean_text(str(val)))

        # Step 13: Extract and validate the AI-generated 'charts' blueprint list from parsed_all.
        # Importance: Passes clean, dict-only chart specifications to graph_generator.py while ignoring malformed entries.
        raw_charts = parsed_all.get("charts", [])
        sections["charts"] = [c for c in raw_charts if isinstance(c, dict)] if isinstance(raw_charts, list) else []

        # Step 14: Skip upfront Viva Q&A bank generation and store empty placeholder lists.
        # Importance: Eliminates an entire multi-thousand-token LLM call, cutting report generation time and quota usage in half.
        sections["viva"] = {"beginner": [], "intermediate": [], "advanced": []}

        # Step 15: Mark the UI progress bar as 100% complete if a progress callback was supplied.
        # Importance: Signals the Streamlit interface to clear the progress indicator and display the finished report.
        if progress:
            progress(total_steps, total_steps, "Done")

        # Step 16: Return the finalized dictionary of report sections and chart specifications.
        return sections

    # Generate a single fresh, non-duplicate oral exam question on demand during interactive Viva Mode.
    # Importance: Uses fast 'low' thinking so live oral exam questions appear almost instantaneously without waiting.
    def viva_question(self, ctx, dept, asked, level):
        """Generate one new, non-duplicate oral viva question at the requested difficulty level."""
        # Step 1: Format previously asked questions into a bulleted exclusion list (or '(none yet)' on question 1).
        # Importance: Prevents the AI examiner from repeating or paraphrasing questions already asked in the session.
        asked_txt = "\n".join(f"- {q}" for q in asked) or "(none yet)"

        # Step 2: Populate VIVA_Q_PROMPT with the department, target difficulty tier, and exclusion history.
        # Importance: Calibrates question depth cleanly across Beginner, Intermediate, and Advanced stages.
        task = VIVA_Q_PROMPT.format(dept=dept, level=level.lower(), asked=asked_txt)

        # Step 3: Request one concise oral question using 'low' thinking and sanitize into readable plain text.
        # Importance: Keeps interactive Viva turn latency low while preventing raw LaTeX clutter in the question prompt.
        return latex_to_readable(
            clean_text(self._complete(f"{ctx}\n\nTASK: {task}", thinking_level="low"))
        )

    # Evaluate a student's oral Viva answer against the experiment context and return rubric marks + feedback.
    # Importance: Uses 'medium' thinking in JSON mode to verify physical accuracy and produce structured scorecard metrics.
    def viva_evaluate(self, ctx, dept, question, answer):
        """Grade a student's oral viva answer across 3 rubric metrics and generate feedback + a model answer."""
        # Step 1: Build the examiner grading prompt with the asked question and student's response (explicitly marking blank answers).
        # Importance: Ensures blank submissions receive a 0 score rather than being hallucinated as valid answers.
        task = VIVA_EVAL_PROMPT.format(dept=dept, question=question, answer=answer or "(no answer)")

        # Step 2: Call the model in strict JSON mode with 'medium' thinking to verify technical correctness and units.
        # Importance: Produces reliable rubric scores and constructive feedback without excessive wait time.
        data = extract_json(
            self._complete(f"{ctx}\n\nTASK: {task}", json_mode=True, thinking_level="medium")
        )

        # Step 3: Define a local helper to safely parse numeric scores and clamp them within [0.0, 10.0].
        # Importance: Protects Streamlit metric cards from crashing if the LLM outputs out-of-range or non-numeric values.
        def num(k):
            try:
                # Convert value to float and bound strictly between 0.0 and 10.0.
                return max(0.0, min(10.0, float(data.get(k, 0))))
            except (TypeError, ValueError):
                # Default safely to 0.0 if parsing fails.
                return 0.0

        # Step 4: Return the normalized evaluation dictionary with clamped scores and readable feedback/model answer.
        # Importance: Delivers the exact schema expected by the Viva Mode scorecard and summary report.
        return {
            "technical_accuracy": num("technical_accuracy"),
            "confidence": num("confidence"),
            "completeness": num("completeness"),
            "score": num("score"),
            "feedback": latex_to_readable(clean_text(str(data.get("feedback", "")))),
            "model_answer": latex_to_readable(clean_text(str(data.get("model_answer", "")))),
        }