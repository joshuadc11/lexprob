"""Invariant and audit tests for domains/evidence/us_supreme/propensity_character_habit.lex."""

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
    / "propensity_character_habit.lex"
)


def test_propensity_check_and_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert main(["audit", str(LEX_PATH)]) == 0


def test_propensity_mimic_michelson_and_habit_invariants():
    prog = load_lex_file(LEX_PATH)
    smap = prog.scenario_map()

    # Unnoticed criminal 404(b)(2) MIMIC fails strict conjunctive gate -> excluded_propensity_404
    res_no_notice = evaluate_scenario(prog, smap["FRE 404(b)(2) MIMIC Unnoticed Criminal Prior Act"], seed=42)
    assert next(o for o in res_no_notice.outcomes if o.outcome == "excluded_propensity_404").mean == 1.0

    # Adding 404(b)(3) notice unlocks admitted_mimic_404b
    res_with_notice = evaluate_scenario(
        prog,
        smap["FRE 404(b)(2) MIMIC Unnoticed Criminal Prior Act"],
        moves=["provide_404b3_reasonable_notice"],
        seed=42,
    )
    assert next(o for o in res_with_notice.outcomes if o.outcome == "admitted_mimic_404b").mean == 1.0

    # Michelson: specific instances on direct barred under FRE 405(a)
    res_mich = evaluate_scenario(prog, smap["Michelson Mercy Rule — Specific Instances Barred on Direct (FRE 405(a))"], seed=42)
    assert next(o for o in res_mich.outcomes if o.outcome == "excluded_improper_method_405").mean == 1.0

    # FRE 406 habit bypasses Rule 404 propensity ban
    res_habit = evaluate_scenario(prog, smap["FRE 406 Habit Bypasses Rule 404 Propensity Ban"], seed=42)
    assert next(o for o in res_habit.outcomes if o.outcome == "admitted_habit_406").mean == 1.0
