"""Doctrinal & verification tests for Health Law Unit 1 (HIPAA Privacy Rule & Common Rule)."""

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
    / "hipaa_common_rule.lex"
)


def _outcome_prob(prog, scenario: ScenarioDecl, outcome: str, as_of: str | None = None) -> float:
    res = evaluate_scenario(prog, scenario, as_of=as_of, n_epistemic=15, n_aleatoric=60, seed=42)
    return next(o for o in res.outcomes if o.outcome == outcome).mean


def test_hipaa_common_rule_verifies_and_passes_strict_audit():
    prog = load_lex_file(LEX_PATH)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.supreme"
    assert prog.domain.law_type == "federal"
    for sl in prog.sublemmas:
        assert sl.decider in {"agency", "judge"}
        if sl.expr is None:
            assert sl.n_cases == 0
    assert cli_main(["check", str(LEX_PATH)]) == 0
    assert cli_main(["audit", str(LEX_PATH)]) == 0


def test_hipaa_common_rule_doctrinal_invariants():
    prog = load_lex_file(LEX_PATH)

    # 1. Non-covered entity (no electronic standard transaction, not BA, no Common Rule funding) exits cleanly
    non_covered = ScenarioDecl(
        name="Cash-Only Provider",
        observations=[
            Observation(name="is_healthcare_provider", value=True),
            Observation(name="is_business_associate", value=False),
            Observation(name="federal_funding_or_fwa", value=False),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, non_covered, "outside_regulatory_scope") == 1.0

    # 2. Missing § 164.514(h) verification strictly blocks law-enforcement disclosure
    unverified_le = ScenarioDecl(
        name="Unverified Law Enforcement",
        observations=[
            Observation(name="is_healthcare_provider", value=True),
            Observation(name="is_business_associate", value=False),
            Observation(name="federal_funding_or_fwa", value=False),
            Observation(name="is_tpo_purpose", value=False),
            Observation(name="is_law_enforcement_or_public_interest", value=True),
            Observation(name="is_research_disclosure", value=False),
            Observation(name="more_stringent_state_law_bars", value=False),
            Observation(name="minimum_necessary_satisfied", value=True),
        ],
        moves=["conduct_electronic_transaction"],
    )
    assert _outcome_prob(prog, unverified_le, "hipaa_or_common_rule_violation") == 1.0

    # Adding § 164.514(h) badge/letterhead verification flips outcome to permitted_disclosure
    verified_le = ScenarioDecl(
        name="Verified Law Enforcement",
        observations=list(unverified_le.observations),
        moves=["conduct_electronic_transaction", "verify_official_badge_and_letterhead"],
    )
    assert _outcome_prob(prog, verified_le, "permitted_disclosure") == 1.0

    # 3. Pre-2013 vs. post-2013 HITECH direct Business Associate liability (effective_from: 2013-09-23)
    ba_only = ScenarioDecl(
        name="Business Associate Direct Liability",
        observations=[
            Observation(name="is_healthcare_provider", value=False),
            Observation(name="is_business_associate", value=True),
            Observation(name="federal_funding_or_fwa", value=False),
            Observation(name="is_tpo_purpose", value=False),
            Observation(name="is_law_enforcement_or_public_interest", value=False),
            Observation(name="is_research_disclosure", value=False),
        ],
        moves=[],
    )
    assert _outcome_prob(prog, ba_only, "outside_regulatory_scope", as_of="2013-01-01") == 1.0
    assert _outcome_prob(prog, ba_only, "hipaa_or_common_rule_violation", as_of="2014-01-01") == 1.0

    # 4. Preemption floor: more stringent state law overrides permissive HIPAA TPO disclosure
    state_floor = ScenarioDecl(
        name="More Stringent State Law",
        observations=[
            Observation(name="is_healthcare_provider", value=True),
            Observation(name="federal_funding_or_fwa", value=False),
            Observation(name="is_tpo_purpose", value=True),
            Observation(name="more_stringent_state_law_bars", value=True),
        ],
        moves=["conduct_electronic_transaction"],
    )
    assert _outcome_prob(prog, state_floor, "hipaa_or_common_rule_violation") == 1.0
