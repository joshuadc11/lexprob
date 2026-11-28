"""Invariant and audit tests for domains/evidence/us_supreme/sorter_relevance_best_evidence.lex."""

from pathlib import Path

from lexprob.cli import main
from lexprob.engine import evaluate_scenario
from lexprob.parser import load_lex_file
from lexprob.verifier import verify_program

LEX_PATH = (
    Path(__file__).resolve().parents[2]
    / "domains"
    / "evidence"
    / "us_supreme"
    / "sorter_relevance_best_evidence.lex"
)


def test_sorter_check_and_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert main(["audit", str(LEX_PATH)]) == 0


def test_sorter_old_chief_best_evidence_and_rule_105_invariants():
    prog = load_lex_file(LEX_PATH)
    smap = prog.scenario_map()

    res_oc = evaluate_scenario(prog, smap["Old Chief Felony-Status Stipulation (Rule 403)"], seed=42)
    assert next(o for o in res_oc.outcomes if o.outcome == "excluded_rule_403_or_old_chief").mean == 1.0

    res_be = evaluate_scenario(
        prog, smap["Best Evidence Failure — Unexcused Copy With Authenticity Dispute (FRE 1002-1003)"], seed=42
    )
    assert next(o for o in res_be.outcomes if o.outcome == "excluded_foundation_or_best_evidence").mean == 1.0

    res_105 = evaluate_scenario(prog, smap["Limited-Purpose Evidence With Rule 105 Limiting Instruction"], seed=42)
    assert next(o for o in res_105.outcomes if o.outcome == "admitted_with_limiting_instruction").mean == 1.0
