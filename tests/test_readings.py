"""Tests for competing legal readings comparator (lexprob.readings)."""

from pathlib import Path

from lexprob.parser import load_lex_file
from lexprob.readings import compare_readings, format_reading_comparison


DOMAINS_DIR = Path(__file__).resolve().parent.parent / "domains"


def test_compare_readings_end_to_end_civpro_12b6():
    """Plaintiff vs. Defendant readings on domains/civpro_12b6.lex agree on plausibility, diverge on Rule 9(b)."""
    prog = load_lex_file(DOMAINS_DIR / "civpro_12b6.lex")

    plaintiff_reading = {
        "requires_particularity": False,
        "plausible_entitlement": True,
        "particular_circumstances": False,
    }
    defendant_reading = {
        "requires_particularity": True,
        "plausible_entitlement": True,
        "particular_circumstances": False,
    }

    comp = compare_readings(
        prog,
        plaintiff_reading,
        defendant_reading,
        name_a="Plaintiff (Ordinary Claim)",
        name_b="Defendant (Rule 9(b) Fraud)",
        moves=["file_motion_to_dismiss"],
        target_outcome="sufficiently_pleaded",
        n_epistemic=20,
        n_aleatoric=100,
        seed=42,
    )

    assert comp.domain_name == "CivilPleading"
    assert comp.target_outcome == "sufficiently_pleaded"

    # Outcome diffs: Plaintiff -> 100% sufficiently_pleaded, Defendant -> 0% sufficiently_pleaded (100% Rule 9(b))
    out_map = {o.outcome: o for o in comp.outcome_diffs}
    assert out_map["sufficiently_pleaded"].prob_a == 1.0
    assert out_map["sufficiently_pleaded"].prob_b == 0.0
    assert out_map["sufficiently_pleaded"].delta == -1.0
    assert out_map["insufficient_under_rule_9b"].prob_b == 1.0

    # Shared sublemma agreements include plausible_entitlement
    agree_names = {a.name for a in comp.agreements}
    assert "plausible_entitlement" in agree_names

    # Decisive premise is requires_particularity with -1.0 delta
    assert comp.decisive_premise == "requires_particularity"
    assert len(comp.premise_attributions) == 1
    assert comp.premise_attributions[0].delta == -1.0
    assert "plausible_entitlement" in comp.summary
    assert "requires_particularity" in comp.summary

    d = comp.to_dict()
    assert d["decisive_premise"] == "requires_particularity"
    text = format_reading_comparison(comp)
    assert "Competing Readings:" in text
    assert "requires_particularity" in text


def test_compare_readings_identical_has_zero_divergence():
    prog = load_lex_file(DOMAINS_DIR / "civpro_12b6.lex")
    reading = {"requires_particularity": True}
    comp = compare_readings(
        prog,
        reading,
        reading,
        moves=["file_motion_to_dismiss"],
        n_epistemic=15,
        n_aleatoric=80,
        seed=7,
    )
    assert comp.decisive_premise is None
    assert comp.premise_attributions == []
    for o in comp.outcome_diffs:
        assert o.delta == 0.0
