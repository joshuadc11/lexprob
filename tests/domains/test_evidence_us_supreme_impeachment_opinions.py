"""Invariant and audit tests for domains/evidence/us_supreme/impeachment_and_opinions.lex."""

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
    / "impeachment_and_opinions.lex"
)


def test_impeachment_opinions_check_and_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert main(["audit", str(LEX_PATH)]) == 0


def test_smith_confrontation_608b_and_abel_invariants():
    prog = load_lex_file(LEX_PATH)
    smap = prog.scenario_map()

    # Smith v. Arizona Sixth Amendment overrides FRE 702/703 even when Daubert passes
    res_smith = evaluate_scenario(
        prog, smap["Smith v. Arizona Surrogate Expert Confrontation Bar (Sixth Amendment)"], seed=42
    )
    assert next(o for o in res_smith.outcomes if o.outcome == "excluded_smith_confrontation").mean == 1.0

    # FRE 608(b) strictly bars extrinsic evidence of untruthfulness
    res_608b = evaluate_scenario(
        prog, smap["FRE 608(b) Extrinsic Evidence Strictly Barred (Take the Answer)"], seed=42
    )
    assert next(o for o in res_608b.outcomes if o.outcome == "excluded_608b_no_extrinsic").mean == 1.0

    # United States v. Abel permits extrinsic evidence for bias
    res_abel = evaluate_scenario(
        prog, smap["United States v. Abel — Extrinsic Evidence Permitted for Witness Bias"], seed=42
    )
    assert next(o for o in res_abel.outcomes if o.outcome == "admitted_impeachment_or_rehab").mean == 1.0
