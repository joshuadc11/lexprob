"""Appellate Review domain pack: formalistic conjunctive skeleton over probabilistic sublemmas."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from lexprob.domains.base import (
    CaseRecord,
    DomainPack,
    _fit_beta_prior,
    ans_choice,
    ans_noul_bool,
    ans_score_norm,
    extract_quoted_line,
    fit_logistic_weights,
    parse_kv_header,
    score_from_patterns,
)


class AppellatePack(DomainPack):
    """Federal appellate review: preservation, waiver, Olano plain error, Chapman/Kotteakos harmless error."""

    name = "appellate"
    title = "Federal Appellate Review"
    description = (
        "Federal appellate review: preservation, waiver, plain error (Olano four-prong "
        "conjunctive skeleton), harmless error (Chapman/Kotteakos), and structural/jurisdictional exceptions."
    )
    outcomes = [
        "reversed_remanded",
        "affirmed_harmless",
        "affirmed_forfeited",
        "affirmed_waived",
        "dismissed_jurisdiction",
    ]
    default_domain_name = "AppellateReview"

    def decision_questions(self) -> Dict[str, Dict[str, Any]]:
        return {
            # Binary facts (noul = calibrated Yes/No)
            "error_occurred": {
                "type": "noul",
                "instructions": "Did the appellate court find or assume that the lower court committed an error?",
            },
            "error_is_constitutional": {
                "type": "noul",
                "instructions": "Is the alleged or found error a federal constitutional error (not merely statutory, evidentiary, or procedural)?",
            },
            "error_is_structural": {
                "type": "noul",
                "instructions": "Is the error a structural error defying harmless-error review (e.g., biased judge, complete denial of counsel, defective reasonable-doubt instruction)?",
            },
            "error_is_jurisdictional": {
                "type": "noul",
                "instructions": "Does the issue involve a lack of subject-matter jurisdiction or Article III standing?",
            },
            # Ordered procedural moves (noul)
            "move_timely_objection": {
                "type": "noul",
                "instructions": "Did the appellant lodge a timely, contemporaneous objection at trial preserving the issue?",
            },
            "move_affirmatively_consent": {
                "type": "noul",
                "instructions": "Did the appellant affirmatively consent to, stipulate to, or invite the challenged ruling?",
            },
            "move_raise_in_opening_brief": {
                "type": "noul",
                "instructions": "Did the appellant raise and argue the issue in the opening appellate brief?",
            },
            "move_raise_in_reply_brief_only": {
                "type": "noul",
                "instructions": "Did the appellant omit the issue from the opening brief and raise it only in a reply brief?",
            },
            "move_appellee_forfeits_harmlessness": {
                "type": "noul",
                "instructions": "Did the government/appellee fail to argue harmless error in its response brief?",
            },
            # Evaluative Olano / harmless-error sublemmas (noul)
            "sublemma_error_is_plain": {
                "type": "noul",
                "instructions": "Under Olano prong 2, was the error clear or obvious under settled law rather than subject to reasonable dispute?",
            },
            "sublemma_affects_substantial_rights": {
                "type": "noul",
                "instructions": "Under Olano prong 3 / Rule 52, did the error affect the appellant's substantial rights (reasonable probability of a different outcome)?",
            },
            "sublemma_impugns_fairness_integrity": {
                "type": "noul",
                "instructions": "Under Olano prong 4, did the error seriously affect the fairness, integrity, or public reputation of judicial proceedings?",
            },
            # Continuous standards (score rubric: 0-indexed list of 5 ordered levels)
            "error_obviousness": {
                "type": "score",
                "instructions": "How clear or obvious was the error under settled law at the time of appellate review?",
                "criteria": [
                    "Novel or unsettled question with reasonable dispute or active circuit split.",
                    "Somewhat unclear; requires analogical extension of precedent.",
                    "Moderately clear under existing circuit or Supreme Court precedent.",
                    "Clear error with minimal room for reasonable dispute.",
                    "Plain and obvious under controlling text or binding precedent.",
                ],
            },
            "prejudice_strength": {
                "type": "score",
                "instructions": "How strongly did the error prejudice the appellant's substantial rights or affect the outcome?",
                "criteria": [
                    "Minimal or cumulative impact; no reasonable probability of a different outcome.",
                    "Slight impact; unlikely to have swayed the verdict or sentence.",
                    "Moderate impact on a contested point.",
                    "Substantial impact on a key element or sentencing guideline.",
                    "Central to the defense; high probability of a different verdict or sentence.",
                ],
            },
            "fairness_integrity_impact": {
                "type": "score",
                "instructions": "How seriously does the error threaten the fairness, integrity, or public reputation of judicial proceedings?",
                "criteria": [
                    "Technical omission with no threat to judicial integrity.",
                    "Minor procedural irregularity.",
                    "Notable procedural defect.",
                    "Significant threat to fairness of the proceedings.",
                    "Serious miscarriage of justice threatening public reputation of courts.",
                ],
            },
            "government_evidence_strength": {
                "type": "score",
                "instructions": "How strong was the independent evidence supporting the judgment/conviction?",
                "criteria": [
                    "Thin circumstantial record or closely contested credibility battle.",
                    "Modest evidence with meaningful gaps.",
                    "Solid but contested evidentiary record.",
                    "Strong corroborating evidence independent of the error.",
                    "Overwhelming, uncontroverted independent evidence.",
                ],
            },
            # Discrete classifications (choice)
            "rule_category": {
                "type": "choice",
                "instructions": "Which primary doctrinal standard governed the appellate disposition?",
                "criteria": {
                    "jurisdictional_defect": "Lack of Article III standing or subject-matter jurisdiction.",
                    "waiver_bar": "Invited error, affirmative waiver, or abandonment/reply-brief waiver.",
                    "structural_error": "Structural defect requiring automatic reversal.",
                    "no_error": "Lower court committed no error.",
                    "harmless_error_constitutional": "Preserved constitutional error reviewed under Chapman.",
                    "harmless_error_nonconstitutional": "Preserved non-constitutional error reviewed under Kotteakos.",
                    "plain_error": "Forfeited/unpreserved error reviewed under Rule 52(b) / Olano.",
                },
            },
            "outcome": {
                "type": "choice",
                "instructions": "What was the appellate disposition of this issue?",
                "criteria": {
                    "reversed_remanded": "Reversed, vacated, or remanded for new trial/resentencing.",
                    "affirmed_harmless": "Affirmed because no error occurred or error was harmless.",
                    "affirmed_forfeited": "Affirmed because appellant failed plain-error review.",
                    "affirmed_waived": "Affirmed because the issue was waived, invited, or abandoned.",
                    "dismissed_jurisdiction": "Dismissed or vacated with instructions to dismiss for lack of jurisdiction.",
                },
            },
        }

    def parse_decision_answers(
        self,
        answers: Dict[str, Any],
        source_name: str,
        citation: Optional[str] = None,
    ) -> CaseRecord:
        moves: List[str] = []
        move_keys = [
            ("move_timely_objection", "timely_objection"),
            ("move_affirmatively_consent", "affirmatively_consent"),
            ("move_raise_in_opening_brief", "raise_in_opening_brief"),
            ("move_raise_in_reply_brief_only", "raise_in_reply_brief_only"),
            ("move_appellee_forfeits_harmlessness", "appellee_forfeits_harmlessness"),
        ]
        for qkey, mv_name in move_keys:
            if ans_noul_bool(answers, qkey):
                moves.append(mv_name)

        obviousness = ans_score_norm(answers, "error_obviousness")
        prejudice = ans_score_norm(answers, "prejudice_strength")
        fairness = ans_score_norm(answers, "fairness_integrity_impact")
        gov_evidence = ans_score_norm(answers, "government_evidence_strength")

        facts = {
            "error_occurred": ans_noul_bool(answers, "error_occurred"),
            "error_is_constitutional": ans_noul_bool(answers, "error_is_constitutional"),
            "error_is_structural": ans_noul_bool(answers, "error_is_structural"),
            "error_is_jurisdictional": ans_noul_bool(answers, "error_is_jurisdictional"),
            "error_obviousness": obviousness,
            "prejudice_strength": prejudice,
            "fairness_integrity_impact": fairness,
            "government_evidence_strength": gov_evidence,
        }

        rule_category = ans_choice(answers, "rule_category", "plain_error")
        outcome = ans_choice(answers, "outcome", "affirmed_harmless")
        reversed_flag = outcome == "reversed_remanded"

        sublemmas = {
            "error_is_plain": ans_noul_bool(
                answers,
                "sublemma_error_is_plain",
                default=(reversed_flag and rule_category == "plain_error") or (obviousness >= 0.6),
            ),
            "affects_substantial_rights": ans_noul_bool(
                answers,
                "sublemma_affects_substantial_rights",
                default=reversed_flag or (prejudice >= 0.65 and gov_evidence < 0.75),
            ),
            "impugns_fairness_integrity": ans_noul_bool(
                answers,
                "sublemma_impugns_fairness_integrity",
                default=(reversed_flag and rule_category == "plain_error") or (fairness >= 0.65),
            ),
        }

        case_id = Path(source_name).stem
        return CaseRecord(
            case_id=case_id,
            citation=citation or case_id.replace("_", " ").title(),
            domain=self.name,
            facts=facts,
            moves=moves,
            sublemmas=sublemmas,
            rule_category=rule_category,
            outcome=outcome,
            quote="Evaluated via Gemini Decisions API (gemini-decision-1).",
            source_file=source_name,
        )

    def extract_offline(self, text: str, source_name: str) -> CaseRecord:
        low = text.lower()
        meta = parse_kv_header(text)
        case_id = Path(source_name).stem
        citation = meta.get("citation") or meta.get("case") or case_id.replace("_", " ").title()

        # Detect moves (with negation awareness)
        moves: List[str] = []
        has_negated_obj = bool(
            re.search(
                r"(?:failed\s+to|did\s+not|without|never)\s+(?:make\s+a\s+|lodge\s+a\s+)?(?:timely|contemporaneous)\s+object",
                low,
            )
            or re.search(r"did\s+not\s+object\s+at\s+trial|without\s+objection\s+at\s+trial", low)
        )
        if not has_negated_obj and re.search(
            r"timely\s+object|contemporaneous\s+object|preserved\s+the\s+objection|preserved\s+a\s+timely\s+objection|objected\s+at\s+trial",
            low,
        ):
            moves.append("timely_objection")
        if re.search(
            r"affirmatively\s+consent|invited\s+the\s+error|expressly\s+agreed|intentionally\s+relinquished|stipulated\s+to\s+the\s+instruction",
            low,
        ):
            moves.append("affirmatively_consent")
        if re.search(
            r"opening\s+brief|raised\s+on\s+appeal|briefed\s+the\s+issue", low
        ) and not re.search(
            r"reply\s+brief\s+only|first\s+time\s+in\s+(?:his|her|its|the)\s+reply\s+brief", low
        ):
            moves.append("raise_in_opening_brief")
        if re.search(
            r"reply\s+brief\s+only|first\s+time\s+in\s+(?:his|her|its|the)\s+reply\s+brief|failed\s+to\s+raise.*opening\s+brief",
            low,
        ):
            moves.append("raise_in_reply_brief_only")
        if re.search(r"government\s+failed\s+to\s+argue\s+harmless|waived\s+harmless[\s-]error", low):
            moves.append("appellee_forfeits_harmlessness")

        # Detect binary facts
        error_occurred = not bool(
            re.search(r"no\s+error\s+occurred|district\s+court\s+did\s+not\s+err|committed\s+no\s+error", low)
        )
        is_jurisdictional = bool(
            re.search(
                r"subject[\s-]matter\s+jurisdiction|lacked\s+jurisdiction|article\s+iii\s+standing|jurisdictional\s+defect",
                low,
            )
        )
        is_structural = bool(
            re.search(
                r"structural\s+error|defies\s+harmless[\s-]error|complete\s+denial\s+of\s+counsel|biased\s+trial\s+judge|defective\s+reasonable[\s-]doubt",
                low,
            )
        )
        is_constitutional = is_structural or bool(
            re.search(
                r"(?<!non-)(?<!non\s)constitutional\s+error|sixth\s+amendment|fifth\s+amendment|fourth\s+amendment|confrontation\s+clause|due\s+process|chapman",
                low,
            )
        )

        obviousness = score_from_patterns(
            low,
            meta,
            "error_obviousness",
            r"plain\s+and\s+obvious|settled\s+circuit\s+precedent|squarely\s+foreclosed|clear\s+under\s+existing\s+law|text\s+of\s+the\s+rule",
            r"subject\s+to\s+reasonable\s+dispute|unsettled\s+question|circuit\s+split|not\s+plain\s+or\s+obvious|novel\s+issue",
            0.55,
        )
        prejudice = score_from_patterns(
            low,
            meta,
            "prejudice_strength",
            r"substantial\s+and\s+injurious|reasonable\s+probability\s+of\s+a\s+different\s+outcome|central\s+to\s+the\s+defense|gravely\s+prejudiced|affected\s+substantial\s+rights",
            r"did\s+not\s+affect\s+substantial\s+rights|no\s+reasonable\s+probability|minimal\s+prejudice|cumulative\s+of\s+other\s+testimony|marginal\s+impact",
            0.50,
        )
        fairness = score_from_patterns(
            low,
            meta,
            "fairness_integrity_impact",
            r"seriously\s+affects?\s+the\s+fairness|public\s+reputation\s+of\s+judicial\s+proceedings|miscarriage\s+of\s+justice",
            r"does\s+not\s+impugn\s+the\s+fairness|no\s+threat\s+to\s+judicial\s+integrity|technical\s+omission",
            0.45,
        )
        gov_evidence = score_from_patterns(
            low,
            meta,
            "government_evidence_strength",
            r"overwhelming\s+evidence|ironclad\s+proof|multiple\s+eyewitnesses\s+and\s+video|compelling\s+independent\s+evidence|uncontroverted\s+evidence",
            r"closely\s+contested|thin\s+circumstantial\s+evidence|credibility\s+battle|weak\s+case|razor[\s-]thin\s+record",
            0.50,
        )

        # Detect outcome
        outcome_raw = meta.get("outcome", "").lower()
        if outcome_raw in set(self.outcomes):
            outcome = outcome_raw
        elif re.search(
            r"dismissed\s+for\s+lack\s+of\s+jurisdiction|vacate\s+and\s+remand\s+with\s+instructions\s+to\s+dismiss",
            low,
        ):
            outcome = "dismissed_jurisdiction"
        elif re.search(
            r"reversed\s+and\s+remanded|vacated\s+and\s+remanded|we\s+reverse|new\s+trial\s+is\s+required",
            low,
        ):
            outcome = "reversed_remanded"
        elif re.search(
            r"waived\s+review|invited[\s-]error\s+doctrine\s+bars|deemed\s+waived|abandoned\s+on\s+appeal",
            low,
        ):
            outcome = "affirmed_waived"
        elif re.search(r"fails\s+plain[\s-]error|forfeited|cannot\s+satisfy\s+olano", low):
            outcome = "affirmed_forfeited"
        else:
            outcome = "affirmed_harmless"

        # Determine rule category
        if is_jurisdictional:
            rule_category = "jurisdictional_defect"
        elif "affirmatively_consent" in moves or (
            "raise_in_reply_brief_only" in moves and "raise_in_opening_brief" not in moves
        ):
            rule_category = "waiver_bar"
        elif is_structural and error_occurred:
            rule_category = "structural_error"
        elif not error_occurred:
            rule_category = "no_error"
        elif "timely_objection" in moves:
            rule_category = (
                "harmless_error_constitutional"
                if is_constitutional
                else "harmless_error_nonconstitutional"
            )
        else:
            rule_category = "plain_error"

        reversed_flag = outcome == "reversed_remanded"
        sublemmas = {
            "error_is_plain": (reversed_flag and rule_category == "plain_error") or (obviousness >= 0.6),
            "affects_substantial_rights": (
                reversed_flag
                if rule_category in ("plain_error", "harmless_error_nonconstitutional", "harmless_error_constitutional")
                else (prejudice >= 0.65 and gov_evidence < 0.75)
            ),
            "impugns_fairness_integrity": (
                (reversed_flag and rule_category == "plain_error") or (fairness >= 0.65)
            ),
        }

        return CaseRecord(
            case_id=case_id,
            citation=citation,
            domain=self.name,
            facts={
                "error_occurred": error_occurred,
                "error_is_constitutional": is_constitutional,
                "error_is_structural": is_structural,
                "error_is_jurisdictional": is_jurisdictional,
                "error_obviousness": round(obviousness, 3),
                "prejudice_strength": round(prejudice, 3),
                "fairness_integrity_impact": round(fairness, 3),
                "government_evidence_strength": round(gov_evidence, 3),
            },
            moves=moves,
            sublemmas=sublemmas,
            rule_category=rule_category,
            outcome=outcome,
            quote=extract_quoted_line(text),
            source_file=source_name,
        )

    def compile_lex(
        self,
        records: List[CaseRecord],
        domain_name: Optional[str] = None,
    ) -> str:
        dom = domain_name or self.default_domain_name
        n_total = len(records)

        def bool_prior(key: str, default: float) -> float:
            vals = [bool(r.facts[key]) for r in records if key in r.facts]
            if not vals:
                return default
            return round((sum(vals) + 1.0) / (len(vals) + 2.0), 3)

        def float_beta(key: str) -> Tuple[float, float]:
            vals = [float(r.facts[key]) for r in records if key in r.facts]
            return _fit_beta_prior(vals)

        p_err = bool_prior("error_occurred", 0.75)
        p_const = bool_prior("error_is_constitutional", 0.35)
        p_struct = bool_prior("error_is_structural", 0.10)
        p_juris = bool_prior("error_is_jurisdictional", 0.08)

        obv_a, obv_b = float_beta("error_obviousness")
        prej_a, prej_b = float_beta("prejudice_strength")
        fair_a, fair_b = float_beta("fairness_integrity_impact")
        ev_a, ev_b = float_beta("government_evidence_strength")

        by_cat: Dict[str, List[CaseRecord]] = defaultdict(list)
        for r in records:
            by_cat[r.rule_category].append(r)

        def cites_for(cat: str, primary: List[str]) -> str:
            """Always lead with settled pinpoint primary authority, followed by empirical corpus citations."""
            seen = set(primary)
            combined = list(primary)
            for r in by_cat.get(cat, []):
                if r.citation and r.citation not in seen:
                    seen.add(r.citation)
                    combined.append(r.citation)
                if len(combined) >= 6:
                    break
            return "[" + ", ".join(json.dumps(c, ensure_ascii=False) for c in combined) + "]"

        plain_recs = by_cat.get("plain_error", [])
        chapman_recs = by_cat.get("harmless_error_constitutional", [])
        kotteakos_recs = by_cat.get("harmless_error_nonconstitutional", [])

        # 1) Sublemma: error_is_plain (Olano Prong 2)
        plain_obv_samples = [
            (
                [float(r.facts.get("error_obviousness", 0.5))],
                1 if r.sublemmas.get("error_is_plain", float(r.facts.get("error_obviousness", 0.5)) >= 0.6) else 0,
            )
            for r in plain_recs
        ]
        obv_w, obv_bias = fit_logistic_weights(
            plain_obv_samples, prior_weights=[3.2], prior_bias=-1.6
        )

        # 2) Sublemma: affects_substantial_rights (Olano Prong 3 & Kotteakos)
        prej_recs = plain_recs + kotteakos_recs
        prej_samples = [
            (
                [
                    float(r.facts.get("prejudice_strength", 0.5)),
                    float(r.facts.get("government_evidence_strength", 0.5)),
                ],
                1
                if r.sublemmas.get("affects_substantial_rights", r.outcome == "reversed_remanded")
                else 0,
            )
            for r in prej_recs
        ]
        prej_w, prej_bias = fit_logistic_weights(
            prej_samples, prior_weights=[2.6, -2.2], prior_bias=-0.15
        )

        # 3) Sublemma: impugns_fairness_integrity (Olano Prong 4)
        fair_samples = [
            (
                [
                    float(r.facts.get("fairness_integrity_impact", 0.5)),
                    float(r.facts.get("prejudice_strength", 0.5)),
                ],
                1
                if r.sublemmas.get("impugns_fairness_integrity", r.outcome == "reversed_remanded")
                else 0,
            )
            for r in plain_recs
        ]
        fair_w, fair_bias = fit_logistic_weights(
            fair_samples, prior_weights=[2.2, 1.2], prior_bias=-1.7
        )

        # 4) Sublemma: chapman_not_harmless (Preserved Constitutional Error)
        chapman_samples = [
            (
                [
                    float(r.facts.get("prejudice_strength", 0.5)),
                    float(r.facts.get("government_evidence_strength", 0.5)),
                ],
                1 if r.outcome == "reversed_remanded" else 0,
            )
            for r in chapman_recs
        ]
        chapman_w, chapman_bias = fit_logistic_weights(
            chapman_samples, prior_weights=[2.6, -2.2], prior_bias=0.65
        )

        n_juris = max(1, len(by_cat.get("jurisdictional_defect", [])))
        n_no_err = max(1, len(by_cat.get("no_error", [])))
        n_struct = max(1, len(by_cat.get("structural_error", [])))
        n_waiver = max(1, len(by_cat.get("waiver_bar", [])))
        n_chapman = max(1, len(chapman_recs))
        n_kotteakos = max(1, len(kotteakos_recs))
        n_plain = max(1, len(plain_recs))
        n_prej = max(1, len(prej_recs))

        all_lower_rules = (
            "waiver_bar, no_error_found, structural_error_rule, harmlessness_waived_by_appellee, "
            "harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, "
            "harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, "
            "plain_error_reversal, plain_error_forfeited"
        )
        post_waiver_rules = (
            "no_error_found, structural_error_rule, harmlessness_waived_by_appellee, "
            "harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, "
            "harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, "
            "plain_error_reversal, plain_error_forfeited"
        )
        post_no_error_rules = (
            "structural_error_rule, harmlessness_waived_by_appellee, "
            "harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, "
            "harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, "
            "plain_error_reversal, plain_error_forfeited"
        )
        post_structural_rules = (
            "harmlessness_waived_by_appellee, "
            "harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, "
            "harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, "
            "plain_error_reversal, plain_error_forfeited"
        )
        harmless_rules = (
            "harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, "
            "harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed"
        )

        lines = [
            f"// Auto-compiled by lexprob (pack: appellate) from {n_total} legal documents.",
            "// Doctrinally authored skeleton: procedural moves, defeasible overrides, and conjunctive gates (settled primary authority).",
            "// Empirically calibrated leaves: exogenous fact priors and evaluative sublemma weights (MAP logistic fit over corpus).",
            "",
            f"domain {dom} {{",
            '  jurisdiction: "us.supreme"',
            f'  description: "{self.description}"',
            "  outcomes: [reversed_remanded, affirmed_harmless, affirmed_forfeited, affirmed_waived, dismissed_jurisdiction]",
            "  default_outcome: affirmed_harmless",
            "}",
            "",
            "// --- Exogenous Facts (Empirical Corpus Priors) ---",
            f"fact error_occurred: bool ~ bernoulli({p_err})",
            f"fact error_is_constitutional: bool ~ bernoulli({p_const})",
            f"fact error_is_structural: bool ~ bernoulli({p_struct})",
            f"fact error_is_jurisdictional: bool ~ bernoulli({p_juris})",
            f"fact error_obviousness: float ~ beta({obv_a}, {obv_b})",
            f"fact prejudice_strength: float ~ beta({prej_a}, {prej_b})",
            f"fact fairness_integrity_impact: float ~ beta({fair_a}, {fair_b})",
            f"fact government_evidence_strength: float ~ beta({ev_a}, {ev_b})",
            "",
            "// --- Procedural State ---",
            "state preserved: bool = false",
            "state waived: bool = false",
            "state invited_error: bool = false",
            "state briefed_on_appeal: bool = false",
            "state raised_in_reply_only: bool = false",
            "state harmlessness_forfeited: bool = false",
            "",
            "// --- Ordered Procedural Moves (Settled Primary Authority) ---",
            "move timely_objection {",
            "  actor: appellant",
            '  jurisdiction: "us.supreme"',
            '  description: "Appellant lodges a contemporaneous, specific objection on the record at trial, preserving ordinary appellate review."',
            "  sets: { preserved = true }",
            '  cite: ["Fed. R. Evid. 103(a)(1)", "Fed. R. Crim. P. 51(b)", "Puckett v. United States, 556 U.S. 129, 134 (2009)"]',
            "}",
            "",
            "move affirmatively_consent {",
            "  actor: appellant",
            '  jurisdiction: "us.supreme"',
            '  description: "Appellant intentionally relinquishes a known right or invites the challenged ruling, extinguishing appellate review."',
            "  sets: { waived = true, invited_error = true, preserved = false }",
            '  cite: ["United States v. Olano, 507 U.S. 725, 733 (1993)", "Johnson v. Zerbst, 304 U.S. 458, 464 (1938)"]',
            "}",
            "",
            "move raise_in_opening_brief {",
            "  actor: appellant",
            '  jurisdiction: "us.supreme"',
            '  description: "Appellant squarely presents and argues the issue with authority in the opening appellate brief."',
            "  sets: { briefed_on_appeal = true }",
            '  cite: ["Fed. R. App. P. 28(a)(8)(A)"]',
            "}",
            "",
            "move raise_in_reply_brief_only {",
            "  actor: appellant",
            '  jurisdiction: "us.fed.cir11"',
            '  description: "Appellant omits the issue from the opening brief and raises it for the first time in reply, abandoning the claim."',
            "  precondition: not briefed_on_appeal",
            "  sets: { raised_in_reply_only = true, waived = true }",
            '  cite: ["Fed. R. App. P. 28(a)(8)(A)", "United States v. Levy, 379 F.3d 1241, 1244 (11th Cir. 2004)"]',
            "}",
            "",
            "move appellee_forfeits_harmlessness {",
            "  actor: appellee",
            '  jurisdiction: "us.fed.cir7"',
            '  description: "Government or appellee fails to raise harmless error in its response brief, forfeiting harmlessness absent discretionary sua sponte review."',
            "  sets: { harmlessness_forfeited = true }",
            '  cite: ["United States v. Giovannetti, 928 F.2d 225, 226 (7th Cir. 1991)"]',
            "}",
            "",
            "// --- Calibrated Probabilistic Sublemmas (Evaluative Leaf Predicates) ---",
            "sublemma error_is_plain {",
            '  jurisdiction: "us.supreme"',
            '  description: "Olano Prong 2: whether the error is clear or obvious under settled law rather than subject to reasonable dispute."',
            "  weigh: {",
            f"    {obv_w[0]} * error_obviousness,",
            f"    bias: {obv_bias}",
            "  } -> logistic",
            f"  n_cases: {n_plain}",
            f"  cite: {cites_for('plain_error', ['Fed. R. Crim. P. 52(b)', 'United States v. Olano, 507 U.S. 725, 734 (1993)', 'Henderson v. United States, 568 U.S. 266, 273 (2013)'])}",
            "}",
            "",
            "sublemma affects_substantial_rights {",
            '  jurisdiction: "us.supreme"',
            '  description: "Olano Prong 3 / Kotteakos standard: whether the error affected substantial rights (reasonable probability of a different outcome)."',
            "  weigh: {",
            f"    {prej_w[0]} * prejudice_strength,",
            f"    {prej_w[1]} * government_evidence_strength,",
            f"    bias: {prej_bias}",
            "  } -> logistic",
            f"  n_cases: {n_prej}",
            f"  cite: {cites_for('harmless_error_nonconstitutional', ['Fed. R. Crim. P. 52(a)-(b)', 'Kotteakos v. United States, 328 U.S. 750, 776 (1946)', 'United States v. Dominguez Benitez, 542 U.S. 74, 81-82 (2004)'])}",
            "}",
            "",
            "sublemma impugns_fairness_integrity {",
            '  jurisdiction: "us.supreme"',
            '  description: "Olano Prong 4: whether the error seriously affects the fairness, integrity, or public reputation of judicial proceedings."',
            "  weigh: {",
            f"    {fair_w[0]} * fairness_integrity_impact,",
            f"    {fair_w[1]} * prejudice_strength,",
            f"    bias: {fair_bias}",
            "  } -> logistic",
            f"  n_cases: {n_plain}",
            f"  cite: {cites_for('plain_error', ['United States v. Olano, 507 U.S. 725, 736 (1993)', 'Rosales-Mireles v. United States, 585 U.S. 129, 135 (2018)'])}",
            "}",
            "",
            "sublemma chapman_not_harmless {",
            '  jurisdiction: "us.supreme"',
            '  description: "Chapman standard: whether the government fails to prove a preserved constitutional error harmless beyond a reasonable doubt."',
            "  weigh: {",
            f"    {chapman_w[0]} * prejudice_strength,",
            f"    {chapman_w[1]} * government_evidence_strength,",
            f"    bias: {chapman_bias}",
            "  } -> logistic",
            f"  n_cases: {n_chapman}",
            f"  cite: {cites_for('harmless_error_constitutional', ['Chapman v. California, 386 U.S. 18, 24 (1967)', 'Neder v. United States, 527 U.S. 1, 15 (1999)'])}",
            "}",
            "",
            "// --- Gaussian-Copula Leaf Sublemma Correlation (Rosales-Mireles) ---",
            "correlate {",
            "  affects_substantial_rights,",
            "  impugns_fairness_integrity,",
            "  rho: 0.60,",
            '  cite: ["Rosales-Mireles v. United States, 585 U.S. 129, 137-39 (2018)"]',
            "}",
            "",
            "// --- Formalistic Deductive Skeleton (Deterministic Overrides & Conjunctive Gates) ---",
            f"rule jurisdictional_defect overrides {all_lower_rules} {{",
            '  jurisdiction: "us.const"',
            '  description: "Lack of Article III standing or subject-matter jurisdiction is non-waivable and mandates dismissal regardless of preservation."',
            "  when: error_occurred and error_is_jurisdictional",
            "  yields: dismissed_jurisdiction",
            f"  n_cases: {n_juris}",
            '  cite: ["U.S. Const. art. III, § 2", "Steel Co. v. Citizens for a Better Environment, 523 U.S. 83, 94-95 (1998)"]',
            "}",
            "",
            f"rule waiver_bar overrides {post_waiver_rules} {{",
            '  jurisdiction: "us.supreme"',
            '  description: "Intentional waiver, invited error, or failure to raise an issue in the opening brief bars appellate relief."',
            "  when: waived or invited_error or (not briefed_on_appeal)",
            "  yields: affirmed_waived",
            f"  n_cases: {n_waiver}",
            '  cite: ["United States v. Olano, 507 U.S. 725, 733 (1993)", "Fed. R. App. P. 28(a)(8)(A)"]',
            "}",
            "",
            f"rule no_error_found overrides {post_no_error_rules} {{",
            '  jurisdiction: "us.supreme"',
            '  description: "Where the lower court committed no legal error, the judgment must be affirmed."',
            "  when: not error_occurred",
            "  yields: affirmed_harmless",
            f"  n_cases: {n_no_err}",
            '  cite: ["Fed. R. Crim. P. 52(a)", "United States v. Olano, 507 U.S. 725, 732-33 (1993)"]',
            "}",
            "",
            f"rule structural_error_rule overrides {post_structural_rules} {{",
            '  jurisdiction: "us.supreme"',
            '  description: "Preserved structural defects affecting the framework of the trial require automatic reversal without harmless-error analysis."',
            "  when: error_occurred and error_is_structural and preserved and briefed_on_appeal",
            "  yields: reversed_remanded",
            f"  n_cases: {n_struct}",
            '  cite: ["Arizona v. Fulminante, 499 U.S. 279, 309-10 (1991)", "Weaver v. Massachusetts, 582 U.S. 286, 294-95 (2017)"]',
            "}",
            "",
            f"rule harmlessness_waived_by_appellee overrides {harmless_rules} {{",
            '  jurisdiction: "us.supreme"',
            '  description: "Under the party-presentation principle, when the government forfeits harmless-error argument on a preserved error, courts ordinarily reverse unless harmlessness is obvious sua sponte."',
            "  when: error_occurred and preserved and briefed_on_appeal and harmlessness_forfeited",
            "  prob: 0.82",
            "  yields: reversed_remanded else: affirmed_harmless",
            "  n_cases: 5",
            '  cite: ["United States v. Sineneng-Smith, 590 U.S. 371, 375 (2020)", "United States v. Giovannetti, 928 F.2d 225, 226-27 (7th Cir. 1991)"]',
            "}",
            "",
            "rule harmless_error_constitutional_reversal overrides harmless_error_constitutional_affirmed {",
            '  jurisdiction: "us.supreme"',
            '  description: "Preserved constitutional error requires reversal unless proved harmless beyond a reasonable doubt."',
            "  when: error_occurred and preserved and briefed_on_appeal and error_is_constitutional and (affects_substantial_rights or chapman_not_harmless)",
            "  yields: reversed_remanded",
            f"  n_cases: {n_chapman}",
            '  cite: ["Chapman v. California, 386 U.S. 18, 24 (1967)", "28 U.S.C. § 2111"]',
            "}",
            "",
            "rule harmless_error_constitutional_affirmed {",
            '  jurisdiction: "us.supreme"',
            '  description: "Preserved constitutional error proved harmless beyond a reasonable doubt is affirmed."',
            "  when: error_occurred and preserved and briefed_on_appeal and error_is_constitutional",
            "  yields: affirmed_harmless",
            f"  n_cases: {n_chapman}",
            '  cite: ["Chapman v. California, 386 U.S. 18, 24 (1967)", "Fed. R. Crim. P. 52(a)"]',
            "}",
            "",
            "rule harmless_error_nonconstitutional_reversal overrides harmless_error_nonconstitutional_affirmed {",
            '  jurisdiction: "us.supreme"',
            '  description: "Preserved non-constitutional error requires reversal when it had a substantial and injurious effect on substantial rights."',
            "  when: error_occurred and preserved and briefed_on_appeal and not error_is_constitutional and affects_substantial_rights",
            "  yields: reversed_remanded",
            f"  n_cases: {n_kotteakos}",
            '  cite: ["Kotteakos v. United States, 328 U.S. 750, 776 (1946)", "Fed. R. Crim. P. 52(a)", "28 U.S.C. § 2111"]',
            "}",
            "",
            "rule harmless_error_nonconstitutional_affirmed {",
            '  jurisdiction: "us.supreme"',
            '  description: "Preserved non-constitutional error that did not affect substantial rights must be disregarded as harmless."',
            "  when: error_occurred and preserved and briefed_on_appeal and not error_is_constitutional",
            "  yields: affirmed_harmless",
            f"  n_cases: {n_kotteakos}",
            '  cite: ["Kotteakos v. United States, 328 U.S. 750, 776 (1946)", "Fed. R. Crim. P. 52(a)"]',
            "}",
            "",
            "// Strict Four-Prong Conjunctive Gate for Plain Error (Olano)",
            "rule plain_error_reversal overrides plain_error_forfeited {",
            '  jurisdiction: "us.supreme"',
            '  description: "Forfeited error warrants reversal only if all four Olano prongs hold conjunctively: error, plainness, substantial-rights prejudice, and fairness/integrity impact."',
            "  when: error_occurred and not preserved and not waived and briefed_on_appeal and error_is_plain and affects_substantial_rights and impugns_fairness_integrity",
            "  yields: reversed_remanded",
            f"  n_cases: {n_plain}",
            '  cite: ["Fed. R. Crim. P. 52(b)", "United States v. Olano, 507 U.S. 725, 732-36 (1993)", "Puckett v. United States, 556 U.S. 129, 135 (2009)"]',
            "}",
            "",
            "rule plain_error_forfeited {",
            '  jurisdiction: "us.supreme"',
            '  description: "Forfeited error that fails any single Olano prong is affirmed as forfeited."',
            "  when: error_occurred and not preserved and not waived and briefed_on_appeal",
            "  yields: affirmed_forfeited",
            f"  n_cases: {n_plain}",
            '  cite: ["Fed. R. Crim. P. 52(b)", "United States v. Olano, 507 U.S. 725, 732-36 (1993)"]',
            "}",
            "",
            "// --- Default Scenarios ---",
            'scenario "Preserved Constitutional Error (Chapman)" {',
            "  observe: {",
            "    error_occurred = true,",
            "    error_is_constitutional = true,",
            "    error_is_structural = false,",
            "    error_is_jurisdictional = false",
            "  }",
            "  moves: [timely_objection, raise_in_opening_brief]",
            "}",
            "",
            'scenario "Unpreserved Error Under Plain-Error Review (Olano)" {',
            "  observe: {",
            "    error_occurred = true,",
            "    error_is_constitutional = false,",
            "    error_is_structural = false,",
            "    error_is_jurisdictional = false,",
            "    error_obviousness = 0.80",
            "  }",
            "  moves: [raise_in_opening_brief]",
            "}",
            "",
            'scenario "Invited Error / Affirmative Consent" {',
            "  observe: {",
            "    error_occurred = true,",
            "    error_is_jurisdictional = false",
            "  }",
            "  moves: [affirmatively_consent, raise_in_opening_brief]",
            "}",
            "",
        ]
        return "\n".join(lines)
