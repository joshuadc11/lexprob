"""Doctrinal & verification tests for Fourth Amendment Warrants & Exclusionary Rule."""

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
    / "fourth_amendment_warrants.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_fourth_amendment_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    for sl in prog.sublemmas:
        assert sl.decider == "judge"
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_fourth_amendment_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Missing fourth_amendment_search always admits evidence (100%)
    no_search = ScenarioDecl(
        name="No Search",
        observations=[Observation(name="fourth_amendment_search", value=False)],
        moves=["file_motion_to_suppress"],
    )
    assert _outcome_prob(prog, no_search, "evidence_admitted") == 1.0

    # 2. Warrantless cell phone search incident to arrest is suppressed (Riley) when no exigency/auto/consent
    riley = ScenarioDecl(
        name="Riley Cell Phone",
        observations=[
            Observation(name="government_action", value=True),
            Observation(name="physical_intrusion_on_protected_area", value=True),
            Observation(name="information_gathering_purpose", value=True),
            Observation(name="lawful_custodial_arrest", value=True),
            Observation(name="within_wingspan", value=True),
            Observation(name="cell_phone_contents", value=True),
            Observation(name="readily_mobile_vehicle", value=False),
            Observation(name="exigent_circumstances", value=False),
        ],
        moves=["file_motion_to_suppress"],
    )
    assert _outcome_prob(prog, riley, "evidence_suppressed") == 1.0

    # 3. Leon good-faith exception saves evidence under a warrant lacking probable cause
    leon = ScenarioDecl(
        name="Leon Good Faith",
        observations=[
            Observation(name="fourth_amendment_search", value=True),
            Observation(name="probable_cause_present", value=False),
            Observation(name="exigent_circumstances", value=False),
            Observation(name="lawful_custodial_arrest", value=False),
            Observation(name="readily_mobile_vehicle", value=False),
            Observation(name="leon_good_faith", value=True),
        ],
        moves=["obtain_search_warrant", "invoke_leon_good_faith", "file_motion_to_suppress"],
    )
    assert _outcome_prob(prog, leon, "evidence_admitted") == 1.0
