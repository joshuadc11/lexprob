"""Invariant and audit tests for domains/evidence/us_supreme/privileges_and_policy_exclusions.lex."""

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
    / "privileges_and_policy_exclusions.lex"
)


def test_privileges_policy_check_and_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert main(["audit", str(LEX_PATH)]) == 0


def test_zolin_fre409_jaffee_and_trammel_invariants():
    prog = load_lex_file(LEX_PATH)
    smap = prog.scenario_map()

    # Zolin crime-fraud pierces attorney-client privilege -> admitted
    res_zolin = evaluate_scenario(
        prog, smap["Attorney-Client Privilege Pierced by Zolin Crime-Fraud Exception"], seed=42
    )
    assert next(o for o in res_zolin.outcomes if o.outcome == "admitted_exception_or_waived").mean == 1.0

    # Without crime-fraud, Upjohn attorney-client privilege excludes -> excluded_privileged
    res_upjohn = evaluate_scenario(
        prog,
        smap["Attorney-Client Privilege Pierced by Zolin Crime-Fraud Exception"],
        observations={"crime_fraud_future_wrongdoing_zolin": False},
        seed=42,
    )
    assert next(o for o in res_upjohn.outcomes if o.outcome == "excluded_privileged").mean == 1.0

    # FRE 409 accompanying statement of fault is NOT excluded
    res_409_fault = evaluate_scenario(
        prog, smap["FRE 409 — Accompanying Statement of Fault Is NOT Excluded"], seed=42
    )
    assert next(o for o in res_409_fault.outcomes if o.outcome == "admitted_exception_or_waived").mean == 1.0

    # FRE 409 bare offer to pay medical expenses IS excluded
    res_409_pay = evaluate_scenario(
        prog,
        smap["FRE 409 — Accompanying Statement of Fault Is NOT Excluded"],
        observations={"policy_409_accompanying_statement_of_fault": False},
        seed=42,
    )
    assert next(o for o in res_409_pay.outcomes if o.outcome == "excluded_policy_407_to_412").mean == 1.0

    # Jaffee psychotherapist-patient privilege excludes
    res_jaffee = evaluate_scenario(
        prog, smap["Jaffee v. Redmond Psychotherapist-Patient Privilege (FRE 501)"], seed=42
    )
    assert next(o for o in res_jaffee.outcomes if o.outcome == "excluded_privileged").mean == 1.0
