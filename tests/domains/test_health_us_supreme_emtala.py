"""Doctrinal & verification tests for Federal EMTALA & Informed Consent Duties."""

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
    / "us_supreme"
    / "emtala_and_treatment_duties.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str) -> float:
    res = evaluate_scenario(prog, scenario, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_emtala_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    for sl in prog.sublemmas:
        assert sl.decider == "jury"
        assert sl.n_cases == 0
    assert cli_main(["check", str(LEX_PATH)]) == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_emtala_and_informed_consent_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Roberts v. Galen: unstabilized transfer violates § 1395dd(b)/(c) even when improper_economic_motive = false
    roberts = ScenarioDecl(
        name="Roberts No Improper Motive",
        observations=[
            Observation(name="medicare_hospital_with_ed", value=True),
            Observation(name="patient_presented_to_ed", value=True),
            Observation(name="emergency_medical_condition_detected", value=True),
            Observation(name="improper_economic_motive", value=False),
        ],
        moves=["perform_appropriate_screening"],
    )
    assert _outcome_prob(prog, roberts, "emtala_stabilization_or_transfer_violation") == 1.0

    # Proper stabilization + disclosure yields treatment_compliant
    stabilized = ScenarioDecl(
        name="Stabilized and Disclosed",
        observations=list(roberts.observations),
        moves=["perform_appropriate_screening", "stabilize_emergency_condition", "disclose_material_risks"],
    )
    assert _outcome_prob(prog, stabilized, "treatment_compliant") == 1.0

    # 2. Failure to screen at all triggers emtala_screening_violation
    no_screen = ScenarioDecl(
        name="No Screening",
        observations=[
            Observation(name="medicare_hospital_with_ed", value=True),
            Observation(name="patient_presented_to_ed", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, no_screen, "emtala_screening_violation") == 1.0

    # 3. Canterbury informed consent: emergency incapacitation privileges non-disclosure
    emergency = ScenarioDecl(
        name="Unconscious Emergency",
        observations=[
            Observation(name="medicare_hospital_with_ed", value=False),
            Observation(name="patient_presented_to_ed", value=False),
            Observation(name="patient_incapacitated_emergency", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, emergency, "emergency_exception_privileged") == 1.0

    # Non-emergency failure to disclose material risk with prudent-patient causation -> informed_consent_liability
    canterbury_breach = ScenarioDecl(
        name="Canterbury Breach",
        observations=[
            Observation(name="medicare_hospital_with_ed", value=False),
            Observation(name="patient_presented_to_ed", value=False),
            Observation(name="patient_incapacitated_emergency", value=False),
            Observation(name="therapeutic_privilege_applies", value=False),
            Observation(name="risk_material_to_reasonable_patient", value=True),
            Observation(name="prudent_patient_would_have_declined", value=True),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, canterbury_breach, "informed_consent_liability") == 1.0
