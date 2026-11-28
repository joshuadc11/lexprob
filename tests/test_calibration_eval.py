"""Tests for held-out Brier score calibration evaluation (lexprob/calibration_eval.py)."""

from pathlib import Path

from lexprob.calibration_eval import evaluate_calibration, format_calibration_report
from lexprob.calibration_store import load_calibrations
from lexprob.domains.base import CaseRecord


def test_evaluate_calibration_validates_separable_corpus():
    records = []
    for i in range(12):
        records.append(
            CaseRecord(
                case_id=f"rev_{i}",
                citation=f"Rev Case {i}",
                domain="appellate",
                facts={"prejudice_strength": 0.9, "government_evidence_strength": 0.1},
                moves=["timely_objection"],
                rule_category="harmless_error_constitutional",
                outcome="reversed_remanded",
            )
        )
        records.append(
            CaseRecord(
                case_id=f"aff_{i}",
                citation=f"Aff Case {i}",
                domain="appellate",
                facts={"prejudice_strength": 0.1, "government_evidence_strength": 0.9},
                moves=[],
                rule_category="plain_error",
                outcome="affirmed_forfeited",
            )
        )

    rep = evaluate_calibration(records, "appellate", folds=5)
    assert rep.n_cases == 24
    assert rep.brier_score < rep.baseline_brier_score
    assert rep.brier_skill_score > 0.4
    assert rep.validated is True
    assert "Priest-Klein" in rep.selection_bias_note
    text = format_calibration_report(rep)
    assert "VALIDATED" in text


def test_evaluate_calibration_not_validated_for_small_n():
    records = [
        CaseRecord(
            case_id=f"c_{i}",
            citation=f"Case {i}",
            domain="appellate",
            facts={"prejudice_strength": 0.8 if i % 2 == 0 else 0.2},
            moves=[],
            rule_category="plain_error",
            outcome="reversed_remanded" if i % 2 == 0 else "affirmed_forfeited",
        )
        for i in range(6)
    ]
    rep = evaluate_calibration(records, "appellate", folds=3)
    assert rep.n_cases == 6
    assert rep.validated is False


def test_evaluate_calibration_on_seeded_cir11_records():
    cal_dir = Path(__file__).resolve().parent.parent / "calibrations"
    records = load_calibrations(cal_dir, "appellate", jurisdiction="us.fed.cir11")
    assert len(records) >= 10
    rep = evaluate_calibration(records, "appellate", folds=5)
    assert rep.n_cases == len(records)
    assert 0.0 <= rep.brier_score <= 1.0
    assert 0.0 <= rep.ece <= 1.0
