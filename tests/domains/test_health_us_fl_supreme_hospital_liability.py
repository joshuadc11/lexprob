"""Doctrinal & verification tests for Health Law Unit 2 (Hospital Liability, Peer Review, HCQIA & NPDB)."""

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
    / "health"
    / "us_fl_supreme"
    / "hospital_liability_peer_review.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_hospital_liability_peer_review_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.fl.supreme"
    assert prog.domain.law_type == "state"
    for sl in prog.sublemmas:
        assert sl.decider in {"judge", "jury"}
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["check", str(LEX_PATH)]) == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_hospital_liability_and_hcqia_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. HCQIA immunity is strictly 4-prong conjunctive: failing ANY single prong strips immunity
    base_hcqia_obs = [
        Observation(name="is_peer_review_challenge", value=True),
        Observation(name="is_npdb_reporting_inquiry", value=False),
        Observation(name="malice_or_intentional_fraud", value=False),
        Observation(name="furthering_quality_care", value=True),
        Observation(name="reasonable_fact_effort", value=True),
        Observation(name="reasonable_belief_warranted", value=True),
    ]
    all_four = ScenarioDecl(
        name="HCQIA All Four",
        observations=base_hcqia_obs,
        moves=["provide_hcqia_notice_and_hearing"],
    )
    assert _outcome_prob(prog, all_four, "peer_review_immune_hcqia") == 1.0

    # Omitting notice & hearing (Prong 3) strips HCQIA immunity
    no_hearing = ScenarioDecl(
        name="HCQIA Missing Prong 3",
        observations=base_hcqia_obs,
        moves=[],
    )
    assert _outcome_prob(prog, no_hearing, "peer_review_liable_no_immunity") == 1.0

    # Failing Prong 2 (reasonable_fact_effort = false) even with full hearing strips HCQIA immunity
    bad_fact_effort = ScenarioDecl(
        name="HCQIA Missing Prong 2",
        observations=[
            Observation(name="is_peer_review_challenge", value=True),
            Observation(name="is_npdb_reporting_inquiry", value=False),
            Observation(name="malice_or_intentional_fraud", value=False),
            Observation(name="furthering_quality_care", value=True),
            Observation(name="reasonable_fact_effort", value=False),
            Observation(name="reasonable_belief_warranted", value=True),
        ],
        moves=["provide_hcqia_notice_and_hearing"],
    )
    assert _outcome_prob(prog, bad_fact_effort, "peer_review_liable_no_immunity") == 1.0

    # 2. Borrowed servant doctrine establishes hospital vicarious liability for controlled independent contractor
    borrowed = ScenarioDecl(
        name="Borrowed Servant",
        observations=[
            Observation(name="is_peer_review_challenge", value=False),
            Observation(name="is_npdb_reporting_inquiry", value=False),
            Observation(name="actor_is_hospital_employee", value=False),
            Observation(name="independent_contractor_under_hospital_control", value=True),
            Observation(name="hospital_held_out_apparent_agent", value=False),
            Observation(name="non_delegable_statutory_or_contract_duty", value=False),
            Observation(name="standard_of_care_breached", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, borrowed, "hospital_liable_vicarious") == 1.0

    # 3. Florida apparent agency (Roessler v. Novak) establishes vicarious liability
    apparent = ScenarioDecl(
        name="Apparent Agency",
        observations=[
            Observation(name="is_peer_review_challenge", value=False),
            Observation(name="is_npdb_reporting_inquiry", value=False),
            Observation(name="actor_is_hospital_employee", value=False),
            Observation(name="independent_contractor_under_hospital_control", value=False),
            Observation(name="hospital_held_out_apparent_agent", value=True),
            Observation(name="non_delegable_statutory_or_contract_duty", value=False),
            Observation(name="standard_of_care_breached", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, apparent, "hospital_liable_vicarious") == 1.0

    # 4. NPDB mandatory reporting gate (>30 days adverse privileges without report -> npdb_report_required)
    npdb = ScenarioDecl(
        name="NPDB Unreported",
        observations=[
            Observation(name="is_peer_review_challenge", value=False),
            Observation(name="is_npdb_reporting_inquiry", value=True),
            Observation(name="adverse_privileges_over_30_days", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, npdb, "npdb_report_required") == 1.0
