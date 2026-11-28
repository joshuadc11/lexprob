"""Doctrinal & verification tests for Delaware Corporate Fiduciary Duties."""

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
    / "corporate"
    / "us_de_supreme"
    / "fiduciary_duties.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_delaware_fiduciary_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.de.supreme"
    assert prog.domain.law_type == "state"
    for sl in prog.sublemmas:
        assert sl.decider == "judge"
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_delaware_fiduciary_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. MFW dual cleansing restores Business Judgment Rule even for a conflicted controller
    mfw = ScenarioDecl(
        name="MFW Dual Cleansing",
        observations=[
            Observation(name="conflicted_controller", value=True),
            Observation(name="fair_dealing", value=False),
            Observation(name="fair_price", value=False),
        ],
        moves=[
            "condition_ab_initio_on_mfw",
            "empower_special_committee",
            "obtain_informed_minority_vote",
            "challenge_conflicted_transaction",
        ],
    )
    assert _outcome_prob(prog, mfw, "business_judgment_protected") == 1.0

    # 2. Entire Fairness is strictly conjunctive: fair price without fair dealing still breaches
    unfair_process = ScenarioDecl(
        name="Fair Price Without Fair Dealing",
        observations=[
            Observation(name="conflicted_controller", value=True),
            Observation(name="fair_dealing", value=False),
            Observation(name="fair_price", value=True),
        ],
        moves=["challenge_conflicted_transaction"],
    )
    assert _outcome_prob(prog, unfair_process, "fiduciary_breach_liability") == 1.0

    # 3. Corwin cleansing dismisses non-controller transaction approved by informed minority vote
    corwin = ScenarioDecl(
        name="Corwin Cleansed",
        observations=[Observation(name="conflicted_controller", value=False)],
        moves=["obtain_informed_minority_vote", "challenge_conflicted_transaction"],
    )
    assert _outcome_prob(prog, corwin, "dismissed_corwin_cleansed") == 1.0
