"""Doctrinal & verification tests for Federal Healthcare Fraud & Abuse (FCA, AKS, Stark)."""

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
    / "fraud_and_abuse_fca_aks_stark.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str, as_of: str | None = None) -> float:
    res = evaluate_scenario(prog, scenario, as_of=as_of, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_fraud_and_abuse_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    for sl in prog.sublemmas:
        assert sl.decider in {"judge", "jury"}
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["check", str(LEX_PATH)]) == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_fraud_and_abuse_doctrinal_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Stark Law is strict liability: DHS referral + financial relationship without exception -> denied even with zero scienter
    stark_strict = ScenarioDecl(
        name="Stark Strict Liability",
        observations=[
            Observation(name="federal_program_claim_submitted", value=True),
            Observation(name="claim_factually_or_legally_false", value=False),
            Observation(name="remuneration_offered_or_paid", value=False),
            Observation(name="physician_dhs_referral", value=True),
            Observation(name="financial_relationship_with_dhs_entity", value=True),
            Observation(name="fca_subjective_scienter", value=False),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, stark_strict, "stark_strict_liability_denial") == 1.0

    # Structuring within a Stark exception shields the referral
    stark_exempt = ScenarioDecl(
        name="Stark Exempt",
        observations=list(stark_strict.observations),
        moves=["structure_within_stark_exception"],
    )
    assert _outcome_prob(prog, stark_exempt, "safe_harbor_or_exception_protected") == 1.0

    # 2. AKS one-purpose kickback triggers ACA § 1320a-7b(g) FCA taint post-2010-03-23, but safe harbor shields it
    aks_taint = ScenarioDecl(
        name="AKS ACA Taint",
        observations=[
            Observation(name="federal_program_claim_submitted", value=True),
            Observation(name="claim_factually_or_legally_false", value=False),
            Observation(name="remuneration_offered_or_paid", value=True),
            Observation(name="aks_one_purpose_to_induce", value=True),
            Observation(name="physician_dhs_referral", value=False),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, aks_taint, "aks_criminal_and_fca_liability", as_of="2024-01-01") == 1.0
    assert _outcome_prob(prog, aks_taint, "no_fraud_or_abuse_liability", as_of="2009-01-01") == 1.0

    aks_safe = ScenarioDecl(
        name="AKS Safe Harbor",
        observations=list(aks_taint.observations),
        moves=["structure_within_aks_safe_harbor"],
    )
    assert _outcome_prob(prog, aks_safe, "safe_harbor_or_exception_protected", as_of="2024-01-01") == 1.0

    # 3. FCA requires strict conjunction of falsity, SuperValu subjective scienter, and Escobar materiality
    fca_no_materiality = ScenarioDecl(
        name="FCA Immaterial",
        observations=[
            Observation(name="federal_program_claim_submitted", value=True),
            Observation(name="claim_factually_or_legally_false", value=True),
            Observation(name="remuneration_offered_or_paid", value=False),
            Observation(name="physician_dhs_referral", value=False),
            Observation(name="fca_subjective_scienter", value=True),
            Observation(name="fca_escobar_materiality", value=False),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, fca_no_materiality, "no_fraud_or_abuse_liability") == 1.0
