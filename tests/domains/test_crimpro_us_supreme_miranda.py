"""Doctrinal & verification tests for Miranda & Custodial Interrogations."""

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
    / "miranda_and_interrogations.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_miranda_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    for sl in prog.sublemmas:
        assert sl.decider == "judge"
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_miranda_conjunctive_trigger_mincey_edwards_and_patane_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Due Process involuntariness (Mincey/Connelly) bars ALL uses including impeachment (100%)
    mincey = ScenarioDecl(
        name="Mincey Involuntary Impeachment",
        observations=[
            Observation(name="coercive_police_activity", value=True),
            Observation(name="due_process_involuntary", value=True),
            Observation(name="offered_for_impeachment_only", value=True),
        ],
        moves=["file_confession_suppression_motion"],
    )
    assert _outcome_prob(prog, mincey, "barred_all_uses_involuntary") == 1.0

    # 2. Miranda requires BOTH custody AND interrogation: missing either -> admitted
    for custody, interrog in ((False, True), (True, False)):
        sc = ScenarioDecl(
            name=f"Miranda custody={custody} interrog={interrog}",
            observations=[
                Observation(name="coercive_police_activity", value=False),
                Observation(name="miranda_custody", value=custody),
                Observation(name="miranda_interrogation", value=interrog),
                Observation(name="miranda_warnings_given", value=False),
            ],
            moves=["file_confession_suppression_motion"],
        )
        assert _outcome_prob(prog, sc, "admitted_statement") == 1.0

    # 3. Edwards bar suppresses case-in-chief unless 14-day Shatzer break occurs
    edwards = ScenarioDecl(
        name="Edwards Violation",
        observations=[
            Observation(name="coercive_police_activity", value=False),
            Observation(name="miranda_custody", value=True),
            Observation(name="miranda_interrogation", value=True),
            Observation(name="miranda_warnings_given", value=True),
            Observation(name="valid_miranda_waiver", value=True),
            Observation(name="unambiguous_counsel_invoked", value=True),
            Observation(name="suspect_reinitiated_communication", value=False),
            Observation(name="fourteen_day_break_in_custody", value=False),
            Observation(name="immediate_public_safety_threat", value=False),
            Observation(name="offered_for_impeachment_only", value=False),
            Observation(name="derivative_physical_evidence_only", value=False),
        ],
        moves=["invoke_right_to_counsel", "file_confession_suppression_motion"],
    )
    assert _outcome_prob(prog, edwards, "suppressed_case_in_chief_only") == 1.0

    # 4. Patane admits nontestimonial physical fruits of a voluntary unwarned statement
    patane = ScenarioDecl(
        name="Patane Physical Fruits",
        observations=[
            Observation(name="coercive_police_activity", value=False),
            Observation(name="miranda_custody", value=True),
            Observation(name="miranda_interrogation", value=True),
            Observation(name="miranda_warnings_given", value=False),
            Observation(name="immediate_public_safety_threat", value=False),
            Observation(name="derivative_physical_evidence_only", value=True),
        ],
        moves=["file_confession_suppression_motion"],
    )
    assert _outcome_prob(prog, patane, "admitted_physical_fruits") == 1.0
