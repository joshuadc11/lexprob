"""Contract Formation & Unconscionability domain pack proving multi-domain generalizability."""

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


class ContractsPack(DomainPack):
    """Contract formation (offer/acceptance/consideration), fraud & ratification, and unconscionability."""

    name = "contracts"
    title = "Contract Formation & Unconscionability"
    description = (
        "Contract formation (strict conjunctive offer, acceptance, and consideration skeleton), "
        "fraudulent inducement and ratification overrides, and procedural/substantive unconscionability balancing."
    )
    outcomes = [
        "enforced",
        "voidable_rescinded",
        "unenforceable_unconscionable",
        "dismissed_no_contract",
    ]
    default_domain_name = "ContractFormation"

    def decision_questions(self) -> Dict[str, Dict[str, Any]]:
        return {
            # Binary facts (noul)
            "material_misrepresentation": {
                "type": "noul",
                "instructions": "Did one party make a fraudulent or material misrepresentation inducing the other party's assent?",
            },
            # Transactional & procedural moves (noul)
            "move_sign_written_agreement": {
                "type": "noul",
                "instructions": "Did the parties sign or execute a written agreement?",
            },
            "move_assert_fraud_defense": {
                "type": "noul",
                "instructions": "Did the defending party assert fraud or fraudulent inducement as a defense or ground for rescission?",
            },
            "move_assert_unconscionability_defense": {
                "type": "noul",
                "instructions": "Did the defending party challenge the agreement or clause as unconscionable?",
            },
            "move_ratify_after_discovery": {
                "type": "noul",
                "instructions": "Did the allegedly defrauded party affirm or ratify the contract after discovering the misrepresentation?",
            },
            # Formation sublemmas (noul)
            "sublemma_valid_offer": {
                "type": "noul",
                "instructions": "Did the offeror manifest a definite willingness to enter a bargain creating a power of acceptance?",
            },
            "sublemma_valid_acceptance": {
                "type": "noul",
                "instructions": "Did the offeree manifest unqualified mutual assent to the terms of the offer?",
            },
            "sublemma_valid_consideration": {
                "type": "noul",
                "instructions": "Was the promise supported by bargained-for legal consideration rather than a gratuitous or illusory promise?",
            },
            # Continuous standards (score rubric: 0-indexed list of 5 ordered levels)
            "offer_definiteness": {
                "type": "score",
                "instructions": "How definite and certain were the essential terms of the putative offer?",
                "criteria": [
                    "Mere preliminary negotiation, jest, or vague expression with no definite terms.",
                    "Missing multiple material terms needed to determine breach or remedy.",
                    "Moderately definite terms with minor gaps fillable by custom.",
                    "Clear and specific essential terms manifesting intent to be bound.",
                    "Unambiguous, complete written or oral offer stating all material terms.",
                ],
            },
            "mutual_assent_clarity": {
                "type": "score",
                "instructions": "How clearly did the offeree manifest objective assent to the offer?",
                "criteria": [
                    "No assent, rejection, or silent non-response without duty to speak.",
                    "Ambiguous conduct or counteroffer altering material terms.",
                    "Partial or implied assent through preliminary performance.",
                    "Clear outward manifestation of acceptance by word or performance.",
                    "Express, unqualified acceptance (e.g., signed writing or explicit agreement).",
                ],
            },
            "bargained_for_exchange": {
                "type": "score",
                "instructions": "How clearly was the promise supported by a bargained-for exchange of legal value?",
                "criteria": [
                    "Gratuitous gift promise, past consideration, or illusory promise.",
                    "Nominal or preexisting-duty promise with minimal legal detriment.",
                    "Modest mutual obligation or forbearance with some ambiguity.",
                    "Clear reciprocal promise or forbearance induced by the exchange.",
                    "Unquestionable bilateral bargained-for exchange of substantial value.",
                ],
            },
            "procedural_unconscionability": {
                "type": "score",
                "instructions": "How severe was the procedural unconscionability (oppression, surprise, adhesion, hidden terms, unequal bargaining power)?",
                "criteria": [
                    "Arm's-length negotiation between sophisticated parties with counsel.",
                    "Standard terms with meaningful opportunity to read and negotiate.",
                    "Take-it-or-leave-it form contract with clear, conspicuous disclosures.",
                    "Contract of adhesion with sharp bargaining disparity or fine-print surprise.",
                    "Extreme oppression, hidden oppressive terms, or absence of meaningful choice.",
                ],
            },
            "substantive_unconscionability": {
                "type": "score",
                "instructions": "How harsh, one-sided, or commercially unreasonable were the substantive contract terms?",
                "criteria": [
                    "Balanced, commercially standard allocation of rights and remedies.",
                    "Slightly favorable to drafter but well within commercial norms.",
                    "Moderately asymmetric remedies or fee-shifting provisions.",
                    "Harshly one-sided terms stripping key statutory or judicial remedies.",
                    "Shock-the-conscience terms (e.g., cross-collateralization, gross price disparity, non-mutual arbitration).",
                ],
            },
            # Discrete classifications (choice)
            "rule_category": {
                "type": "choice",
                "instructions": "Which primary contract doctrine governed the court's disposition?",
                "criteria": {
                    "no_contract": "No contract formed due to lack of offer, acceptance, or consideration.",
                    "fraud_rescission": "Contract voidable and rescinded due to fraudulent misrepresentation.",
                    "fraud_ratified": "Defrauded party ratified the contract after discovering the fraud.",
                    "unconscionability": "Contract or clause evaluated under procedural/substantive unconscionability.",
                    "enforced": "Valid contract formed with no successful defense; enforced as written.",
                },
            },
            "outcome": {
                "type": "choice",
                "instructions": "What was the court's disposition of the contract dispute?",
                "criteria": {
                    "enforced": "Contract enforced as valid and binding.",
                    "voidable_rescinded": "Contract rescinded or avoided due to fraud or misrepresentation.",
                    "unenforceable_unconscionable": "Contract or challenged term held unenforceable as unconscionable.",
                    "dismissed_no_contract": "Claim dismissed because no valid contract was ever formed.",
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
            ("move_sign_written_agreement", "sign_written_agreement"),
            ("move_assert_fraud_defense", "assert_fraud_defense"),
            ("move_assert_unconscionability_defense", "assert_unconscionability_defense"),
            ("move_ratify_after_discovery", "ratify_after_discovery"),
        ]
        for qkey, mv_name in move_keys:
            if ans_noul_bool(answers, qkey):
                moves.append(mv_name)

        offer_def = ans_score_norm(answers, "offer_definiteness")
        assent_cl = ans_score_norm(answers, "mutual_assent_clarity")
        consid_ex = ans_score_norm(answers, "bargained_for_exchange")
        proc_u = ans_score_norm(answers, "procedural_unconscionability")
        subst_u = ans_score_norm(answers, "substantive_unconscionability")
        misrep = ans_noul_bool(answers, "material_misrepresentation")

        facts = {
            "offer_definiteness": offer_def,
            "mutual_assent_clarity": assent_cl,
            "bargained_for_exchange": consid_ex,
            "material_misrepresentation": misrep,
            "procedural_unconscionability": proc_u,
            "substantive_unconscionability": subst_u,
        }

        rule_category = ans_choice(answers, "rule_category", "enforced")
        outcome = ans_choice(answers, "outcome", "enforced")
        formed = outcome != "dismissed_no_contract"

        sublemmas = {
            "valid_offer": ans_noul_bool(
                answers, "sublemma_valid_offer", default=formed or (offer_def >= 0.55)
            ),
            "valid_acceptance": ans_noul_bool(
                answers, "sublemma_valid_acceptance", default=formed or (assent_cl >= 0.55)
            ),
            "valid_consideration": ans_noul_bool(
                answers, "sublemma_valid_consideration", default=formed or (consid_ex >= 0.55)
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

        moves: List[str] = []
        if re.search(r"signed\s+(?:the\s+)?(?:written\s+)?(?:agreement|contract)|written\s+contract|executed\s+the\s+agreement", low):
            moves.append("sign_written_agreement")
        if re.search(r"fraudulent\s+inducement|asserted\s+fraud|defense\s+of\s+fraud|material\s+misrepresentation|rescission\s+for\s+fraud", low):
            moves.append("assert_fraud_defense")
        if re.search(r"unconscionab|adhesion\s+contract|u\.c\.c\.\s*§?\s*2-302|walker-thomas|armendariz", low):
            moves.append("assert_unconscionability_defense")
        if re.search(r"ratified\s+the\s+contract|affirmed\s+the\s+agreement\s+after\s+discover|ratification\s+after\s+discovery", low):
            moves.append("ratify_after_discovery")

        misrep = bool(
            re.search(r"fraudulent\s+misrepresentation|material\s+misrepresentation|knowingly\s+false\s+representation|fraud\s+in\s+the\s+inducement", low)
            and not re.search(r"no\s+(?:material\s+)?misrepresentation|no\s+fraud\s+occurred", low)
        )

        offer_def = score_from_patterns(
            low,
            meta,
            "offer_definiteness",
            r"definite\s+(?:and\s+certain\s+)?offer|clear\s+essential\s+terms|valid\s+offer",
            r"no\s+valid\s+offer|preliminary\s+negotiation|too\s+indefinite|mere\s+invitation\s+to\s+deal|lack\s+of\s+offer",
            0.75,
        )
        assent_cl = score_from_patterns(
            low,
            meta,
            "mutual_assent_clarity",
            r"mutual\s+assent|unqualified\s+acceptance|valid\s+acceptance|meeting\s+of\s+the\s+minds",
            r"no\s+mutual\s+assent|failed\s+to\s+accept|rejected\s+the\s+offer|counteroffer\s+terminated|lack\s+of\s+acceptance",
            0.75,
        )
        consid_ex = score_from_patterns(
            low,
            meta,
            "bargained_for_exchange",
            r"bargained[\s-]for\s+exchange|sufficient\s+consideration|legal\s+detriment|supported\s+by\s+consideration",
            r"lack\s+of\s+consideration|without\s+consideration|gratuitous\s+promise|illusory\s+promise|past\s+consideration|no\s+consideration",
            0.75,
        )
        proc_u = score_from_patterns(
            low,
            meta,
            "procedural_unconscionability",
            r"contract\s+of\s+adhesion|absence\s+of\s+meaningful\s+choice|unequal\s+bargaining\s+power|hidden\s+in\s+fine\s+print|oppression\s+and\s+surprise",
            r"arm'?s[\s-]length\s+negotiation|sophisticated\s+parties|meaningful\s+choice|no\s+procedural\s+unconscionability",
            0.40,
        )
        subst_u = score_from_patterns(
            low,
            meta,
            "substantive_unconscionability",
            r"unreasonably\s+favorable|overly\s+harsh|shock(?:s|ed)?\s+the\s+conscience|one[\s-]sided\s+terms|substantively\s+unconscionable",
            r"commercially\s+reasonable|balanced\s+terms|no\s+substantive\s+unconscionability|fair\s+allocation",
            0.40,
        )

        outcome_raw = meta.get("outcome", "").lower()
        if outcome_raw in set(self.outcomes):
            outcome = outcome_raw
        elif re.search(r"no\s+contract\s+(?:was\s+)?formed|dismissed.*no\s+contract|lack\s+of\s+consideration.*unenforceable|failed\s+to\s+form\s+a\s+contract", low):
            outcome = "dismissed_no_contract"
        elif re.search(r"unenforceable\s+as\s+unconscionable|held\s+unconscionable|void\s+for\s+unconscionability|refuse\s+to\s+enforce.*unconscionab", low):
            outcome = "unenforceable_unconscionable"
        elif re.search(r"rescinded|voidable\s+for\s+fraud|entitled\s+to\s+rescission", low) and "ratify_after_discovery" not in moves:
            outcome = "voidable_rescinded"
        else:
            outcome = "enforced"

        if outcome == "dismissed_no_contract":
            rule_category = "no_contract"
        elif "ratify_after_discovery" in moves and "assert_fraud_defense" in moves:
            rule_category = "fraud_ratified"
        elif outcome == "voidable_rescinded" or ("assert_fraud_defense" in moves and misrep):
            rule_category = "fraud_rescission"
        elif outcome == "unenforceable_unconscionable" or "assert_unconscionability_defense" in moves:
            rule_category = "unconscionability"
        else:
            rule_category = "enforced"

        sublemmas = {
            "valid_offer": offer_def >= 0.5,
            "valid_acceptance": assent_cl >= 0.5,
            "valid_consideration": consid_ex >= 0.5,
        }

        return CaseRecord(
            case_id=case_id,
            citation=citation,
            domain=self.name,
            facts={
                "offer_definiteness": round(offer_def, 3),
                "mutual_assent_clarity": round(assent_cl, 3),
                "bargained_for_exchange": round(consid_ex, 3),
                "material_misrepresentation": misrep,
                "procedural_unconscionability": round(proc_u, 3),
                "substantive_unconscionability": round(subst_u, 3),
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

        def float_beta(key: str, da: float = 2.0, db: float = 2.0) -> Tuple[float, float]:
            vals = [float(r.facts[key]) for r in records if key in r.facts]
            return _fit_beta_prior(vals, default_a=da, default_b=db)

        offer_a, offer_b = float_beta("offer_definiteness", 5.0, 2.0)
        assent_a, assent_b = float_beta("mutual_assent_clarity", 5.0, 2.0)
        consid_a, consid_b = float_beta("bargained_for_exchange", 5.0, 2.0)
        p_misrep = bool_prior("material_misrepresentation", 0.20)
        proc_a, proc_b = float_beta("procedural_unconscionability", 2.5, 3.0)
        subst_a, subst_b = float_beta("substantive_unconscionability", 2.5, 3.0)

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

        # Calibrate formation sublemmas
        offer_samples = [
            (
                [float(r.facts.get("offer_definiteness", 0.75))],
                1 if r.sublemmas.get("valid_offer", True) else 0,
            )
            for r in records
        ]
        offer_w, offer_bias = fit_logistic_weights(
            offer_samples, prior_weights=[4.0], prior_bias=-1.8
        )

        assent_samples = [
            (
                [
                    float(r.facts.get("mutual_assent_clarity", 0.75)),
                    1.0 if "sign_written_agreement" in r.moves else 0.0,
                ],
                1 if r.sublemmas.get("valid_acceptance", True) else 0,
            )
            for r in records
        ]
        assent_w, assent_bias = fit_logistic_weights(
            assent_samples, prior_weights=[3.8, 0.9], prior_bias=-1.9
        )

        consid_samples = [
            (
                [float(r.facts.get("bargained_for_exchange", 0.75))],
                1 if r.sublemmas.get("valid_consideration", True) else 0,
            )
            for r in records
        ]
        consid_w, consid_bias = fit_logistic_weights(
            consid_samples, prior_weights=[4.0], prior_bias=-1.8
        )

        # Calibrate compensatory sliding-scale unconscionability test
        uncon_recs = by_cat.get("unconscionability", [])
        uncon_samples = [
            (
                [
                    float(r.facts.get("procedural_unconscionability", 0.5)),
                    float(r.facts.get("substantive_unconscionability", 0.5)),
                ],
                1 if r.outcome == "unenforceable_unconscionable" else 0,
            )
            for r in uncon_recs
        ]
        uncon_w, uncon_bias = fit_logistic_weights(
            uncon_samples, prior_weights=[2.5, 3.0], prior_bias=-3.1
        )

        n_form = max(1, n_total)
        n_no_contract = max(1, len(by_cat.get("no_contract", [])))
        n_fraud = max(1, len(by_cat.get("fraud_rescission", [])))
        n_ratified = max(1, len(by_cat.get("fraud_ratified", [])))
        n_uncon = max(1, len(uncon_recs))
        n_enforced = max(1, len(by_cat.get("enforced", [])))

        lines = [
            f"// Auto-compiled by lexprob (pack: contracts) from {n_total} legal documents.",
            "// Doctrinally authored skeleton: transactional moves, conjunctive formation gate, and ratification overrides (Restatement (Second) & U.C.C.).",
            "// Empirically calibrated leaves: formation sublemmas and sliding-scale unconscionability weights (MAP logistic fit over corpus).",
            "",
            f"domain {dom} {{",
            '  jurisdiction: "model.restatement"',
            f'  description: "{self.description}"',
            "  outcomes: [enforced, voidable_rescinded, unenforceable_unconscionable, dismissed_no_contract]",
            "  default_outcome: enforced",
            "}",
            "",
            "// --- Exogenous Facts ---",
            f"fact offer_definiteness: float ~ beta({offer_a}, {offer_b})",
            f"fact mutual_assent_clarity: float ~ beta({assent_a}, {assent_b})",
            f"fact bargained_for_exchange: float ~ beta({consid_a}, {consid_b})",
            f"fact material_misrepresentation: bool ~ bernoulli({p_misrep})",
            f"fact procedural_unconscionability: float ~ beta({proc_a}, {proc_b})",
            f"fact substantive_unconscionability: float ~ beta({subst_a}, {subst_b})",
            "",
            "// --- Transactional & Procedural State ---",
            "state written_agreement_signed: bool = false",
            "state fraud_defense_asserted: bool = false",
            "state unconscionability_asserted: bool = false",
            "state contract_ratified: bool = false",
            "",
            "// --- Ordered Transactional & Procedural Moves (Settled Primary Authority) ---",
            "move sign_written_agreement {",
            "  actor: parties",
            '  jurisdiction: "model.restatement"',
            '  description: "Parties execute a signed written agreement manifesting objective mutual assent."',
            "  sets: { written_agreement_signed = true }",
            '  cite: ["Restatement (Second) of Contracts § 19(1) (1981)", "Lucy v. Zehmer, 84 S.E.2d 516, 522 (Va. 1954)"]',
            "}",
            "",
            "move assert_fraud_defense {",
            "  actor: defendant",
            '  jurisdiction: "model.restatement"',
            '  description: "Defending party raises fraudulent or material misrepresentation as a ground for rescission."',
            "  sets: { fraud_defense_asserted = true }",
            '  cite: ["Restatement (Second) of Contracts § 164(1) (1981)"]',
            "}",
            "",
            "move assert_unconscionability_defense {",
            "  actor: defendant",
            '  jurisdiction: "model.ucc"',
            '  description: "Defending party challenges the agreement or clause as procedurally and substantively unconscionable."',
            "  sets: { unconscionability_asserted = true }",
            '  cite: ["U.C.C. § 2-302(1)", "Restatement (Second) of Contracts § 208 (1981)", "Williams v. Walker-Thomas Furniture Co., 350 F.2d 445, 449 (D.C. Cir. 1965)"]',
            "}",
            "",
            "move ratify_after_discovery {",
            "  actor: defendant",
            '  jurisdiction: "model.restatement"',
            '  description: "Party affirms or continues performing after discovering the misrepresentation, extinguishing the power of avoidance."',
            "  sets: { contract_ratified = true }",
            '  cite: ["Restatement (Second) of Contracts § 380(2) (1981)"]',
            "}",
            "",
            "// --- Conjunctive Contract Formation Sublemmas (Evaluative Leaves + Gate) ---",
            "sublemma valid_offer {",
            '  jurisdiction: "model.restatement"',
            '  description: "Whether the offeror manifested a definite willingness to enter a bargain creating a power of acceptance."',
            "  weigh: {",
            f"    {offer_w[0]} * offer_definiteness,",
            f"    bias: {offer_bias}",
            "  } -> logistic",
            f"  n_cases: {n_form}",
            '  cite: ["Restatement (Second) of Contracts §§ 24, 33(1) (1981)"]',
            "}",
            "",
            "sublemma valid_acceptance {",
            '  jurisdiction: "model.restatement"',
            '  description: "Whether the offeree manifested unqualified objective assent to the terms of the offer."',
            "  weigh: {",
            f"    {assent_w[0]} * mutual_assent_clarity,",
            f"    {assent_w[1]} * written_agreement_signed,",
            f"    bias: {assent_bias}",
            "  } -> logistic",
            f"  n_cases: {n_form}",
            '  cite: ["Restatement (Second) of Contracts § 50(1) (1981)", "Lucy v. Zehmer, 84 S.E.2d 516, 522 (Va. 1954)"]',
            "}",
            "",
            "sublemma valid_consideration {",
            '  jurisdiction: "model.restatement"',
            '  description: "Whether the promise is supported by a bargained-for exchange of legal detriment or benefit."',
            "  weigh: {",
            f"    {consid_w[0]} * bargained_for_exchange,",
            f"    bias: {consid_bias}",
            "  } -> logistic",
            f"  n_cases: {n_form}",
            '  cite: ["Restatement (Second) of Contracts § 71(1)-(2) (1981)", "Hamer v. Sidway, 124 N.Y. 538, 545 (1891)"]',
            "}",
            "",
            "sublemma contract_formed {",
            '  jurisdiction: "model.restatement"',
            '  description: "Strict conjunctive formation gate: offer, acceptance, and consideration must all hold."',
            "  expr: valid_offer and valid_acceptance and valid_consideration",
            '  cite: ["Restatement (Second) of Contracts § 17(1) (1981)"]',
            "}",
            "",
            "// --- Doctrinal Rules: Formation Gate, Ratification Override & Unconscionability Balancing ---",
            "rule no_contract_formed overrides fraud_ratified, fraud_rescission, unconscionability_defense, contract_enforced {",
            '  jurisdiction: "model.restatement"',
            '  description: "Absent valid offer, acceptance, and consideration, no enforceable contract is formed and the claim is dismissed."',
            "  when: not contract_formed",
            "  yields: dismissed_no_contract",
            f"  n_cases: {n_no_contract}",
            '  cite: ["Restatement (Second) of Contracts § 17(1) (1981)", "Restatement (Second) of Contracts § 71(1) (1981)"]',
            "}",
            "",
            "rule fraud_ratified overrides fraud_rescission, contract_enforced {",
            '  jurisdiction: "model.restatement"',
            '  description: "Affirmation or ratification after discovering a fraudulent misrepresentation bars rescission and enforces the contract."',
            "  when: contract_formed and fraud_defense_asserted and material_misrepresentation and contract_ratified",
            "  yields: enforced",
            f"  n_cases: {n_ratified}",
            '  cite: ["Restatement (Second) of Contracts § 380(2) (1981)"]',
            "}",
            "",
            "rule fraud_rescission overrides unconscionability_defense, contract_enforced {",
            '  jurisdiction: "model.restatement"',
            '  description: "A contract induced by a material fraudulent misrepresentation is voidable by the recipient unless ratified."',
            "  when: contract_formed and fraud_defense_asserted and material_misrepresentation and not contract_ratified",
            "  yields: voidable_rescinded",
            f"  n_cases: {n_fraud}",
            '  cite: ["Restatement (Second) of Contracts § 164(1) (1981)"]',
            "}",
            "",
            "rule unconscionability_defense overrides contract_enforced {",
            '  jurisdiction: "model.ucc"',
            '  description: "Sliding-scale compensatory balancing of procedural oppression/surprise and substantive harshness under U.C.C. § 2-302."',
            "  when: contract_formed and unconscionability_asserted",
            "  weigh: {",
            f"    {uncon_w[0]} * procedural_unconscionability,",
            f"    {uncon_w[1]} * substantive_unconscionability,",
            f"    bias: {uncon_bias}",
            "  } -> logistic -> yields: unenforceable_unconscionable else: enforced",
            f"  n_cases: {n_uncon}",
            f"  cite: {cites_for('unconscionability', ['U.C.C. § 2-302(1)', 'Restatement (Second) of Contracts § 208 (1981)', 'Williams v. Walker-Thomas Furniture Co., 350 F.2d 445, 449 (D.C. Cir. 1965)', 'Armendariz v. Foundation Health Psychcare Services, Inc., 24 Cal. 4th 83, 114 (2000)'])}",
            "}",
            "",
            "rule contract_enforced {",
            '  jurisdiction: "model.restatement"',
            '  description: "A validly formed contract with no successful affirmative defense is enforced according to its terms."',
            "  when: contract_formed",
            "  yields: enforced",
            f"  n_cases: {n_enforced}",
            '  cite: ["Restatement (Second) of Contracts § 17(1) (1981)", "Restatement (Second) of Contracts § 1 (1981)"]',
            "}",
            "",
            "// --- Default Scenarios ---",
            'scenario "Adhesion Contract Challenged as Unconscionable" {',
            "  observe: {",
            "    offer_definiteness = 0.90,",
            "    mutual_assent_clarity = 0.85,",
            "    bargained_for_exchange = 0.80,",
            "    material_misrepresentation = false,",
            "    procedural_unconscionability = 0.82,",
            "    substantive_unconscionability = 0.78",
            "  }",
            "  moves: [sign_written_agreement, assert_unconscionability_defense]",
            "}",
            "",
            'scenario "Fraudulent Inducement vs. Ratification" {',
            "  observe: {",
            "    offer_definiteness = 0.90,",
            "    mutual_assent_clarity = 0.90,",
            "    bargained_for_exchange = 0.85,",
            "    material_misrepresentation = true",
            "  }",
            "  moves: [sign_written_agreement, assert_fraud_defense]",
            "}",
            "",
            'scenario "Missing Consideration (No Contract Formed)" {',
            "  observe: {",
            "    valid_consideration = false",
            "  }",
            "  moves: [sign_written_agreement]",
            "}",
            "",
        ]
        return "\n".join(lines)
