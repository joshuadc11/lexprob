"""Tests for the circuit-split and forum-shopping analyzer (lexprob.diff)."""

from pathlib import Path

from lexprob.diff import diff_programs, format_diff_text
from lexprob.parser import load_lex_file, parse_lex


EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_diff_scotus_base_vs_eleventh_circuit_sapuppo():
    """Comparing SCOTUS base vs. 11th Cir. Sapuppo shows the massive reversal-to-waived shift."""
    base = load_lex_file(EXAMPLES_DIR / "compiled_appellate.lex")
    cir11 = load_lex_file(EXAMPLES_DIR / "eleventh_circuit_appellate.lex")

    diff = diff_programs(
        base,
        cir11,
        scenario_name="Eleventh Circuit Perfunctory Abandonment (Sapuppo)",
        n_epistemic=30,
        n_aleatoric=150,
        seed=42,
    )

    assert diff.domain_a == "AppellateReview"
    assert diff.domain_b == "EleventhCircuitAppellate"
    assert diff.jurisdiction_b == "us.fed.cir11"

    # Structural diff identifies Sapuppo move & rule with pinpoint citations
    b_move_names = [m.name for m in diff.only_in_b["moves"]]
    b_rule_names = [r.name for r in diff.only_in_b["rules"]]
    assert "abandon_by_perfunctory_mention" in b_move_names
    assert "eleventh_circuit_perfunctory_abandonment" in b_rule_names
    sapuppo_rule = next(
        r for r in diff.only_in_b["rules"] if r.name == "eleventh_circuit_perfunctory_abandonment"
    )
    assert any("Sapuppo" in c for c in sapuppo_rule.cites)

    # Probabilistic outcome diff shows massive shift from reversed_remanded/harmless -> affirmed_waived
    out_map = {o.outcome: o for o in diff.outcome_diffs}
    assert out_map["affirmed_waived"].prob_a == 0.0
    assert out_map["affirmed_waived"].prob_b == 1.0
    assert out_map["affirmed_waived"].delta == 1.0
    assert out_map["reversed_remanded"].prob_a > 0.30
    assert out_map["reversed_remanded"].prob_b == 0.0
    assert out_map["reversed_remanded"].delta < -0.30

    # Serialization & CLI text formatting
    d = diff.to_dict()
    assert d["domain_b"] == "EleventhCircuitAppellate"
    assert len(d["outcome_diffs"]) >= 4
    assert isinstance(d["sublemma_diffs"], list)

    text = format_diff_text(diff)
    assert "Jurisdiction Diff:" in text
    assert "eleventh_circuit_perfunctory_abandonment" in text
    assert "Sapuppo" in text


def test_diff_shared_sublemma_pass_rate_delta():
    """Shared sublemmas calibrated differently across circuits appear in sublemma_diffs."""
    src_a = """
    domain CircuitA {
      jurisdiction: "us.fed.cir9"
      outcomes: [reversed, affirmed]
      default_outcome: affirmed
    }
    sublemma error_is_plain { prob: 0.75 n_cases: 500 cite: ["9th Cir."] }
    rule r { when: error_is_plain yields: reversed cite: ["Olano"] }
    """
    src_b = """
    domain CircuitB {
      jurisdiction: "us.fed.cir11"
      outcomes: [reversed, affirmed]
      default_outcome: affirmed
    }
    sublemma error_is_plain { prob: 0.25 n_cases: 500 cite: ["11th Cir."] }
    rule r { when: error_is_plain yields: reversed cite: ["Olano"] }
    """
    diff = diff_programs(parse_lex(src_a), parse_lex(src_b), n_epistemic=20, n_aleatoric=200, seed=42)
    assert len(diff.sublemma_diffs) == 1
    sl_diff = diff.sublemma_diffs[0]
    assert sl_diff.name == "error_is_plain"
    assert sl_diff.pass_rate_a > 0.65
    assert sl_diff.pass_rate_b < 0.35
    assert sl_diff.delta < -0.35
    assert "Shared Sublemma Pass-Rate Diff" in format_diff_text(diff)


def test_diff_identical_programs_produces_zero_delta():
    """Common Random Numbers guarantee exact 0.0 delta when comparing a program to itself."""
    base = load_lex_file(EXAMPLES_DIR / "compiled_appellate.lex")
    diff = diff_programs(
        base,
        base,
        scenario=base.scenarios[0],
        n_epistemic=20,
        n_aleatoric=100,
        seed=7,
    )

    assert all(len(v) == 0 for v in diff.only_in_a.values())
    assert all(len(v) == 0 for v in diff.only_in_b.values())
    for o in diff.outcome_diffs:
        assert o.delta == 0.0
    for s in diff.sublemma_diffs:
        assert s.delta == 0.0
