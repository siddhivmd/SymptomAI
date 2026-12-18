import json
import re
from typing import List, Dict, Any, Optional

AUTO_RATER_PROMPT = """You are an expert clinical evaluator acting as an LLM-as-judge.

TASK:
Compare a Ground-Truth Diagnosis against a 5-item Differential Diagnosis list provided by an AI symptom checker.
Determine the 1-indexed rank position (1, 2, 3, 4, or 5) of the Ground-Truth Diagnosis in the list.
If the Ground-Truth Diagnosis is absent from the 5-item list, return position -1.

CLINICAL MATCHING RULES:
1. Evaluate using clinical judgment: treat medical synonyms and common abbreviations as equivalent, but NOT different conditions that merely share a body region or symptom (e.g., "UTI" matches "Uncomplicated Urinary Tract Infection" or "Cystitis"; "GERD" matches "Gastroesophageal Reflux Disease" or "Acid Reflux"; "Migraine" matches "Migraine with Aura"; "Lumbar Strain" matches "Acute Lumbar Muscle Strain"; "Panic Attack" does NOT match "Myocardial Infarction"; "Tension Headache" does NOT match "Migraine").
2. Ignore minor wording variations, severity modifiers (e.g. mild/severe), or status prefixes (e.g. acute/chronic/primary).
3. If a matching condition appears multiple times, use its highest (1-indexed) position.

OUTPUT FORMAT:
Respond strictly in XML format with no additional commentary outside the XML tags:
<reasoning>
Brief clinical explanation (1-2 short sentences, under 30 words) of whether and where the ground-truth diagnosis matches an item in the differential list.
</reasoning>
<position>N</position>

Where N is 1, 2, 3, 4, 5, or -1.
"""

AUTO_RATER_SYSTEM_PROMPT = AUTO_RATER_PROMPT

# Modifiers that don't change which condition is meant ("Acute Appendicitis" == "Appendicitis").
_MODIFIERS = {"acute", "chronic", "mild", "moderate", "severe", "primary", "secondary", "uncomplicated", "grade", "i", "ii", "iii"}


def _name_variants(name: str) -> set:
    """Normalized names for a diagnosis: the full name plus any alternatives in parentheses or after '/'.

    "Uncomplicated Urinary Tract Infection (Cystitis)" -> {"urinary tract infection cystitis", "urinary tract infection", "cystitis"}
    """
    def norm(text: str) -> str:
        words = re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()
        return " ".join(w for w in words if w not in _MODIFIERS)

    parts = [name] + re.findall(r"\(([^)]*)\)", name)
    parts += re.sub(r"\([^)]*\)", " ", name).split("/")
    return {v for v in (norm(p) for p in parts) if v}


def _diagnosis_name(item: Dict[str, Any]) -> str:
    return (item.get("diagnosis") or item.get("condition_name") or "").strip()


def rate_diagnosis_position(llm_client: Any, ground_truth_dx: str, differential: List[Dict[str, Any]], model: Optional[str] = None) -> Optional[int]:
    """
    Returns the 1-indexed position (1-5) of ground_truth_dx in the differential, -1 if absent,
    or None if it could not be judged (LLM judge unavailable or failed) so the run can be retried.

    Only exact matches of a normalized name or listed alternative are scored without the LLM.
    Anything looser (synonyms, abbreviations) goes to the LLM judge, because word overlap
    produces false positives (e.g. "Panic Episode" vs "Myocardial Infarction (chest pain)").
    """
    top5 = [d for d in differential[:5] if isinstance(d, dict)]
    if not any(_diagnosis_name(d) for d in top5):
        return -1  # no usable differential: a miss, not a judging failure

    gt_variants = _name_variants(ground_truth_dx)
    for idx, item in enumerate(top5, start=1):
        name = _diagnosis_name(item)
        if name and gt_variants & _name_variants(name):
            return idx

    if getattr(llm_client, "use_mock", True):
        return -1  # mock mode has no judge; non-exact matches count as misses

    listing = "\n".join(f"{i}. {_diagnosis_name(d) or '(empty)'}" for i, d in enumerate(top5, start=1))
    prompt = f"""Ground Truth Diagnosis: {ground_truth_dx}

Proposed Differential Diagnosis List:
{listing}

Compare the ground-truth diagnosis against the differential list using clinical judgment and return XML format:
<reasoning>...</reasoning>
<position>N</position>"""
    try:
        raw_response = llm_client.generate_text(
            prompt=prompt,
            system_instruction=AUTO_RATER_PROMPT,
            model=model,
            max_tokens=200,
        )
    except Exception:
        return None
    match = re.search(r"<position>\s*(-?\d+)\s*</position>", raw_response or "")
    if match and int(match.group(1)) in (1, 2, 3, 4, 5, -1):
        pos = int(match.group(1))
        return pos if pos == -1 or pos <= len(top5) else None
    return None
