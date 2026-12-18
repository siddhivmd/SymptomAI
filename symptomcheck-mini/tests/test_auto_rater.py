"""Tests for the benchmark auto-rater: it must not credit wrong diagnoses."""
import pytest

from eval.auto_rater_prompt import rate_diagnosis_position


class MockClient:
    """No API key: only exact name matches can be scored."""
    use_mock = True


class JudgeClient:
    """Live client stand-in whose LLM judge returns a fixed reply."""
    use_mock = False

    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, 0

    def generate_text(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return self.reply


def ddx(*names):
    return [{"diagnosis": n} for n in names]


@pytest.mark.parametrize("ground_truth, differential", [
    ("Anxiety-Related Chest Tightness / Panic Episode", ["Acute Myocardial Infarction (chest pain)"]),
    ("Common Cold (Viral Upper Respiratory Infection)", ["Viral Gastroenteritis"]),
    ("Dry Eye Syndrome", ["Irritable Bowel Syndrome"]),
    ("Tension-Type Headache", ["Migraine Headache"]),
    ("Acute Lumbar Muscle Strain", ["Kidney Stone", "Muscle Cramp"]),
    ("Plantar Fasciitis", [""]),
])
def test_word_overlap_is_not_a_match(ground_truth, differential):
    assert rate_diagnosis_position(MockClient(), ground_truth, ddx(*differential)) == -1


@pytest.mark.parametrize("ground_truth, differential, expected", [
    ("Plantar Fasciitis", ["Heel Spur", "plantar fasciitis"], 2),
    ("Acute Otitis Media", ["Otitis Media"], 1),                                   # modifier ignored
    ("Uncomplicated Urinary Tract Infection (Cystitis)", ["Pyelonephritis", "Cystitis"], 2),  # alternative in parentheses
    ("Anxiety-Related Chest Tightness / Panic Episode", ["GERD", "Costochondritis", "Panic Episode"], 3),  # alternative after '/'
    ("Benign Paroxysmal Positional Vertigo (BPPV)", ["BPPV"], 1),
])
def test_exact_name_matches_score_without_llm(ground_truth, differential, expected):
    judge = JudgeClient(reply="<position>-1</position>")
    assert rate_diagnosis_position(judge, ground_truth, ddx(*differential)) == expected
    assert judge.calls == 0


def test_only_top_five_count():
    differential = ddx("A", "B", "C", "D", "E", "Plantar Fasciitis")
    assert rate_diagnosis_position(MockClient(), "Plantar Fasciitis", differential) == -1


def test_empty_differential_is_a_miss_without_calling_judge():
    judge = JudgeClient(reply="<position>1</position>")
    assert rate_diagnosis_position(judge, "Plantar Fasciitis", []) == -1
    assert rate_diagnosis_position(judge, "Plantar Fasciitis", ddx("", "")) == -1
    assert judge.calls == 0


def test_synonyms_go_to_llm_judge():
    judge = JudgeClient(reply="<reasoning>GERD is acid reflux.</reasoning><position>2</position>")
    assert rate_diagnosis_position(judge, "Gastroesophageal Reflux Disease (GERD)", ddx("Gastritis", "Acid Reflux")) == 2
    assert judge.calls == 1


@pytest.mark.parametrize("judge", [
    JudgeClient(error=RuntimeError("rate limited")),
    JudgeClient(reply="I think it's number two"),       # no <position> tag
    JudgeClient(reply="<position>4</position>"),        # beyond the 2-item list
])
def test_judge_failure_returns_none_not_a_miss(judge):
    assert rate_diagnosis_position(judge, "Gastroesophageal Reflux Disease", ddx("Gastritis", "Acid Reflux")) is None
