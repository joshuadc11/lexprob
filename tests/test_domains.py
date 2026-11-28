"""Unit tests for the lexprob Domain Pack plugin architecture."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from lexprob.domains import (
    AppellatePack,
    CaseRecord,
    ContractsPack,
    DomainPack,
    _fit_beta_prior,
    fit_logistic_weights,
    get_domain_pack,
    list_domain_packs,
    register_domain_pack,
)


def _assert_valid_decisions_schema(questions: Dict[str, Dict[str, Any]]) -> None:
    """Validate that a pack's decision_questions() matches Gemini Decisions API v1beta schema."""
    assert len(questions) > 0
    for qname, qdef in questions.items():
        qtype = qdef.get("type")
        assert qtype in {"noul", "score", "choice"}, f"{qname}: invalid type {qtype!r}"
        assert isinstance(qdef.get("instructions"), str) and qdef["instructions"].strip()
        if qtype == "score":
            criteria = qdef.get("criteria")
            assert isinstance(criteria, list), f"{qname}: score criteria must be a 0-indexed list"
            assert len(criteria) >= 2
            assert all(isinstance(c, str) and c.strip() for c in criteria)
        elif qtype == "choice":
            criteria = qdef.get("criteria")
            assert isinstance(criteria, dict), f"{qname}: choice criteria must be a dict"
            assert len(criteria) >= 2
            assert all(isinstance(k, str) and isinstance(v, str) for k, v in criteria.items())


def test_registry_builtin_and_custom_pack():
    packs = list_domain_packs()
    names = [p.name for p in packs]
    assert "appellate" in names
    assert "contracts" in names
    assert "torts" in names

    app_pack = get_domain_pack("appellate")
    assert isinstance(app_pack, AppellatePack)
    assert get_domain_pack("APPELLATE") is app_pack

    con_pack = get_domain_pack("contracts")
    assert isinstance(con_pack, ContractsPack)
    assert con_pack.outcomes == [
        "enforced",
        "voidable_rescinded",
        "unenforceable_unconscionable",
        "dismissed_no_contract",
    ]

    with pytest.raises(ValueError, match="Unknown domain pack"):
        get_domain_pack("nonexistent_domain")

    class DummyPack(DomainPack):
        name = "dummy_test_pack"
        title = "Dummy Test"
        description = "Test pack"
        outcomes = ["win", "lose"]

        def decision_questions(self) -> Dict[str, Dict[str, Any]]:
            return {"flag": {"type": "noul", "instructions": "Is flag true?"}}

        def parse_decision_answers(
            self, answers: Dict[str, Any], source_name: str, citation: Optional[str] = None
        ) -> CaseRecord:
            return CaseRecord(case_id="x", citation="X", domain=self.name, outcome="win")

        def extract_offline(self, text: str, source_name: str) -> CaseRecord:
            return CaseRecord(case_id="x", citation="X", domain=self.name, outcome="win")

        def compile_lex(self, records: List[CaseRecord], domain_name: Optional[str] = None) -> str:
            return "domain Dummy { outcomes: [win, lose] default_outcome: lose }"

    from lexprob.domains import _REGISTRY

    dummy = DummyPack()
    register_domain_pack(dummy)
    try:
        assert get_domain_pack("dummy_test_pack") is dummy
    finally:
        _REGISTRY.pop("dummy_test_pack", None)


def test_calibration_helpers():
    samples = [([0.9], 1)] * 10 + [([0.1], 0)] * 10
    w, b = fit_logistic_weights(samples, prior_weights=[0.0], prior_bias=0.0, l2_strength=0.2)
    assert w[0] > 1.5
    assert b < -0.5

    w_empty, b_empty = fit_logistic_weights([], prior_weights=[1.2, -0.8], prior_bias=-0.5)
    assert w_empty == [1.2, -0.8]
    assert b_empty == -0.5

    a, b_param = _fit_beta_prior([0.8, 0.85, 0.75, 0.9])
    assert a > b_param


def test_appellate_pack_decisions_schema_and_parsing():
    pack = get_domain_pack("appellate")
    qs = pack.decision_questions()
    _assert_valid_decisions_schema(qs)

    assert qs["error_occurred"]["type"] == "noul"
    assert qs["error_obviousness"]["type"] == "score"
    assert len(qs["error_obviousness"]["criteria"]) == 5
    assert qs["outcome"]["type"] == "choice"

    mock_answers = {
        "error_occurred": {"type": "noul", "noul": 0.95},
        "error_is_constitutional": {"type": "noul", "noul": 0.10},
        "error_is_structural": {"type": "noul", "noul": 0.02},
        "error_is_jurisdictional": {"type": "noul", "noul": 0.01},
        "move_timely_objection": {"type": "noul", "noul": 0.05},
        "move_affirmatively_consent": {"type": "noul", "noul": 0.02},
        "move_raise_in_opening_brief": {"type": "noul", "noul": 0.97},
        "move_raise_in_reply_brief_only": {"type": "noul", "noul": 0.01},
        "move_appellee_forfeits_harmlessness": {"type": "noul", "noul": 0.03},
        "sublemma_error_is_plain": {"type": "noul", "noul": 0.88},
        "sublemma_affects_substantial_rights": {"type": "noul", "noul": 0.81},
        "sublemma_impugns_fairness_integrity": {"type": "noul", "noul": 0.77},
        "error_obviousness": {"type": "score", "score": 3.6},
        "prejudice_strength": {"type": "score", "score": 3.2},
        "fairness_integrity_impact": {"type": "score", "score": 3.0},
        "government_evidence_strength": {"type": "score", "score": 1.0},
        "rule_category": {"type": "choice", "choice": "plain_error"},
        "outcome": {"type": "choice", "choice": "reversed_remanded"},
    }
    rec = pack.parse_decision_answers(mock_answers, "olano_case.txt", citation="United States v. Olano")
    assert rec.domain == "appellate"
    assert rec.facts["error_obviousness"] == 0.9
    assert rec.sublemmas["error_is_plain"] is True
    assert rec.sublemmas["affects_substantial_rights"] is True
    assert rec.sublemmas["impugns_fairness_integrity"] is True
    assert "raise_in_opening_brief" in rec.moves
    assert "timely_objection" not in rec.moves
    assert rec.outcome == "reversed_remanded"


def test_appellate_pack_offline_extraction_and_lex_compilation():
    pack = get_domain_pack("appellate")
    corpus_dir = Path(__file__).resolve().parent.parent / "examples" / "appellate_corpus"
    files = sorted(p for p in corpus_dir.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt"})
    records = [pack.extract_offline(p.read_text(encoding="utf-8"), p.name) for p in files]
    assert len(records) >= 1
    assert all(r.domain == "appellate" for r in records)

    lex_src = pack.compile_lex(records)
    assert "domain AppellateReview {" in lex_src
    assert "sublemma error_is_plain {" in lex_src
    assert "sublemma affects_substantial_rights {" in lex_src
    assert "sublemma impugns_fairness_integrity {" in lex_src
    assert "rule plain_error_reversal overrides plain_error_forfeited {" in lex_src
    assert (
        "when: error_occurred and not preserved and not waived and briefed_on_appeal "
        "and error_is_plain and affects_substantial_rights and impugns_fairness_integrity"
    ) in lex_src
    assert 'scenario "Preserved Constitutional Error (Chapman)"' in lex_src
    assert 'scenario "Unpreserved Error Under Plain-Error Review (Olano)"' in lex_src
    assert 'scenario "Invited Error / Affirmative Consent"' in lex_src


def test_contracts_pack_decisions_schema_offline_and_compilation():
    pack = get_domain_pack("contracts")
    qs = pack.decision_questions()
    _assert_valid_decisions_schema(qs)

    assert qs["material_misrepresentation"]["type"] == "noul"
    assert qs["procedural_unconscionability"]["type"] == "score"
    assert len(qs["procedural_unconscionability"]["criteria"]) == 5
    assert qs["outcome"]["type"] == "choice"

    mock_answers = {
        "material_misrepresentation": {"type": "noul", "noul": 0.04},
        "move_sign_written_agreement": {"type": "noul", "noul": 0.96},
        "move_assert_fraud_defense": {"type": "noul", "noul": 0.05},
        "move_assert_unconscionability_defense": {"type": "noul", "noul": 0.94},
        "move_ratify_after_discovery": {"type": "noul", "noul": 0.02},
        "sublemma_valid_offer": {"type": "noul", "noul": 0.92},
        "sublemma_valid_acceptance": {"type": "noul", "noul": 0.91},
        "sublemma_valid_consideration": {"type": "noul", "noul": 0.89},
        "offer_definiteness": {"type": "score", "score": 3.6},
        "mutual_assent_clarity": {"type": "score", "score": 3.4},
        "bargained_for_exchange": {"type": "score", "score": 3.2},
        "procedural_unconscionability": {"type": "score", "score": 3.8},
        "substantive_unconscionability": {"type": "score", "score": 3.6},
        "rule_category": {"type": "choice", "choice": "unconscionability"},
        "outcome": {"type": "choice", "choice": "unenforceable_unconscionable"},
    }
    rec = pack.parse_decision_answers(mock_answers, "walker_thomas.txt", citation="Williams v. Walker-Thomas")
    assert rec.domain == "contracts"
    assert rec.facts["procedural_unconscionability"] == 0.95
    assert rec.sublemmas["valid_consideration"] is True
    assert "assert_unconscionability_defense" in rec.moves
    assert rec.outcome == "unenforceable_unconscionable"

    sample_text = (
        "Citation: Williams v. Walker-Thomas Furniture Co., 350 F.2d 445 (D.C. Cir. 1965)\n"
        "The consumer signed the written agreement containing a cross-collateralization clause. "
        "Because this contract of adhesion showed absence of meaningful choice and unreasonably favorable "
        "one-sided terms, the clause was held unconscionable and unenforceable as unconscionable."
    )
    offline_rec = pack.extract_offline(sample_text, "walker_thomas.md")
    assert offline_rec.domain == "contracts"
    assert offline_rec.outcome == "unenforceable_unconscionable"
    assert "sign_written_agreement" in offline_rec.moves
    assert "assert_unconscionability_defense" in offline_rec.moves

    lex_src = pack.compile_lex([rec, offline_rec])
    assert "domain ContractFormation {" in lex_src
    assert "sublemma valid_offer {" in lex_src
    assert "sublemma valid_acceptance {" in lex_src
    assert "sublemma valid_consideration {" in lex_src
    assert "sublemma contract_formed {" in lex_src
    assert "expr: valid_offer and valid_acceptance and valid_consideration" in lex_src
    assert "move sign_written_agreement {" in lex_src
    assert "move assert_fraud_defense {" in lex_src
    assert "move assert_unconscionability_defense {" in lex_src
    assert "move ratify_after_discovery {" in lex_src
    assert "rule no_contract_formed overrides" in lex_src
    assert "rule fraud_ratified overrides" in lex_src
    assert "rule unconscionability_defense overrides" in lex_src
    assert 'scenario "Adhesion Contract Challenged as Unconscionable"' in lex_src
    assert 'scenario "Fraudulent Inducement vs. Ratification"' in lex_src


def test_appellate_compiled_lex_verifies_and_enforces_conjunctive_invariants():
    from lexprob.ast_nodes import Observation, ScenarioDecl
    from lexprob.engine import evaluate_scenario
    from lexprob.parser import parse_lex
    from lexprob.verifier import verify_program

    pack = get_domain_pack("appellate")
    corpus_dir = Path(__file__).resolve().parent.parent / "examples" / "appellate_corpus"
    files = sorted(p for p in corpus_dir.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt"})
    records = [pack.extract_offline(p.read_text(encoding="utf-8"), p.name) for p in files]
    lex_src = pack.compile_lex(records)

    prog = parse_lex(lex_src)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert "\\u00a7" not in lex_src
    assert "28 U.S.C. § 2111" in lex_src

    # Verify Gaussian-copula leaf correlation (Rosales-Mireles) is emitted and parsed
    assert len(prog.correlations) == 1
    corr = prog.correlations[0]
    assert corr.left == "affects_substantial_rights"
    assert corr.right == "impugns_fairness_integrity"
    assert corr.rho == pytest.approx(0.60)
    assert any("Rosales-Mireles" in c for c in corr.cites)

    # Auditability: every domain, move, sublemma, and rule has jurisdiction, pinpoint citations, and crisp description
    assert prog.domain is not None and prog.domain.jurisdiction.strip()
    for m in prog.moves:
        assert m.jurisdiction.strip(), f"move {m.name} missing jurisdiction"
        assert m.description.strip(), f"move {m.name} missing description"
        assert len(m.cites) >= 1, f"move {m.name} missing cite"
    for sl in prog.sublemmas:
        assert sl.jurisdiction.strip(), f"sublemma {sl.name} missing jurisdiction"
        assert sl.description.strip(), f"sublemma {sl.name} missing description"
        assert len(sl.cites) >= 1, f"sublemma {sl.name} missing cite"
    for r in prog.rules:
        assert r.jurisdiction.strip(), f"rule {r.name} missing jurisdiction"
        assert r.description.strip(), f"rule {r.name} missing description"
        assert len(r.cites) >= 1, f"rule {r.name} missing cite"

    smap = prog.scenario_map()
    res_chapman = evaluate_scenario(prog, smap["Preserved Constitutional Error (Chapman)"], seed=42)
    res_olano = evaluate_scenario(prog, smap["Unpreserved Error Under Plain-Error Review (Olano)"], seed=42)
    res_invited = evaluate_scenario(prog, smap["Invited Error / Affirmative Consent"], seed=42)

    p_chapman = next(o for o in res_chapman.outcomes if o.outcome == "reversed_remanded").mean
    p_olano = next(o for o in res_olano.outcomes if o.outcome == "reversed_remanded").mean
    p_waived = next(o for o in res_invited.outcomes if o.outcome == "affirmed_waived").mean

    assert p_chapman > p_olano
    assert p_waived == 1.0

    # Preservation monotonicity: timely_objection must strictly help appellant
    timely_sens = next(s for s in res_olano.sensitivity if s.name == "timely_objection")
    assert timely_sens.delta > 0.0

    # Strict Olano conjunctive gate: setting ANY single prong to false forces 0% reversal
    for prong in ("error_is_plain", "affects_substantial_rights", "impugns_fairness_integrity"):
        gated = ScenarioDecl(
            name=f"Olano missing {prong}",
            observations=[
                Observation(name="error_occurred", value=True),
                Observation(name="error_is_constitutional", value=False),
                Observation(name="error_is_structural", value=False),
                Observation(name="error_is_jurisdictional", value=False),
                Observation(name="error_obviousness", value=0.95),
                Observation(name="prejudice_strength", value=0.95),
                Observation(name="fairness_integrity_impact", value=0.95),
                Observation(name="government_evidence_strength", value=0.05),
                Observation(name=prong, value=False),
            ],
            moves=["raise_in_opening_brief"],
        )
        res_gated = evaluate_scenario(prog, gated, seed=42)
        p_rev = next(o for o in res_gated.outcomes if o.outcome == "reversed_remanded").mean
        p_forf = next(o for o in res_gated.outcomes if o.outcome == "affirmed_forfeited").mean
        assert p_rev == 0.0, f"Prong {prong}=false leaked reversal prob {p_rev}"
        assert p_forf == 1.0


def test_contracts_compiled_lex_verifies_and_enforces_formation_and_ratification():
    from lexprob.ast_nodes import Observation, ScenarioDecl
    from lexprob.engine import evaluate_scenario
    from lexprob.parser import parse_lex
    from lexprob.verifier import verify_program

    pack = get_domain_pack("contracts")
    lex_src = pack.compile_lex([])

    prog = parse_lex(lex_src)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert "\\u00a7" not in lex_src
    assert "U.C.C. § 2-302(1)" in lex_src

    # Auditability: every domain, move, sublemma, and rule has jurisdiction, pinpoint citations, and crisp description
    assert prog.domain is not None and prog.domain.jurisdiction.strip()
    for m in prog.moves:
        assert m.jurisdiction.strip(), f"move {m.name} missing jurisdiction"
        assert m.description.strip(), f"move {m.name} missing description"
        assert len(m.cites) >= 1, f"move {m.name} missing cite"
    for sl in prog.sublemmas:
        assert sl.jurisdiction.strip(), f"sublemma {sl.name} missing jurisdiction"
        assert sl.description.strip(), f"sublemma {sl.name} missing description"
        assert len(sl.cites) >= 1, f"sublemma {sl.name} missing cite"
    for r in prog.rules:
        assert r.jurisdiction.strip(), f"rule {r.name} missing jurisdiction"
        assert r.description.strip(), f"rule {r.name} missing description"
        assert len(r.cites) >= 1, f"rule {r.name} missing cite"

    smap = prog.scenario_map()
    # Missing consideration forces 100% dismissed_no_contract
    res_no_consid = evaluate_scenario(prog, smap["Missing Consideration (No Contract Formed)"], seed=42)
    p_dismissed = next(o for o in res_no_consid.outcomes if o.outcome == "dismissed_no_contract").mean
    assert p_dismissed == 1.0

    # Ratification after discovery overrides fraud rescission
    ratified_sc = ScenarioDecl(
        name="Fraud Ratified",
        observations=[
            Observation(name="valid_offer", value=True),
            Observation(name="valid_acceptance", value=True),
            Observation(name="valid_consideration", value=True),
            Observation(name="material_misrepresentation", value=True),
        ],
        moves=["sign_written_agreement", "assert_fraud_defense", "ratify_after_discovery"],
    )
    res_ratified = evaluate_scenario(prog, ratified_sc, seed=42)
    p_enforced = next(o for o in res_ratified.outcomes if o.outcome == "enforced").mean
    assert p_enforced == 1.0


def test_tasks_json_and_contributing_agents_protocol():
    import json

    repo_root = Path(__file__).resolve().parent.parent
    tasks_path = repo_root / "TASKS.json"
    contrib_path = repo_root / "CONTRIBUTING_AGENTS.md"
    assert tasks_path.is_file()
    assert contrib_path.is_file()

    data = json.loads(tasks_path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    assert len(tasks) >= 10

    required_keys = {
        "id",
        "domain",
        "jurisdiction",
        "task_type",
        "status",
        "target_n_cases",
        "primary_authorities",
        "verify_cmd",
    }
    valid_types = {"skeleton", "calibrate", "circuit_split", "state_override"}
    valid_statuses = {"verified", "open"}
    for t in tasks:
        assert required_keys.issubset(t.keys()), f"Task {t.get('id')} missing keys"
        assert t["task_type"] in valid_types
        assert t["status"] in valid_statuses
        assert isinstance(t["target_n_cases"], int) and t["target_n_cases"] >= 1
        assert isinstance(t["primary_authorities"], list) and len(t["primary_authorities"]) >= 1

    verified_domains = {t["domain"] for t in tasks if t["status"] == "verified"}
    assert {"appellate", "contracts"}.issubset(verified_domains)
    open_tasks = [t for t in tasks if t["status"] == "open"]
    assert len(open_tasks) >= 8


def test_eleventh_circuit_extends_loads_verifies_and_evaluates():
    from lexprob.engine import evaluate_scenario
    from lexprob.parser import load_lex_file
    from lexprob.verifier import verify_program

    cir11_path = Path(__file__).resolve().parent.parent / "examples" / "eleventh_circuit_appellate.lex"
    assert cir11_path.is_file()

    prog = load_lex_file(cir11_path)
    assert prog.domain is not None
    assert prog.domain.name == "EleventhCircuitAppellate"
    assert prog.domain.jurisdiction == "us.fed.cir11"
    assert "abandon_by_perfunctory_mention" in prog.move_map()
    assert "timely_objection" in prog.move_map()  # inherited from compiled_appellate.lex

    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not [w for w in vr.warnings if w.code != "W004"], [str(w) for w in vr.warnings]

    smap = prog.scenario_map()
    res = evaluate_scenario(prog, smap["Eleventh Circuit Perfunctory Abandonment (Sapuppo)"], seed=42)
    p_waived = next(o for o in res.outcomes if o.outcome == "affirmed_waived").mean
    assert p_waived == 1.0


# ---------------------------------------------------------------------------
# Florida negligence & comparative fault (torts-negligence-us-fl-supreme-skeleton)
# ---------------------------------------------------------------------------

_TORTS_RECOVERY = ("plaintiff_full_recovery", "plaintiff_reduced_recovery")
_TORTS_ELEMENTS = (
    "within_zone_of_risk",
    "breach_of_reasonable_care",
    "factual_cause",
    "proximate_cause",
    "actual_damages",
)


def _torts_program():
    from lexprob.parser import parse_lex

    return parse_lex(get_domain_pack("torts").compile_lex([]))


def _torts_outcome_probs(prog, observations: Dict[str, Any], moves: List[str]) -> Dict[str, float]:
    from lexprob.ast_nodes import Observation, ScenarioDecl
    from lexprob.engine import evaluate_scenario

    sc = ScenarioDecl(
        name="torts invariant",
        observations=[Observation(name=k, value=v) for k, v in observations.items()],
        moves=moves,
    )
    res = evaluate_scenario(prog, sc, n_epistemic=10, n_aleatoric=40, seed=7)
    return {o.outcome: o.mean for o in res.outcomes}


def _torts_established(**overrides: Any) -> Dict[str, Any]:
    obs: Dict[str, Any] = {name: True for name in _TORTS_ELEMENTS}
    obs.update(
        plaintiff_found_negligent=False,
        nonparty_fault_proven=False,
        plaintiff_fault_share=0.0,
        medical_negligence_claim=False,
        filed_after_hb837=True,
    )
    obs.update(overrides)
    return obs


def test_torts_pack_decisions_schema_offline_and_compilation():
    pack = get_domain_pack("torts")
    assert pack.outcomes == [
        "plaintiff_full_recovery",
        "plaintiff_reduced_recovery",
        "barred_greater_fault",
        "defense_no_duty",
        "defense_elements_unproven",
    ]
    qs = pack.decision_questions()
    _assert_valid_decisions_schema(qs)
    assert qs["risk_foreseeability"]["type"] == "score"
    assert set(qs["outcome"]["criteria"]) == set(pack.outcomes)

    answers = {
        "defendant_created_risk": {"noul": 0.95},
        "actual_damages": {"noul": 0.97},
        "medical_negligence_claim": {"noul": 0.03},
        "filed_after_hb837": {"noul": 0.91},
        "move_plead_comparative_negligence": {"noul": 0.94},
        "move_plead_nonparty_fault": {"noul": 0.05},
        "sublemma_plaintiff_found_negligent": {"noul": 0.9},
        "risk_foreseeability": {"score": 3.6},
        "plaintiff_fault_share": {"score": 2.6},
        "outcome": {"choice": "barred_greater_fault"},
    }
    rec = pack.parse_decision_answers(answers, "slip_and_fall.txt", citation="Doe v. Store")
    assert rec.domain == "torts"
    assert rec.outcome == "barred_greater_fault"
    assert rec.rule_category == "greater_fault_bar"
    assert rec.moves == ["plead_comparative_negligence"]
    assert rec.facts["plaintiff_fault_share"] == 0.65
    assert rec.sublemmas["within_zone_of_risk"] is True

    text = (
        "Citation: Roe v. Utility Co., 999 So. 2d 1 (Fla. 2099)\n"
        "The defendant's conduct created a foreseeable zone of risk to the public. The defendant "
        "raised the plaintiff's comparative negligence as an affirmative defense. The jury found "
        "the plaintiff greater than 50 percent at fault, and under ch. 2023-15 the plaintiff is barred from recovery."
    )
    off = pack.extract_offline(text, "roe.md")
    assert off.outcome == "barred_greater_fault"
    assert "plead_comparative_negligence" in off.moves
    assert off.facts["filed_after_hb837"] is True

    lex_src = pack.compile_lex([rec, off])
    assert "domain FloridaNegligence {" in lex_src
    assert "expr: within_zone_of_risk and breach_of_reasonable_care and factual_cause and proximate_cause and actual_damages" in lex_src
    assert "rule no_duty_outside_zone_of_risk overrides" in lex_src
    assert "n_cases: 2" in lex_src
    assert "Doe v. Store" in lex_src


def test_torts_compiled_lex_verifies_and_is_fully_grounded():
    from lexprob.site import collect_audit_entries
    from lexprob.verifier import verify_program

    lex_src = get_domain_pack("torts").compile_lex([])
    prog = _torts_program()
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
    assert "\\u00a7" not in lex_src
    assert "Fla. Stat. § 768.81(6) (2023)" in lex_src
    assert prog.domain is not None and prog.domain.jurisdiction == "us.fl.supreme"

    for decl in [*prog.moves, *prog.sublemmas, *prog.rules]:
        assert decl.jurisdiction.strip(), f"{decl.name} missing jurisdiction"
        assert decl.description.strip(), f"{decl.name} missing description"
        assert len(decl.cites) >= 1, f"{decl.name} missing cite"
    assert all(e["grounded"] for e in collect_audit_entries(prog))

    # Committed module stays in sync with the pack's uncalibrated compile.
    committed = Path(__file__).resolve().parent.parent / "domains" / "torts_fl.lex"
    assert committed.read_text(encoding="utf-8") == lex_src


def test_torts_strict_conjunctive_gate_has_zero_compensatory_leakage():
    prog = _torts_program()
    for element in _TORTS_ELEMENTS:
        probs = _torts_outcome_probs(prog, _torts_established(**{element: False}), [])
        assert sum(probs[o] for o in _TORTS_RECOVERY) == 0.0, f"{element}=false leaked recovery"
        expected = "defense_no_duty" if element == "within_zone_of_risk" else "defense_elements_unproven"
        assert probs[expected] == 1.0
    assert _torts_outcome_probs(prog, _torts_established(), [])["plaintiff_full_recovery"] == 1.0


def test_torts_mccain_duty_overrides_restatement_third_duty():
    prog = _torts_program()
    rules = {r.name: r for r in prog.rules}
    assert rules["restatement_duty_without_foreseeability"].jurisdiction == "model.restatement"
    assert "restatement_duty_without_foreseeability" in rules["no_duty_outside_zone_of_risk"].overrides
    # Every Restatement (Third) element is satisfied except a foreseeable zone of risk: Florida still says no duty.
    probs = _torts_outcome_probs(prog, _torts_established(within_zone_of_risk=False, defendant_created_risk=True), [])
    assert probs["defense_no_duty"] == 1.0


def test_torts_modified_comparative_fault_bar_and_exceptions():
    prog = _torts_program()
    pleaded = ["plead_comparative_negligence"]
    majority = dict(plaintiff_found_negligent=True, plaintiff_fault_share=0.65)

    assert _torts_outcome_probs(prog, _torts_established(**majority), pleaded)["barred_greater_fault"] == 1.0
    # Exactly 50 percent is not "greater than 50 percent": reduced, not barred.
    at_half = _torts_outcome_probs(prog, _torts_established(plaintiff_found_negligent=True, plaintiff_fault_share=0.5), pleaded)
    assert at_half["plaintiff_reduced_recovery"] == 1.0
    # Chapter 766 medical-negligence carve-out and pre-act filings keep pure comparative fault.
    med = _torts_outcome_probs(prog, _torts_established(medical_negligence_claim=True, **majority), pleaded)
    assert med["plaintiff_reduced_recovery"] == 1.0
    pre_act = _torts_outcome_probs(prog, _torts_established(filed_after_hb837=False, **majority), pleaded)
    assert pre_act["plaintiff_reduced_recovery"] == 1.0
    # Unpleaded comparative negligence is waived: no bar and no reduction.
    waived = _torts_outcome_probs(prog, _torts_established(**majority), [])
    assert waived["plaintiff_full_recovery"] == 1.0
    # Proven Fabre nonparty fault reduces judgment only if pleaded.
    fabre = _torts_established(nonparty_fault_proven=True)
    assert _torts_outcome_probs(prog, fabre, ["plead_nonparty_fault"])["plaintiff_reduced_recovery"] == 1.0
    assert _torts_outcome_probs(prog, fabre, [])["plaintiff_full_recovery"] == 1.0


def test_torts_vertical_supremacy_e047():
    from lexprob.parser import parse_lex
    from lexprob.verifier import verify_program

    src = get_domain_pack("torts").compile_lex([])
    assert not [d for d in verify_program(parse_lex(src)).diagnostics if d.code == "E047"]

    rogue = (
        "\nrule dca_contrary_duty overrides no_duty_outside_zone_of_risk {\n"
        '  jurisdiction: "us.fl.dca"\n'
        '  description: "Hypothetical DCA rule purporting to displace the Florida Supreme Court duty rule."\n'
        "  when: defendant_created_risk\n"
        "  yields: plaintiff_full_recovery\n"
        '  cite: ["Hypothetical"]\n'
        "}\n"
    )
    codes = [d.code for d in verify_program(parse_lex(src + rogue)).errors]
    assert "E047" in codes


def test_auto_discovery_finds_all_builtin_packs_and_guides_exist():
    from lexprob.domains import discover_domain_packs

    discovered_names = {p.name for p in discover_domain_packs()}
    assert {"appellate", "civpro_12b6", "contracts", "torts"}.issubset(discovered_names)

    repo_root = Path(__file__).resolve().parent.parent
    assert (repo_root / "DOMAINS_GUIDE.md").is_file()
    assert (repo_root / "domains" / "README.md").is_file()


def test_honest_zero_n_cases_and_prong_status_and_tasks_hygiene():
    import json
    from lexprob.engine import evaluate_scenario
    from lexprob.parser import parse_lex
    from lexprob.verifier import verify_program

    # Honest n_cases: 0 when compiled with 0 empirical training records
    for pack_name in ("appellate", "contracts", "torts"):
        lex_src = get_domain_pack(pack_name).compile_lex([])
        prog = parse_lex(lex_src)
        vr = verify_program(prog)
        assert vr.ok, f"{pack_name}: {[str(e) for e in vr.errors]}"
        assert not vr.warnings, f"{pack_name}: {[str(w) for w in vr.warnings]}"
        prob_sublemmas = [sl for sl in prog.sublemmas if sl.expr is None]
        assert prob_sublemmas and all(sl.n_cases == 0 for sl in prob_sublemmas)
        res = evaluate_scenario(prog, prog.scenarios[0], n_epistemic=5, n_aleatoric=20, seed=7)
        for st in res.sublemma_stats:
            if prog.sublemma_map()[st.name].expr is None:
                assert st.calibration_status == "prior_only"

    # CaseRecord.prong_status supports decided / left_open / not_reached
    rec = CaseRecord(
        case_id="marcus",
        citation="United States v. Marcus, 560 U.S. 258, 262-66 (2010)",
        prong_status={"error_is_plain": "decided", "affects_substantial_rights": "left_open"},
    )
    assert rec.prong_status["affects_substantial_rights"] == "left_open"

    # TASKS.json claiming fields & repo-relative verify_cmd paths (no /tmp/)
    repo_root = Path(__file__).resolve().parent.parent
    data = json.loads((repo_root / "TASKS.json").read_text(encoding="utf-8"))
    by_id = {t["id"]: t for t in data["tasks"]}
    for t in data["tasks"]:
        assert "claimed_by" in t
        assert "pr" in t
        assert "/tmp/" not in t["verify_cmd"], f"Task {t['id']} uses /tmp/ in verify_cmd"
    assert by_id["torts-negligence-us-fl-supreme-skeleton"]["pr"] == 1
    assert by_id["civpro-rule12b6-us-supreme-skeleton"]["pr"] == 2

