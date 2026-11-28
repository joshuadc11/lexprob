"""Doctrinal & verification tests for Criminal Procedure: Guilty Pleas, Juries & Double Jeopardy."""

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
    / "resolution_pleas_juries_double_jeopardy.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_resolution_verifies_and_passes_strict_audit():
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


def test_double_jeopardy_gamble_class_and_pena_rodriguez_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Blockburger same offense + same sovereign bars retrial (100%)
    dj_bar = ScenarioDecl(
        name="Same Sovereign Blockburger Bar",
        observations=[
            Observation(name="jeopardy_attached", value=True),
            Observation(name="same_sovereign", value=True),
            Observation(name="each_offense_requires_distinct_element", value=False),
        ],
        moves=["raise_double_jeopardy_bar"],
    )
    assert _outcome_prob(prog, dj_bar, "double_jeopardy_retrial_barred") == 1.0

    # 2. Gamble dual sovereignty permits successive prosecution by a different sovereign (100%)
    gamble = ScenarioDecl(
        name="Dual Sovereignty",
        observations=[
            Observation(name="jeopardy_attached", value=True),
            Observation(name="same_sovereign", value=False),
            Observation(name="each_offense_requires_distinct_element", value=False),
        ],
        moves=["raise_double_jeopardy_bar"],
    )
    assert _outcome_prob(prog, gamble, "judgment_or_prosecution_permitted") == 1.0

    # 3. Class v. United States: facial constitutional challenge survives a valid guilty plea
    class_sc = ScenarioDecl(
        name="Class Facial Challenge",
        observations=[
            Observation(name="facial_constitutional_challenge_to_statute", value=True),
            Observation(name="boykin_plea_knowing_voluntary", value=True),
        ],
        moves=["enter_guilty_plea", "challenge_guilty_plea_or_breach"],
    )
    assert _outcome_prob(prog, class_sc, "facial_challenge_preserved") == 1.0

    # 4. Pena-Rodriguez pierces Rule 606(b) on clear juror racial animus
    pena = ScenarioDecl(
        name="Pena-Rodriguez",
        observations=[Observation(name="juror_clear_racial_animus_statement", value=True)],
        moves=["raise_jury_or_batson_challenge"],
    )
    assert _outcome_prob(prog, pena, "verdict_or_strike_invalidated") == 1.0
