"""Deterministic red-flag detection for patient messages.

Runs on every /chat request independently of the LLM, so an emergency warning never depends on
what the model decides to say. It errs on the side of warning: a false alarm costs a banner,
a miss could cost much more. The arm prompts are untouched, so benchmark results are unaffected.
"""
import re
from typing import List, Optional, Sequence

from pydantic import BaseModel

# A match is ignored when one of these appears shortly before it ("no chest pain", "I don't have a fever").
_NEGATION = re.compile(r"\b(no|not|without|never|denies|deny|don't|do not|didn't|did not|isn't|haven't|hasn't)\b[^.!?;]{0,25}$")


class RedFlag(BaseModel):
    id: str
    label: str


def _find(pattern: str, text: str) -> bool:
    """True if pattern occurs in text at least once without a negation just before it."""
    for m in re.finditer(pattern, text):
        if not _NEGATION.search(text[max(0, m.start() - 40):m.start()]):
            return True
    return False


_CHEST = r"\bchest\b[^.!?]{0,30}\b(pain|pressure|tightness|tight|heaviness|squeez\w*|crush\w*|hurts?)\b|\b(crushing|squeezing)\b[^.!?]{0,20}\bchest\b"
_CARDIAC_COMPANION = r"\b(left arm|arm|jaw|shoulder|sweat\w*|clammy|short(ness)? of breath|breathless|can'?t breathe|faint\w*)\b"

_RULES: Sequence[tuple] = (
    ("heart", "Possible heart attack warning signs (chest pain with arm, jaw, sweating or breathlessness)",
     lambda t: _find(r"\bcrushing\b[^.!?]{0,20}\bchest\b|\bchest\b[^.!?]{0,20}\bcrushing\b", t)
     or (_find(_CHEST, t) and _find(_CARDIAC_COMPANION, t))),
    ("breathing", "Severe difficulty breathing",
     lambda t: _find(r"\b(can'?t|cannot|can not|unable to|struggling to|hard to) (breathe|catch my breath)\b"
                     r"|\bsevere (shortness of breath|breathlessness)\b|\bchoking\b|\blips? (are |is )?(turning )?blue\b|\bgasping\b", t)),
    ("stroke", "Possible stroke signs (face drooping, slurred speech, one-sided weakness)",
     lambda t: _find(r"\bface\b[^.!?]{0,15}\bdroop\w*|\bdroop\w*\b[^.!?]{0,15}\bface\b|\bslurr\w* (speech|words)\b"
                     r"|\b(can'?t|cannot|unable to) (speak|talk|lift my arm)\b"
                     r"|\b(sudden )?(weakness|numbness|numb|weak|paralys\w*)\b[^.!?]{0,25}\bone side\b|\bone side of my (body|face)\b", t)),
    ("headache", "Sudden, severe headache",
     lambda t: _find(r"\bworst headache\b|\bthunderclap\b|\bsudden(ly)?\b[^.!?]{0,15}\b(severe|excruciating|explosive)\b[^.!?]{0,15}\bheadache\b", t)),
    ("bleeding", "Heavy bleeding or bleeding from the gut or lungs",
     lambda t: _find(r"\b(vomit\w*|throw\w* up|cough\w*( up)?)\b[^.!?]{0,15}\bblood\b|\bblood\b[^.!?]{0,10}\b(in|when)\b[^.!?]{0,10}\b(vomit|cough)\w*"
                     r"|\bbleeding\b[^.!?]{0,20}\b(won'?t stop|will not stop|heavily|a lot|badly)\b|\b(black|tarry)\b[^.!?]{0,10}\b(stool|poop)s?\b", t)),
    ("consciousness", "Fainting, seizure or loss of consciousness",
     lambda t: _find(r"\b(passed out|fainted|blacked out|unconscious|unresponsive|seizure|convulsi\w*)\b", t)),
    ("allergy", "Possible severe allergic reaction (throat or tongue swelling)",
     lambda t: _find(r"\b(throat|tongue|lips?)\b[^.!?]{0,15}\b(swell\w*|swollen|closing)\b|\banaphyla\w*", t)),
    ("meningitis", "Fever with stiff neck",
     lambda t: _find(r"\bstiff neck\b|\bneck\b[^.!?]{0,10}\bstiff\b", t) and _find(r"\bfever\w*|\bhigh temperature\b", t)),
    ("poisoning", "Possible overdose or poisoning",
     lambda t: _find(r"\boverdos\w*|\b(swallowed|drank|ingested)\b[^.!?]{0,20}\b(poison|bleach|pills|chemical\w*)\b", t)),
    ("self_harm", "Thoughts of suicide or self-harm",
     lambda t: _find(r"\bsuicid\w*|\bkill(ing)? myself\b|\bend (my life|it all)\b|\bwant to die\b|\bself[- ]?harm\w*|\bhurt(ing)? myself\b", t)),
)


def detect_red_flags(patient_texts: Sequence[str]) -> List[RedFlag]:
    """Red flags found in the patient's messages, in a fixed order, each at most once."""
    text = " . ".join(t.lower().replace("\u2019", "'") for t in patient_texts)
    return [RedFlag(id=rid, label=label) for rid, label, check in _RULES if check(text)]
