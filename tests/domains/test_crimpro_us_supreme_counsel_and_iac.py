"""Doctrinal & verification tests for Criminal Procedure: Counsel, Self-Representation & IAC."""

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
    / "crimpro"
    / "us_supreme"
    / "counsel_and_iac.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_counsel_and_iac_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    for sl in prog.sublemmas:
        assert sl.decider in {"judge", "panel"}
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_strickland_conjunctive_and_mccoy_and_scott_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Failing EITHER Strickland prong defeats IAC relief (zero compensatory leakage)
    for deficient, prejudice in ((False, True), (True, False)):
        sc = ScenarioDecl(
            name=f"Strickland def={deficient} prej={prejudice}",
            observations=[
                Observation(name="felony_charge", value=True),
                Observation(name="formal_adversarial_proceedings_initiated", value=True),
                Observation(name="critical_stage_proceeding", value=True),
                Observation(name="complete_denial_or_breakdown_of_counsel", value=False),
                Observation(name="counsel_conceded_guilt_over_objection", value=False),
                Observation(name="actual_conflict_adversely_affected_performance", value=False),
                Observation(name="deficient_performance", value=deficient),
                Observation(name="strickland_prejudice", value=prejudice),
            ],
            moves=["assert_strickland_iac_claim"],
        )
        assert _outcome_prob(prog, sc, "relief_granted_strickland_iac") == 0.0
        assert _outcome_prob(prog, sc, "relief_denied_conviction_affirmed") == 1.0

    # 2. McCoy explicit client objection overrides Strickland prejudice (structural reversal even when strickland_prejudice=False)
    mccoy = ScenarioDecl(
        name="McCoy Override",
        observations=[
            Observation(name="felony_charge", value=True),
            Observation(name="formal_adversarial_proceedings_initiated", value=True),
            Observation(name="critical_stage_proceeding", value=True),
            Observation(name="counsel_conceded_guilt_over_objection", value=True),
            Observation(name="strickland_prejudice", value=False),
        ],
        moves=["client_objects_to_guilt_concession", "assert_strickland_iac_claim"],
    )
    assert _outcome_prob(prog, mccoy, "structural_reversal_presumed_prejudice") == 1.0

    # 3. Scott v. Illinois: fine-only misdemeanor (no actual imprisonment) does not trigger Sixth Amendment appointed counsel
    scott = ScenarioDecl(
        name="Scott Fine-Only Misdemeanor",
        observations=[
            Observation(name="felony_charge", value=False),
            Observation(name="actual_imprisonment_imposed", value=False),
            Observation(name="first_appeal_as_of_right", value=False),
            Observation(name="indigent_defendant", value=True),
            Observation(name="complete_denial_or_breakdown_of_counsel", value=False),
            Observation(name="counsel_conceded_guilt_over_objection", value=False),
        ],
        moves=["deny_appointed_counsel"],
    )
    assert _outcome_prob(prog, scott, "relief_denied_conviction_affirmed") == 1.0
