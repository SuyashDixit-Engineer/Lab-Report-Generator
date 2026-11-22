"""Silent backend memory store and few-shot self-learning retriever for Lab Report Generator."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
from typing import Any

from utils import OUTPUT_DIR

MEMORY_FILE = os.path.join(OUTPUT_DIR, "report_memory.json")


def _load_db() -> dict[str, Any]:
    if not os.path.exists(MEMORY_FILE):
        return {}
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_db(db: dict[str, Any]) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    tmp_path = MEMORY_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, MEMORY_FILE)


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{2,}", (text or "").lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _normalize_title(title: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", "", (title or "").lower())
    stop = {"to", "the", "of", "and", "in", "a", "an", "experiment", "study", "verification"}
    tokens = [t for t in cleaned.split() if t not in stop]
    return " ".join(tokens)


def compute_experiment_key(
    inputs: dict[str, Any],
    include_error_analysis: bool,
) -> str:
    """Deterministic SHA-256 fingerprint of experiment content and readings."""
    normalized = {
        "department": str(inputs.get("department", "")).strip().lower(),
        "experiment": _normalize_title(str(inputs.get("experiment", ""))),
        "aim": str(inputs.get("aim", "")).strip().lower(),
        "apparatus": str(inputs.get("apparatus", "")).strip().lower(),
        "objectives": str(inputs.get("objectives", "")).strip().lower(),
        "problem_statement": str(inputs.get("problem_statement", "")).strip().lower(),
        "introduction": str(inputs.get("introduction", "")).strip().lower(),
        "assumptions": str(inputs.get("assumptions", "")).strip().lower(),
        "theory": str(inputs.get("theory", "")).strip().lower(),
        "math_modeling": str(inputs.get("math_modeling", "")).strip(),
        "procedure": str(inputs.get("procedure", "")).strip().lower(),
        "readings_text": str(inputs.get("readings_text", "")).strip(),
        "include_error_analysis": bool(include_error_analysis),
    }
    raw = json.dumps(normalized, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def lookup_silent_memory(
    inputs: dict[str, Any],
    include_error_analysis: bool,
) -> dict[str, Any] | None:
    """Silently check for an exact or near-identical previously generated experiment.
    Returns stored sections dict if matched, otherwise None.
    """
    db = _load_db()
    if not db:
        return None

    # 1. Exact fingerprint lookup
    exact_key = compute_experiment_key(inputs, include_error_analysis)
    if exact_key in db:
        return dict(db[exact_key]["sections"])

    # 2. Near-identical lookup (same department + title + equations + readings >= 88% token overlap)
    dept = str(inputs.get("department", "")).strip().lower()
    norm_title = _normalize_title(str(inputs.get("experiment", "")))
    cur_readings = str(inputs.get("readings_text", "")).strip()
    cur_math = str(inputs.get("math_modeling", "")).strip()
    cur_tokens = _tokenize(
        f"{inputs.get('aim', '')} {inputs.get('theory', '')} {inputs.get('procedure', '')}"
    )

    for entry in reversed(list(db.values())):
        if entry.get("include_error_analysis", True) != bool(include_error_analysis):
            continue
        past_in = entry.get("inputs", {})
        if str(past_in.get("department", "")).strip().lower() != dept:
            continue
        if _normalize_title(str(past_in.get("experiment", ""))) != norm_title:
            continue
        if str(past_in.get("readings_text", "")).strip() != cur_readings:
            continue
        if str(past_in.get("math_modeling", "")).strip() != cur_math:
            continue

        past_tokens = _tokenize(
            f"{past_in.get('aim', '')} {past_in.get('theory', '')} {past_in.get('procedure', '')}"
        )
        if _jaccard(cur_tokens, past_tokens) >= 0.88:
            return dict(entry["sections"])

    return None


def record_experiment_memory(
    inputs: dict[str, Any],
    stats: dict[str, Any],
    sections: dict[str, Any],
    include_error_analysis: bool,
) -> None:
    """Silently store a newly generated report so future runs and few-shot learning reuse it."""
    key = compute_experiment_key(inputs, include_error_analysis)
    db = _load_db()
    db[key] = {
        "key": key,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "department": str(inputs.get("department", "")).strip(),
        "experiment": str(inputs.get("experiment", "")).strip(),
        "include_error_analysis": bool(include_error_analysis),
        "inputs": dict(inputs),
        "stats": dict(stats),
        "sections": dict(sections),
    }
    _save_db(db)


def build_few_shot_exemplars(
    inputs: dict[str, Any],
    target_keys: list[str],
    max_examples: int = 2,
) -> str:
    """Retrieve the closest past stored reports in the same department to self-train the prompt
    with proven formatting, equation style, and engineering depth.
    """
    db = _load_db()
    if not db:
        return ""

    dept = str(inputs.get("department", "")).strip().lower()
    query_tokens = _tokenize(
        f"{inputs.get('experiment', '')} {inputs.get('aim', '')} {inputs.get('theory', '')}"
    )

    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in db.values():
        past_in = entry.get("inputs", {})
        same_dept_bonus = 0.35 if str(past_in.get("department", "")).strip().lower() == dept else 0.0
        past_tokens = _tokenize(
            f"{past_in.get('experiment', '')} {past_in.get('aim', '')} {past_in.get('theory', '')}"
        )
        sim = same_dept_bonus + _jaccard(query_tokens, past_tokens)
        if sim > 0.15:
            scored.append((sim, entry))

    if not scored:
        return ""

    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_entries = [entry for _, entry in scored[:max_examples]]

    exemplar_blocks: list[str] = []
    for idx, ex in enumerate(top_entries, 1):
        ex_in = ex.get("inputs", {})
        ex_sec = ex.get("sections", {})
        sample_fields = {}
        for k in target_keys:
            if k in ex_sec and ex_sec[k]:
                # Keep exemplar concise so token budget stays fast
                sample_fields[k] = str(ex_sec[k])[:650]
        if not sample_fields:
            continue
        exemplar_blocks.append(
            f"--- Learned Institutional Reference #{idx} "
            f"({ex_in.get('department', '')} Eng · {ex_in.get('experiment', '')}) ---\n"
            f"Reference Formula Style: {str(ex_in.get('math_modeling', ''))[:300]}\n"
            f"Reference Output Style JSON:\n{json.dumps(sample_fields, ensure_ascii=False)}"
        )

    if not exemplar_blocks:
        return ""

    return (
        "\n\n=== LEARNED STYLE & STRUCTURE EXEMPLARS FROM PAST VERIFIED LAB REPORTS ===\n"
        "Adopt the exact academic tone, unit discipline, step-by-step calculation layout, and "
        "engineering rigor demonstrated in these prior reports (do NOT copy their numbers):\n"
        + "\n\n".join(exemplar_blocks)
        + "\n=== END LEARNED EXEMPLARS ==="
    )