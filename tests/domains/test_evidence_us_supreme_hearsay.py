"""Doctrinal & verification tests for Federal Hearsay & Sixth Amendment Confrontation Clause."""

from __future__ import annotations

from pathlib import Path

from lexprob.ast_nodes import Observation, ScenarioDecl
from lexprob.cli import main as cli_main
from lexprob.engine import evaluate_scenario
from lexprob.parser import load_lex_file
from lexprob.verifier import verify_program

LEX_PATH = (
    Path(__file__).resolve().parents[2]
    / "domains"
    / "evidence"
    / "us_supreme"
    / "hearsay.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_hearsay_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    assert prog.rule_map()["confrontation_clause_bar"].jurisdiction == "us.const"
    for sl in prog.sublemmas:
        assert sl.decider == "judge"
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_crawford_overrides_excited_utterance_and_fre_exceptions():
    prog = load_lex_file(LEX_PATH)

    # 1. Crawford strictly bars testimonial hearsay against a criminal defendant even when excited_utterance_803_2 = true
    crawford = ScenarioDecl(
        name="Crawford Override",
        observations=[
            Observation(name="criminal_prosecution", value=True),
            Observation(name="out_of_court_statement", value=True),
            Observation(name="offered_for_truth", value=True),
            Observation(name="rule_801d_exclusion", value=False),
            Observation(name="declarant_testifies_at_trial", value=False),
            Observation(name="prior_opportunity_to_cross_examine", value=False),
            Observation(name="statement_is_testimonial", value=True),
            Observation(name="excited_utterance_803_2", value=True),
        ],
        moves=["object_hearsay", "raise_confrontation_clause"],
    )
    assert _outcome_prob(prog, crawford, "excluded_confrontation_clause") == 1.0

    # 2. Same excited utterance in a civil case (or non-testimonial) is admitted under Rule 803(2)
    civil_803 = ScenarioDecl(
        name="Civil Excited Utterance",
        observations=[
            Observation(name="criminal_prosecution", value=False),
            Observation(name="out_of_court_statement", value=True),
            Observation(name="offered_for_truth", value=True),
            Observation(name="rule_801d_exclusion", value=False),
            Observation(name="excited_utterance_803_2", value=True),
        ],
        moves=["object_hearsay"],
    )
    assert _outcome_prob(prog, civil_803, "admitted_exception") == 1.0
