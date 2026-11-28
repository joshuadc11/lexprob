"""Doctrinal & verification tests for Terry Stops, Seizures, Traffic Stops & Fruit Exceptions."""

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
    / "terry_stops_and_seizures.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_terry_stops_verifies_and_passes_strict_audit():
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


def test_hodari_rodriguez_terry_frisk_and_strieff_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Hodari D.: fleeing suspect with no physical force is NOT seized -> evidence admitted
    hodari = ScenarioDecl(
        name="Hodari D. Fleeing",
        observations=[
            Observation(name="physical_force_with_intent_to_restrain", value=False),
            Observation(name="show_of_authority_not_free_to_leave", value=True),
            Observation(name="suspect_submitted_to_show_of_authority", value=False),
        ],
        moves=["file_seizure_suppression_motion"],
    )
    assert _outcome_prob(prog, hodari, "evidence_admitted_lawful_or_no_seizure") == 1.0

    # 2. Rodriguez: prolonging a traffic stop beyond its mission without independent RS suppresses evidence
    rodriguez = ScenarioDecl(
        name="Rodriguez Prolongation",
        observations=[
            Observation(name="physical_force_with_intent_to_restrain", value=False),
            Observation(name="show_of_authority_not_free_to_leave", value=True),
            Observation(name="suspect_submitted_to_show_of_authority", value=True),
            Observation(name="traffic_stop_encounter", value=True),
            Observation(name="objective_traffic_violation_pc", value=True),
            Observation(name="stop_prolonged_beyond_traffic_mission", value=True),
            Observation(name="reasonable_suspicion_for_stop", value=False),
        ],
        moves=["file_seizure_suppression_motion"],
    )
    assert _outcome_prob(prog, rodriguez, "evidence_suppressed_unlawful_seizure") == 1.0

    # 3. Terry frisk requires separate armed-and-dangerous RS even when the stop itself is lawful
    bad_frisk = ScenarioDecl(
        name="Lawful Stop Unlawful Frisk",
        observations=[
            Observation(name="physical_force_with_intent_to_restrain", value=False),
            Observation(name="show_of_authority_not_free_to_leave", value=True),
            Observation(name="suspect_submitted_to_show_of_authority", value=True),
            Observation(name="traffic_stop_encounter", value=False),
            Observation(name="reasonable_suspicion_for_stop", value=True),
            Observation(name="officer_performed_frisk", value=True),
            Observation(name="reasonable_suspicion_armed_and_dangerous", value=False),
        ],
        moves=["file_seizure_suppression_motion", "challenge_protective_frisk"],
    )
    assert _outcome_prob(prog, bad_frisk, "evidence_suppressed_unlawful_seizure") == 1.0

    # 4. Strieff attenuation purges taint from an unlawful stop
    strieff = ScenarioDecl(
        name="Strieff Attenuation",
        observations=[
            Observation(name="show_of_authority_not_free_to_leave", value=True),
            Observation(name="suspect_submitted_to_show_of_authority", value=True),
            Observation(name="traffic_stop_encounter", value=False),
            Observation(name="reasonable_suspicion_for_stop", value=False),
            Observation(name="strieff_attenuation_purges_taint", value=True),
        ],
        moves=["file_seizure_suppression_motion", "assert_taint_purged_exception"],
    )
    assert _outcome_prob(prog, strieff, "evidence_admitted_taint_purged") == 1.0
