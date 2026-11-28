"""Doctrinal & verification tests for Criminal Procedure: Pretrial Detention, Charging, Speedy Trial & Brady."""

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
    / "pretrial_brady_speedy_trial.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_pretrial_brady_speedy_verifies_and_passes_strict_audit():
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


def test_brady_armstrong_youngblood_and_ruiz_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Failing ANY single Brady prong defeats relief (zero compensatory leakage)
    for fav, supp, mat in ((False, True, True), (True, False, True), (True, True, False)):
        sc = ScenarioDecl(
            name=f"Brady fav={fav} supp={supp} mat={mat}",
            observations=[
                Observation(name="evidence_favorable", value=fav),
                Observation(name="evidence_suppressed", value=supp),
                Observation(name="brady_material", value=mat),
                Observation(name="lost_evidence_only_potentially_useful", value=False),
                Observation(name="guilty_plea_impeachment_only", value=False),
            ],
            moves=["assert_brady_or_youngblood_claim"],
        )
        assert _outcome_prob(prog, sc, "new_trial_brady_relief") == 0.0

    # 2. All 3 Brady prongs satisfied -> 100% new_trial_brady_relief
    brady_win = ScenarioDecl(
        name="Brady All Three Prongs",
        observations=[
            Observation(name="evidence_favorable", value=True),
            Observation(name="evidence_suppressed", value=True),
            Observation(name="brady_material", value=True),
            Observation(name="lost_evidence_only_potentially_useful", value=False),
            Observation(name="guilty_plea_impeachment_only", value=False),
        ],
        moves=["assert_brady_or_youngblood_claim"],
    )
    assert _outcome_prob(prog, brady_win, "new_trial_brady_relief") == 1.0

    # 3. Ruiz bars pre-plea impeachment Brady claim even if all 3 prongs would otherwise hold
    ruiz = ScenarioDecl(
        name="Ruiz Pre-Plea Impeachment",
        observations=[
            Observation(name="evidence_favorable", value=True),
            Observation(name="evidence_suppressed", value=True),
            Observation(name="brady_material", value=True),
            Observation(name="lost_evidence_only_potentially_useful", value=False),
            Observation(name="guilty_plea_impeachment_only", value=True),
        ],
        moves=["assert_brady_or_youngblood_claim"],
    )
    assert _outcome_prob(prog, ruiz, "pretrial_motion_denied") == 1.0

    # 4. Armstrong requires BOTH discriminatory effect AND purpose
    armstrong_half = ScenarioDecl(
        name="Armstrong Missing Purpose",
        observations=[
            Observation(name="armstrong_discriminatory_effect", value=True),
            Observation(name="armstrong_discriminatory_purpose", value=False),
        ],
        moves=["move_dismiss_selective_prosecution"],
    )
    assert _outcome_prob(prog, armstrong_half, "dismissal_with_prejudice") == 0.0
