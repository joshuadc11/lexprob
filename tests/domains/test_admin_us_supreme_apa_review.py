"""Doctrinal & verification tests for APA § 706(2)(A), Loper Bright, Major Questions & State Farm."""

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
    / "admin"
    / "us_supreme"
    / "apa_review.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_apa_review_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    for sl in prog.sublemmas:
        assert sl.decider == "panel"
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_apa_review_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Major Questions Doctrine vacates agency rule without clear congressional authorization
    mqd = ScenarioDecl(
        name="Major Questions Vacatur",
        observations=[
            Observation(name="article_iii_standing", value=True),
            Observation(name="final_agency_action", value=True),
            Observation(name="major_question_triggered", value=True),
            Observation(name="clear_congressional_authorization", value=False),
            Observation(name="best_reading_supports_agency", value=True),
            Observation(name="state_farm_reasoned_explanation", value=True),
        ],
        moves=["exhaust_administrative_remedies", "petition_for_apa_review", "invoke_major_questions_doctrine"],
    )
    assert _outcome_prob(prog, mqd, "vacated_major_questions") == 1.0

    # 2. Missing Article III standing dismisses regardless of merits
    no_standing = ScenarioDecl(
        name="No Standing",
        observations=[
            Observation(name="article_iii_standing", value=False),
            Observation(name="final_agency_action", value=True),
            Observation(name="major_question_triggered", value=True),
            Observation(name="clear_congressional_authorization", value=False),
        ],
        moves=["petition_for_apa_review", "invoke_major_questions_doctrine"],
    )
    assert _outcome_prob(prog, no_standing, "dismissed_nonjusticiable") == 1.0

    # 3. Post-Loper Bright vacatur when best reading does not support agency
    loper = ScenarioDecl(
        name="Loper Bright Vacatur",
        observations=[
            Observation(name="article_iii_standing", value=True),
            Observation(name="final_agency_action", value=True),
            Observation(name="best_reading_supports_agency", value=False),
            Observation(name="state_farm_reasoned_explanation", value=True),
        ],
        moves=["petition_for_apa_review", "challenge_arbitrary_capricious"],
    )
    assert _outcome_prob(prog, loper, "vacated_contrary_to_statute") == 1.0
