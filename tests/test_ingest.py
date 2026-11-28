"""Tests for document ingestion, opinion filtering, domain packs, and Bayesian calibration."""

from pathlib import Path

from lexprob.engine import evaluate_scenario
from lexprob.ingest import (
    GeminiDecisionExtractor,
    filter_opinion_files,
    fit_logistic_weights,
    ingest_corpus,
    is_judicial_opinion,
)
from lexprob.parser import parse_lex
from lexprob.verifier import verify_program


CORPUS_DIR = Path(__file__).resolve().parent.parent / "examples" / "appellate_corpus"
SCOTUS_SLICE_DIR = Path(__file__).resolve().parent.parent / "data" / "scotus_appellate_slice"


def test_gemini_decision_extractor_schema_and_parsing():
    qs = GeminiDecisionExtractor.build_questions()
    assert qs["error_occurred"]["type"] == "noul"
    assert qs["prejudice_strength"]["type"] == "score"
    assert isinstance(qs["prejudice_strength"]["criteria"], list)
    assert len(qs["prejudice_strength"]["criteria"]) == 5
    assert qs["outcome"]["type"] == "choice"

    # Matches exact official Gemini Decisions API response schema (noul, score 0..4, choice)
    mock_answers = {
        "error_occurred": {"type": "noul", "noul": 0.96, "confidence": 0.96},
        "error_is_constitutional": {"type": "noul", "noul": 0.91, "confidence": 0.91},
        "error_is_structural": {"type": "noul", "noul": 0.04, "confidence": 0.96},
        "error_is_jurisdictional": {"type": "noul", "noul": 0.02, "confidence": 0.98},
        "move_timely_objection": {"type": "noul", "noul": 0.93, "confidence": 0.93},
        "move_affirmatively_consent": {"type": "noul", "noul": 0.03, "confidence": 0.97},
        "move_raise_in_opening_brief": {"type": "noul", "noul": 0.98, "confidence": 0.98},
        "move_raise_in_reply_brief_only": {"type": "noul", "noul": 0.01, "confidence": 0.99},
        "move_appellee_forfeits_harmlessness": {"type": "noul", "noul": 0.05, "confidence": 0.95},
        "error_obviousness": {"type": "score", "score": 3.2, "confidence": 0.84},
        "prejudice_strength": {"type": "score", "score": 3.6, "confidence": 0.88},
        "fairness_integrity_impact": {"type": "score", "score": 2.8, "confidence": 0.79},
        "government_evidence_strength": {"type": "score", "score": 1.2, "confidence": 0.81},
        "rule_category": {"type": "choice", "choice": "harmless_error_constitutional", "confidence": 0.94},
        "outcome": {"type": "choice", "choice": "reversed_remanded", "confidence": 0.97},
    }
    rec = GeminiDecisionExtractor.parse_answers(
        mock_answers, "chapman_sample.pdf", citation="Chapman v. California"
    )
    assert rec.facts["error_is_constitutional"] is True
    assert rec.facts["prejudice_strength"] == 0.9
    assert "timely_objection" in rec.moves
    assert rec.rule_category == "harmless_error_constitutional"
    assert rec.outcome == "reversed_remanded"


def test_fit_logistic_weights_moves_toward_empirical_data():
    samples = [([0.9], 1)] * 12 + [([0.1], 0)] * 12
    w, b = fit_logistic_weights(samples, prior_weights=[0.0], prior_bias=0.0, l2_strength=0.2)
    assert w[0] > 1.5
    assert b < -0.5


def test_is_judicial_opinion_and_filter_opinion_files(tmp_path: Path):
    opinion_text = (
        "Chief Justice Roberts delivered the opinion of the Court.\n\n"
        "We granted certiorari to decide whether the error affected substantial rights."
    )
    pet_brief_text = (
        "IN THE SUPREME COURT OF THE UNITED STATES\n\n"
        "BRIEF FOR THE UNITED STATES IN OPPOSITION\n\n"
        "OPINION BELOW\nThe opinion of the court of appeals is reported at 559 F.3d 607."
    )
    cert_pet_text = (
        "ON PETITION FOR A WRIT OF CERTIORARI TO THE UNITED STATES COURT OF APPEALS\n\n"
        "Petitioner respectfully requests that a writ of certiorari issue."
    )

    # Filename checks
    assert not is_judicial_opinion(opinion_text, "2008-1341.Pet.aa.txt")
    assert not is_judicial_opinion(opinion_text, "2008-0820.Resp.txt")
    assert not is_judicial_opinion(opinion_text, "smith.Br.txt")
    assert not is_judicial_opinion(opinion_text, "Government_Brief.txt")

    # Content checks
    assert not is_judicial_opinion(pet_brief_text, "mystery_doc_1.txt")
    assert not is_judicial_opinion(cert_pet_text, "mystery_doc_2.txt")
    assert is_judicial_opinion(opinion_text, "c_556_0129-01_0.txt")

    # Directory filtering
    (tmp_path / "c_556_0129-01_0.txt").write_text(opinion_text, encoding="utf-8")
    (tmp_path / "2008-1341.Pet.aa.txt").write_text(opinion_text, encoding="utf-8")
    (tmp_path / "2008-0820.Resp.txt").write_text(pet_brief_text, encoding="utf-8")
    (tmp_path / "cert_filing.txt").write_text(cert_pet_text, encoding="utf-8")

    all_files = filter_opinion_files(tmp_path, opinions_only=False)
    assert len(all_files) == 4
    opinion_files = filter_opinion_files(tmp_path, opinions_only=True)
    assert [p.name for p in opinion_files] == ["c_556_0129-01_0.txt"]

    # Real SCOTUS slice check (when available in workspace)
    if SCOTUS_SLICE_DIR.exists():
        slice_all = filter_opinion_files(SCOTUS_SLICE_DIR, opinions_only=False)
        slice_ops = filter_opinion_files(SCOTUS_SLICE_DIR, opinions_only=True)
        assert 0 < len(slice_ops) < len(slice_all)
        for p in slice_ops:
            low = p.name.lower()
            assert ".pet." not in low and ".resp" not in low and "osg__briefs" not in low


def test_ingest_appellate_corpus_end_to_end():
    records, lex_source = ingest_corpus(CORPUS_DIR, backend="offline", pack="appellate")
    assert len(records) == 16

    # Verify negation-aware extraction on key benchmark cases
    by_id = {r.case_id: r for r in records}
    assert by_id["03_us_v_puckett_plain_error_affirmed"].rule_category == "plain_error"
    assert "timely_objection" not in by_id["03_us_v_puckett_plain_error_affirmed"].moves
    assert by_id["10_kotteakos_nonconstitutional_reversed"].rule_category == "harmless_error_nonconstitutional"
    assert by_id["11_lane_nonconstitutional_affirmed"].rule_category == "harmless_error_nonconstitutional"
    assert by_id["07_chapman_constitutional_reversed"].rule_category == "harmless_error_constitutional"

    # Compiled .lex must parse and pass static verification cleanly
    prog = parse_lex(lex_source)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert len(prog.sublemmas) >= 3

    # Preserved constitutional error should have higher reversal prob than plain-error unpreserved
    smap = prog.scenario_map()
    res_chapman = evaluate_scenario(prog, smap["Preserved Constitutional Error (Chapman)"], seed=42)
    res_olano = evaluate_scenario(prog, smap["Unpreserved Error Under Plain-Error Review (Olano)"], seed=42)
    res_invited = evaluate_scenario(prog, smap["Invited Error / Affirmative Consent"], seed=42)

    p_chapman = next(o for o in res_chapman.outcomes if o.outcome == "reversed_remanded").mean
    p_olano = next(o for o in res_olano.outcomes if o.outcome == "reversed_remanded").mean
    p_waived = next(o for o in res_invited.outcomes if o.outcome == "affirmed_waived").mean

    assert p_chapman > p_olano
    assert p_waived == 1.0

    # Strict conjunctive gate invariant: forcing any Olano prong false => 0.0% reversal
    res_no_plain = evaluate_scenario(
        prog,
        smap["Unpreserved Error Under Plain-Error Review (Olano)"],
        observations={"error_is_plain": False},
        seed=42,
    )
    p_no_plain = next(o for o in res_no_plain.outcomes if o.outcome == "reversed_remanded").mean
    assert p_no_plain == 0.0

    # Preserving the error (timely_objection) must strictly improve reversal odds over plain error
    timely_sens = next(s for s in res_olano.sensitivity if s.name == "timely_objection")
    assert timely_sens.delta > 0.0


def test_ingest_contracts_pack_end_to_end(tmp_path: Path):
    (tmp_path / "case_1_enforced.md").write_text(
        "Citation: Lucy v. Zehmer, 84 S.E.2d 516 (Va. 1954)\n"
        "Outcome: enforced\n\n"
        "The parties signed a written agreement supported by definite offer, mutual acceptance, "
        "and bargained-for consideration. The contract is enforced.\n",
        encoding="utf-8",
    )
    (tmp_path / "case_2_unconscionable.md").write_text(
        "Citation: Williams v. Walker-Thomas Furniture Co., 350 F.2d 445 (D.C. Cir. 1965)\n"
        "Outcome: unenforceable_unconscionable\n\n"
        "The cross-collateralization adhesion clause exhibited severe procedural unconscionability "
        "and grossly one-sided substantive unconscionability. Held unenforceable.\n",
        encoding="utf-8",
    )
    (tmp_path / "case_3_no_consideration.md").write_text(
        "Citation: Dougherty v. Salt, 125 N.E. 94 (N.Y. 1919)\n"
        "Outcome: dismissed_no_contract\n\n"
        "A gratuitous promise lacked consideration and no contract was formed. Dismissed.\n",
        encoding="utf-8",
    )

    records, lex_source = ingest_corpus(tmp_path, backend="offline", pack="contracts")
    assert len(records) == 3

    prog = parse_lex(lex_source)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert "dismissed_no_contract" in prog.domain.outcomes

    # Observing valid_consideration = False must strictly yield dismissed_no_contract (100%)
    res_no_cons = evaluate_scenario(
        prog,
        scenario=prog.scenarios[0] if prog.scenarios else None,
        observations={"valid_consideration": False},
        seed=42,
    )
    p_dismissed = next(o for o in res_no_cons.outcomes if o.outcome == "dismissed_no_contract").mean
    assert p_dismissed == 1.0
