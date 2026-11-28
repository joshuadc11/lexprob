"""Florida Negligence & Comparative Fault domain pack (us.fl.supreme).

Two-layer formalization:

* Formal skeleton (doctrinally authored): the strict conjunctive negligence gate
  (duty, breach, causation, damages), McCain's zone-of-risk duty as a threshold
  question of law, Florida's displacement of the Restatement (Third)'s
  foreseeability-free duty rule, and the modified comparative-fault regime of
  Fla. Stat. § 768.81 as amended by ch. 2023-15, Laws of Fla. (greater-than-50-percent
  bar, medical-negligence carve-out, prospective application to suits filed
  after March 24, 2023).
* Probabilistic leaves (empirically calibrated): zone of risk, breach of reasonable
  care, factual cause, proximate cause, the jury's finding of plaintiff fault, and
  proof of nonparty (Fabre) fault.
"""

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

# ---------------------------------------------------------------------------
# Settled primary authority (pinpoint Bluebook citations)
# ---------------------------------------------------------------------------

MCCAIN_DUTY = "McCain v. Fla. Power Corp., 593 So. 2d 500, 502-03 (Fla. 1992)"
MCCAIN_PROX = "McCain v. Fla. Power Corp., 593 So. 2d 500, 502-04 (Fla. 1992)"
CLAY_ELEMENTS = "Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d 1182, 1185 (Fla. 2003)"
GOODING = "Gooding v. Univ. Hosp. Bldg., Inc., 445 So. 2d 1015, 1018 (Fla. 1984)"
STAT_CONTRIB = "Fla. Stat. § 768.81(2) (2023)"
STAT_APPORTION = "Fla. Stat. § 768.81(3) (2023)"
STAT_NONPARTY_PLEAD = "Fla. Stat. § 768.81(3)(a)1. (2023)"
STAT_NONPARTY_PROVE = "Fla. Stat. § 768.81(3)(a)2. (2023)"
STAT_BAR = "Fla. Stat. § 768.81(6) (2023)"
SESSION_LAW = "Ch. 2023-15, §§ 9, 30, Laws of Fla."
RULE_AFF_DEF = "Fla. R. Civ. P. 1.110(d)"
R3_TORTS = "Restatement (Third) of Torts: Liab. for Physical & Emotional Harm"
R3_BREACH = f"{R3_TORTS} § 3 (Am. L. Inst. 2010)"
R3_DUTY = f"{R3_TORTS} § 7(a) & cmt. j (Am. L. Inst. 2010)"
R3_FACTUAL = f"{R3_TORTS} § 26 (Am. L. Inst. 2010)"
R3_SCOPE = f"{R3_TORTS} § 29 (Am. L. Inst. 2010)"
R3_LIABILITY = f"{R3_TORTS} § 6 (Am. L. Inst. 2010)"


def _cite_list(cites: List[str]) -> str:
    return "[" + ", ".join(json.dumps(c, ensure_ascii=False) for c in cites) + "]"


class TortsPack(DomainPack):
    """Florida negligence elements, zone-of-risk duty, and modified comparative fault."""

    name = "torts"
    title = "Florida Negligence & Comparative Fault"
    description = (
        "Florida negligence: strict conjunctive duty, breach, causation, and damages gate with "
        "McCain zone-of-risk duty as a threshold question of law (displacing Restatement (Third) "
        "foreseeability-free duty), and modified comparative fault under Fla. Stat. § 768.81 as "
        "amended by ch. 2023-15 (greater-than-50-percent bar, medical-negligence exception)."
    )
    outcomes = [
        "plaintiff_full_recovery",
        "plaintiff_reduced_recovery",
        "barred_greater_fault",
        "defense_no_duty",
        "defense_elements_unproven",
    ]
    default_domain_name = "FloridaNegligence"

    # Leaf sublemmas calibrated by MAP logistic regression: (name, [features], prior weights, prior bias)
    _LEAVES: List[Tuple[str, List[str], List[float], float]] = [
        ("within_zone_of_risk", ["risk_foreseeability", "defendant_created_risk"], [4.0, 1.5], -2.0),
        ("breach_of_reasonable_care", ["harm_likelihood", "harm_severity", "precaution_burden"], [3.0, 1.5, -2.5], -0.5),
        # Gooding: "evenly balanced" proof (0.5) must fall below 50%, so the intercept sits right of center.
        ("factual_cause", ["causal_proof_strength"], [5.0], -2.75),
        ("proximate_cause", ["harm_extraordinariness"], [-5.0], 3.0),
        ("plaintiff_found_negligent", ["plaintiff_carelessness"], [4.0], -2.0),
        ("nonparty_fault_proven", ["nonparty_fault_evidence"], [4.0], -2.2),
    ]

    _FLOAT_FACTS: List[Tuple[str, float, float]] = [
        ("risk_foreseeability", 4.0, 2.0),
        ("harm_likelihood", 3.0, 2.0),
        ("harm_severity", 3.0, 2.0),
        ("precaution_burden", 2.0, 3.0),
        ("causal_proof_strength", 3.5, 2.0),
        ("harm_extraordinariness", 1.5, 4.0),
        ("plaintiff_carelessness", 2.0, 3.0),
        ("plaintiff_fault_share", 2.0, 5.0),
        ("nonparty_fault_evidence", 1.5, 3.5),
    ]

    _BOOL_FACTS: List[Tuple[str, float]] = [
        ("defendant_created_risk", 0.80),
        ("actual_damages", 0.90),
        ("medical_negligence_claim", 0.10),
        ("filed_after_hb837", 0.75),
    ]

    # ------------------------------------------------------------------
    # Gemini Decisions API schema
    # ------------------------------------------------------------------

    def decision_questions(self) -> Dict[str, Dict[str, Any]]:
        def score(instr: str, levels: List[str]) -> Dict[str, Any]:
            return {"type": "score", "instructions": instr, "criteria": levels}

        def noul(instr: str) -> Dict[str, Any]:
            return {"type": "noul", "instructions": instr}

        return {
            # Binary facts
            "defendant_created_risk": noul("Did the defendant's own conduct create or control the risk that caused the plaintiff's harm?"),
            "actual_damages": noul("Did the plaintiff suffer actual loss or damage (physical injury, property loss, or economic harm)?"),
            "medical_negligence_claim": noul("Is the claim one for personal injury or wrongful death arising out of medical negligence under chapter 766, Florida Statutes?"),
            "filed_after_hb837": noul("Was the action filed after March 24, 2023 (the effective date of ch. 2023-15, Laws of Fla.)?"),
            # Procedural moves
            "move_plead_comparative_negligence": noul("Did the defendant affirmatively plead the plaintiff's comparative (contributory) negligence?"),
            "move_plead_nonparty_fault": noul("Did the defendant affirmatively plead and identify the fault of a nonparty (a Fabre defendant)?"),
            # Leaf sublemmas
            "sublemma_within_zone_of_risk": noul("Did the court hold that the defendant's conduct created a foreseeable zone of risk, so that a legal duty existed?"),
            "sublemma_breach_of_reasonable_care": noul("Did the factfinder or court find the defendant failed to exercise reasonable care?"),
            "sublemma_factual_cause": noul("Was it shown more likely than not that the defendant's negligence was a cause in fact (substantial factor) of the injury?"),
            "sublemma_proximate_cause": noul("Was the specific injury a foreseeable result of the defendant's negligence rather than highly unusual, extraordinary, or bizarre?"),
            "sublemma_plaintiff_found_negligent": noul("Did the factfinder find the plaintiff negligent and assign the plaintiff a share of fault?"),
            "sublemma_nonparty_fault_proven": noul("Did the defendant prove by a preponderance of the evidence the fault of a nonparty, placing it on the verdict form?"),
            # Continuous standards
            "risk_foreseeability": score(
                "How foreseeable was it that the defendant's conduct created a general zone of risk to persons like the plaintiff?",
                [
                    "No foreseeable risk; harm arose wholly outside any risk the conduct created.",
                    "Remote, speculative risk to an unforeseeable class of persons.",
                    "Moderate foreseeable risk; contested whether plaintiff was within it.",
                    "Clearly foreseeable general risk to persons in the plaintiff's position.",
                    "Obvious, inherently dangerous risk the defendant created or controlled.",
                ],
            ),
            "harm_likelihood": score(
                "How likely was the defendant's conduct to cause harm, judged before the event?",
                [
                    "Negligible probability of harm.",
                    "Low probability of harm.",
                    "Moderate probability of harm.",
                    "Substantial probability of harm.",
                    "Harm was highly probable or nearly certain.",
                ],
            ),
            "harm_severity": score(
                "How severe was the harm the defendant's conduct risked?",
                [
                    "Trivial harm.",
                    "Minor property damage or minor injury.",
                    "Moderate bodily injury or property loss.",
                    "Serious bodily injury.",
                    "Death or catastrophic injury.",
                ],
            ),
            "precaution_burden": score(
                "How burdensome would precautions eliminating or reducing the risk have been?",
                [
                    "Trivial, costless precaution.",
                    "Low-cost precaution readily available.",
                    "Moderate cost or inconvenience.",
                    "Substantial cost or loss of social utility.",
                    "Prohibitive burden or precaution impossible.",
                ],
            ),
            "causal_proof_strength": score(
                "How strong was the proof that the defendant's negligence was a cause in fact of the injury?",
                [
                    "Pure speculation or conjecture.",
                    "Mere possibility of causation.",
                    "Probabilities evenly balanced.",
                    "Causation more likely than not.",
                    "Causation established by clear, essentially undisputed evidence.",
                ],
            ),
            "harm_extraordinariness": score(
                "Looking back from the harm to the conduct, how unusual or extraordinary was the manner or kind of injury?",
                [
                    "Exactly the harm the conduct risked.",
                    "Foreseeable harm arising in a somewhat unexpected manner.",
                    "Unusual sequence with an intervening cause that was itself foreseeable.",
                    "Highly unusual sequence or independent intervening cause.",
                    "Highly extraordinary or bizarre harm no reasonable person would anticipate.",
                ],
            ),
            "plaintiff_carelessness": score(
                "How careless was the plaintiff's own conduct in contributing to the harm?",
                [
                    "Plaintiff exercised full reasonable care.",
                    "Minor inattention.",
                    "Moderate lapse in self-protective care.",
                    "Substantial carelessness (ignoring obvious danger or warnings).",
                    "Reckless or primary fault for own harm.",
                ],
            ),
            "plaintiff_fault_share": score(
                "What share of total fault did the factfinder assign to the plaintiff? (0 = 0%, 4 = 100%)",
                ["0%", "25%", "50%", "75%", "100%"],
            ),
            "nonparty_fault_evidence": score(
                "How strong was the evidence of fault by a nonparty in causing the plaintiff's injuries?",
                [
                    "No evidence of nonparty fault.",
                    "Speculative nonparty involvement.",
                    "Some evidence; contested.",
                    "Preponderance of evidence shows nonparty fault.",
                    "Nonparty fault conceded or undisputed.",
                ],
            ),
            # Discrete classifications
            "rule_category": {
                "type": "choice",
                "instructions": "Which doctrine governed the court's disposition of the negligence claim?",
                "criteria": {
                    "no_duty": "No legal duty because the defendant's conduct created no foreseeable zone of risk.",
                    "elements_unproven": "Duty existed but breach, causation, or damages was not established.",
                    "greater_fault_bar": "Plaintiff found more than 50 percent at fault and barred from recovery under § 768.81(6).",
                    "comparative_reduction": "Negligence established; damages reduced for plaintiff or nonparty fault.",
                    "full_recovery": "Negligence established with no reduction for comparative fault.",
                },
            },
            "outcome": {
                "type": "choice",
                "instructions": "What was the disposition of the negligence claim?",
                "criteria": {
                    "plaintiff_full_recovery": "Plaintiff recovered full damages against the defendant.",
                    "plaintiff_reduced_recovery": "Plaintiff recovered damages reduced by comparative or nonparty fault.",
                    "barred_greater_fault": "Plaintiff barred because found more than 50 percent at fault for own harm.",
                    "defense_no_duty": "Judgment for defendant because no legal duty was owed.",
                    "defense_elements_unproven": "Judgment for defendant because breach, causation, or damages failed.",
                },
            },
        }

    _CATEGORY_FOR_OUTCOME = {
        "plaintiff_full_recovery": "full_recovery",
        "plaintiff_reduced_recovery": "comparative_reduction",
        "barred_greater_fault": "greater_fault_bar",
        "defense_no_duty": "no_duty",
        "defense_elements_unproven": "elements_unproven",
    }

    def parse_decision_answers(
        self,
        answers: Dict[str, Any],
        source_name: str,
        citation: Optional[str] = None,
    ) -> CaseRecord:
        moves = [
            mv
            for qkey, mv in (
                ("move_plead_comparative_negligence", "plead_comparative_negligence"),
                ("move_plead_nonparty_fault", "plead_nonparty_fault"),
            )
            if ans_noul_bool(answers, qkey)
        ]
        facts: Dict[str, Any] = {}
        for fname, _, _ in self._FLOAT_FACTS:
            facts[fname] = ans_score_norm(answers, fname)
        for fname, prior in self._BOOL_FACTS:
            facts[fname] = ans_noul_bool(answers, fname, default=prior >= 0.5)

        outcome = ans_choice(answers, "outcome", "defense_elements_unproven")
        if outcome not in self.outcomes:
            outcome = "defense_elements_unproven"
        rule_category = ans_choice(answers, "rule_category", self._CATEGORY_FOR_OUTCOME[outcome])
        established = outcome in {"plaintiff_full_recovery", "plaintiff_reduced_recovery", "barred_greater_fault"}

        sublemmas = {
            "within_zone_of_risk": ans_noul_bool(
                answers, "sublemma_within_zone_of_risk", default=outcome != "defense_no_duty"
            ),
            "breach_of_reasonable_care": ans_noul_bool(answers, "sublemma_breach_of_reasonable_care", default=established),
            "factual_cause": ans_noul_bool(answers, "sublemma_factual_cause", default=established),
            "proximate_cause": ans_noul_bool(answers, "sublemma_proximate_cause", default=established),
            "plaintiff_found_negligent": ans_noul_bool(
                answers,
                "sublemma_plaintiff_found_negligent",
                default=outcome in {"barred_greater_fault", "plaintiff_reduced_recovery"},
            ),
            "nonparty_fault_proven": ans_noul_bool(answers, "sublemma_nonparty_fault_proven", default=False),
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

    # ------------------------------------------------------------------
    # Offline deterministic extraction
    # ------------------------------------------------------------------

    def extract_offline(self, text: str, source_name: str) -> CaseRecord:
        low = text.lower()
        meta = parse_kv_header(text)
        case_id = Path(source_name).stem
        citation = meta.get("citation") or meta.get("case") or case_id.replace("_", " ").title()

        moves: List[str] = []
        if re.search(r"comparative\s+(?:negligence|fault)\s+(?:as\s+an\s+)?(?:affirmative\s+)?defense|pleaded\s+comparative|contributory\s+negligence\s+defense|plaintiff'?s\s+comparative\s+(?:negligence|fault)", low):
            moves.append("plead_comparative_negligence")
        if re.search(r"fabre|nonparty\s+(?:tortfeasor|fault)|non-party\s+fault|fault\s+of\s+a\s+nonparty", low):
            moves.append("plead_nonparty_fault")

        def pat(key: str, hi: str, lo: str, default: float) -> float:
            return round(score_from_patterns(low, meta, key, hi, lo, default), 3)

        facts: Dict[str, Any] = {
            "risk_foreseeability": pat(
                "risk_foreseeability",
                r"foreseeable\s+zone\s+of\s+risk|within\s+the\s+zone\s+of\s+risk|created\s+a\s+(?:foreseeable\s+)?zone\s+of\s+risk",
                r"no\s+foreseeable\s+zone\s+of\s+risk|outside\s+the\s+zone\s+of\s+risk|owed\s+no\s+(?:legal\s+)?duty|no\s+duty\s+(?:was\s+)?owed",
                0.7,
            ),
            "harm_likelihood": pat("harm_likelihood", r"likely\s+to\s+cause\s+harm|substantial\s+risk", r"remote\s+possibility|unlikely\s+to\s+cause", 0.55),
            "harm_severity": pat("harm_severity", r"death|wrongful\s+death|catastrophic|permanent\s+injur|electrocut", r"minor\s+injur|de\s+minimis", 0.6),
            "precaution_burden": pat("precaution_burden", r"prohibitive(?:ly)?\s+(?:cost|burden)|impossible\s+to\s+prevent", r"simple\s+precaution|easily\s+(?:have\s+)?(?:prevented|avoided)|minimal\s+cost", 0.4),
            "causal_proof_strength": pat(
                "causal_proof_strength",
                r"more\s+likely\s+than\s+not|substantial\s+factor|but\s+for\s+the\s+defendant",
                r"speculation|conjecture|mere\s+possibility|evenly\s+balanced|failed\s+to\s+(?:prove|establish)\s+causation",
                0.6,
            ),
            "harm_extraordinariness": pat(
                "harm_extraordinariness",
                r"highly\s+(?:unusual|extraordinary)|bizarre|independent\s+(?:efficient\s+)?intervening\s+cause",
                r"precise\s+manner|exact\s+extent|foreseeable\s+(?:result|consequence)",
                0.25,
            ),
            "plaintiff_carelessness": pat(
                "plaintiff_carelessness",
                r"plaintiff\s+was\s+(?:also\s+)?negligent|plaintiff'?s\s+(?:own\s+)?negligence|percent\s+at\s+fault",
                r"plaintiff\s+bore\s+no\s+fault|no\s+comparative\s+(?:negligence|fault)",
                0.3,
            ),
            "plaintiff_fault_share": pat("plaintiff_fault_share", r"more\s+than\s+50\s+percent|greater\s+than\s+50\s+percent|majority\s+of\s+the\s+fault", r"plaintiff\s+bore\s+no\s+fault", 0.25),
            "nonparty_fault_evidence": pat("nonparty_fault_evidence", r"fault\s+of\s+(?:the\s+)?nonparty|nonparty\s+on\s+the\s+verdict\s+form", r"no\s+evidence\s+of\s+(?:nonparty|non-party)\s+fault", 0.2),
            "defendant_created_risk": not bool(re.search(r"did\s+not\s+create\s+the\s+risk|no\s+control\s+over", low)),
            "actual_damages": not bool(re.search(r"no\s+(?:actual\s+)?damages|suffered\s+no\s+injury", low)),
            "medical_negligence_claim": bool(re.search(r"medical\s+(?:negligence|malpractice)|chapter\s+766", low)),
            "filed_after_hb837": bool(re.search(r"ch\.\s*2023-15|hb\s*837|filed\s+after\s+march\s+24,\s+2023", low)),
        }

        outcome_raw = meta.get("outcome", "").lower()
        if outcome_raw in set(self.outcomes):
            outcome = outcome_raw
        elif re.search(r"owed\s+no\s+(?:legal\s+)?duty|no\s+duty\s+(?:was\s+)?owed|outside\s+the\s+zone\s+of\s+risk", low):
            outcome = "defense_no_duty"
        elif re.search(r"greater\s+than\s+50\s+percent\s+at\s+fault|more\s+than\s+50\s+percent\s+at\s+fault|barred\s+(?:from\s+)?(?:any\s+)?recovery", low):
            outcome = "barred_greater_fault"
        elif re.search(r"reduced\s+by\s+(?:the\s+)?(?:plaintiff'?s\s+)?(?:percentage|share)|diminish(?:es|ed)\s+proportionately|apportion(?:ed|ing)\s+fault", low):
            outcome = "plaintiff_reduced_recovery"
        elif re.search(r"directed\s+verdict\s+for\s+(?:the\s+)?defendant|failed\s+to\s+(?:prove|establish)\s+(?:causation|breach|negligence)|summary\s+judgment\s+for\s+(?:the\s+)?defendant", low):
            outcome = "defense_elements_unproven"
        else:
            outcome = "plaintiff_full_recovery"

        established = outcome in {"plaintiff_full_recovery", "plaintiff_reduced_recovery", "barred_greater_fault"}
        sublemmas = {
            "within_zone_of_risk": outcome != "defense_no_duty",
            "breach_of_reasonable_care": established,
            "factual_cause": established or facts["causal_proof_strength"] >= 0.5,
            "proximate_cause": established or facts["harm_extraordinariness"] < 0.5,
            "plaintiff_found_negligent": outcome in {"barred_greater_fault"} or facts["plaintiff_carelessness"] >= 0.5,
            "nonparty_fault_proven": "plead_nonparty_fault" in moves and facts["nonparty_fault_evidence"] >= 0.5,
        }

        return CaseRecord(
            case_id=case_id,
            citation=citation,
            domain=self.name,
            facts=facts,
            moves=moves,
            sublemmas=sublemmas,
            rule_category=self._CATEGORY_FOR_OUTCOME[outcome],
            outcome=outcome,
            quote=extract_quoted_line(text),
            source_file=source_name,
        )

    # ------------------------------------------------------------------
    # .lex compilation
    # ------------------------------------------------------------------

    def compile_lex(
        self,
        records: List[CaseRecord],
        domain_name: Optional[str] = None,
    ) -> str:
        dom = domain_name or self.default_domain_name
        n_total = len(records)
        n_cases = n_total

        def bool_prior(key: str, default: float) -> float:
            vals = [bool(r.facts[key]) for r in records if key in r.facts]
            if not vals:
                return default
            return round((sum(vals) + 1.0) / (len(vals) + 2.0), 3)

        def beta_prior(key: str, da: float, db: float) -> Tuple[float, float]:
            vals = [float(r.facts[key]) for r in records if key in r.facts]
            return _fit_beta_prior(vals, default_a=da, default_b=db)

        float_defaults = {k: (a, b) for k, a, b in self._FLOAT_FACTS}
        bool_defaults = dict(self._BOOL_FACTS)

        def feature(r: CaseRecord, key: str) -> float:
            if key in r.facts:
                v = r.facts[key]
                return 1.0 if v is True else 0.0 if v is False else float(v)
            if key in float_defaults:
                a, b = float_defaults[key]
                return a / (a + b)
            return 1.0 if bool_defaults.get(key, 0.5) >= 0.5 else 0.0

        fitted: Dict[str, Tuple[List[float], float]] = {}
        for leaf, feats, prior_w, prior_b in self._LEAVES:
            samples = [
                ([feature(r, f) for f in feats], 1 if r.sublemmas.get(leaf, False) else 0)
                for r in records
                if leaf in r.sublemmas
            ]
            fitted[leaf] = fit_logistic_weights(samples, prior_weights=prior_w, prior_bias=prior_b)

        def weigh_block(leaf: str) -> List[str]:
            feats = next(f for name, f, _, _ in self._LEAVES if name == leaf)
            w, b = fitted[leaf]
            body = [f"    {wi} * {fi}," for wi, fi in zip(w, feats)]
            return ["  weigh: {", *body, f"    bias: {b}", "  } -> logistic", f"  n_cases: {n_cases}"]

        by_cat: Dict[str, List[CaseRecord]] = defaultdict(list)
        for r in records:
            by_cat[r.rule_category].append(r)

        def rule_n(cat: str) -> int:
            return len(by_cat.get(cat, []))

        def cites_for(cat: str, primary: List[str]) -> str:
            seen = set(primary)
            combined = list(primary)
            for r in by_cat.get(cat, []):
                if len(combined) >= 6:
                    break
                if r.citation and r.citation not in seen:
                    seen.add(r.citation)
                    combined.append(r.citation)
            return _cite_list(combined)

        fact_lines = [
            f"fact {k}: float ~ beta({a}, {b})" for k, a, b in (
                (k, *beta_prior(k, da, db)) for k, da, db in self._FLOAT_FACTS
            )
        ] + [f"fact {k}: bool ~ bernoulli({bool_prior(k, p)})" for k, p in self._BOOL_FACTS]

        fl = '  jurisdiction: "us.fl.supreme"'
        lines: List[str] = [
            f"// Auto-compiled by lexprob (pack: torts) from {n_total} legal documents.",
            "// Doctrinally authored skeleton: McCain zone-of-risk duty, strict conjunctive negligence gate,",
            "// Restatement (Third) duty displacement, and Fla. Stat. § 768.81 modified comparative fault (ch. 2023-15).",
            "// Empirically calibrated leaves: zone of risk, breach, factual and proximate cause, plaintiff and nonparty fault.",
            "",
            f"domain {dom} {{",
            fl,
            f'  description: "{self.description}"',
            "  outcomes: [" + ", ".join(self.outcomes) + "]",
            "  default_outcome: defense_elements_unproven",
            "}",
            "",
            "// --- Exogenous Facts ---",
            *fact_lines,
            "",
            "// --- Pleading State ---",
            "state comparative_fault_pleaded: bool = false",
            "state nonparty_fault_pleaded: bool = false",
            "",
            "// --- Pleading Moves (Settled Primary Authority) ---",
            "move plead_comparative_negligence {",
            "  actor: defendant",
            fl,
            '  description: "Defendant affirmatively pleads the plaintiff\'s comparative negligence; unpleaded, the defense is waived and no reduction or bar applies."',
            "  sets: { comparative_fault_pleaded = true }",
            f"  cite: {_cite_list([RULE_AFF_DEF, STAT_CONTRIB])}",
            "}",
            "",
            "move plead_nonparty_fault {",
            "  actor: defendant",
            fl,
            '  description: "Defendant affirmatively pleads and identifies the fault of a nonparty so that fault may be apportioned to it on the verdict form."',
            "  sets: { nonparty_fault_pleaded = true }",
            f"  cite: {_cite_list([STAT_NONPARTY_PLEAD])}",
            "}",
            "",
            "// --- Evaluative Leaf Sublemmas (Probabilistic Layer) ---",
            "sublemma within_zone_of_risk {",
            fl,
            '  description: "Duty: whether the defendant\'s conduct foreseeably created a broader zone of risk posing a general threat of harm to others; a threshold question of law."',
            *weigh_block("within_zone_of_risk"),
            f"  cite: {_cite_list([MCCAIN_DUTY])}",
            "}",
            "",
            "sublemma breach_of_reasonable_care {",
            fl,
            '  description: "Breach: failure to conform to the standard of reasonable care, weighing foreseeable likelihood and severity of harm against the burden of precautions."',
            *weigh_block("breach_of_reasonable_care"),
            f"  cite: {_cite_list([CLAY_ELEMENTS, R3_BREACH])}",
            "}",
            "",
            "sublemma factual_cause {",
            fl,
            '  description: "Cause in fact: proof that the negligence more likely than not was a substantial factor in the injury; a mere possibility or evenly balanced proof fails."',
            *weigh_block("factual_cause"),
            f"  cite: {_cite_list([GOODING, R3_FACTUAL])}",
            "}",
            "",
            "sublemma proximate_cause {",
            fl,
            '  description: "Proximate cause: whether the conduct foreseeably and substantially caused the specific injury; a jury question unless the harm was highly unusual, extraordinary, or bizarre."',
            *weigh_block("proximate_cause"),
            f"  cite: {_cite_list([MCCAIN_PROX, R3_SCOPE])}",
            "}",
            "",
            "sublemma plaintiff_found_negligent {",
            fl,
            '  description: "Whether the factfinder charges the claimant with contributory fault for the injury."',
            *weigh_block("plaintiff_found_negligent"),
            f"  cite: {_cite_list([STAT_CONTRIB])}",
            "}",
            "",
            "sublemma nonparty_fault_proven {",
            fl,
            '  description: "Whether the defendant proves at trial, by a preponderance of the evidence, the fault of the nonparty in causing the injuries."',
            *weigh_block("nonparty_fault_proven"),
            f"  cite: {_cite_list([STAT_NONPARTY_PROVE])}",
            "}",
            "",
            "// --- Formal Gates (Deterministic Layer) ---",
            "sublemma negligence_established {",
            fl,
            '  description: "Strict conjunctive negligence gate: duty, breach, cause in fact, proximate cause, and actual damages must all hold; no element compensates for another."',
            "  expr: within_zone_of_risk and breach_of_reasonable_care and factual_cause and proximate_cause and actual_damages",
            f"  cite: {_cite_list([CLAY_ELEMENTS, MCCAIN_DUTY])}",
            "}",
            "",
            "sublemma greater_fault_bar_applies {",
            fl,
            '  description: "Modified comparative fault bar: a pleaded, charged claimant more than 50 percent at fault for own harm recovers nothing, except in chapter 766 medical-negligence actions and suits filed on or before March 24, 2023."',
            "  expr: comparative_fault_pleaded and plaintiff_found_negligent and plaintiff_fault_share > 0.5 and not medical_negligence_claim and filed_after_hb837",
            f"  cite: {_cite_list([STAT_BAR, SESSION_LAW])}",
            "}",
            "",
            "// --- Doctrinal Rules ---",
            "rule no_duty_outside_zone_of_risk overrides elements_unproven, greater_fault_bar, comparative_fault_reduction, full_recovery, restatement_duty_without_foreseeability {",
            fl,
            '  description: "Absent a foreseeable zone of risk, no legal duty exists and the claim fails as a matter of law; Florida keeps foreseeability in the duty element, displacing Restatement (Third) section 7."',
            "  when: not within_zone_of_risk",
            "  yields: defense_no_duty",
            f"  n_cases: {rule_n('no_duty')}",
            f"  cite: {cites_for('no_duty', [MCCAIN_DUTY])}",
            "}",
            "",
            "rule elements_unproven overrides greater_fault_bar, comparative_fault_reduction, full_recovery {",
            fl,
            '  description: "Where duty exists but breach, cause in fact, proximate cause, or actual damages is not established, judgment goes to the defendant."',
            "  when: within_zone_of_risk and not negligence_established",
            "  yields: defense_elements_unproven",
            f"  n_cases: {rule_n('elements_unproven')}",
            f"  cite: {cites_for('elements_unproven', [CLAY_ELEMENTS, GOODING])}",
            "}",
            "",
            "rule greater_fault_bar overrides comparative_fault_reduction, full_recovery {",
            fl,
            '  description: "Under ch. 2023-15, a claimant found greater than 50 percent at fault for own harm may not recover any damages in a negligence action filed after the act took effect."',
            "  when: negligence_established and greater_fault_bar_applies",
            "  yields: barred_greater_fault",
            f"  n_cases: {rule_n('greater_fault_bar')}",
            f"  cite: {cites_for('greater_fault_bar', [STAT_BAR, SESSION_LAW])}",
            "}",
            "",
            "rule comparative_fault_reduction overrides full_recovery {",
            fl,
            '  description: "Pleaded claimant fault diminishes damages proportionately without barring recovery, and proven nonparty fault limits judgment to the defendant\'s own percentage; joint and several liability is abolished."',
            "  when: negligence_established and ((comparative_fault_pleaded and plaintiff_found_negligent) or (nonparty_fault_pleaded and nonparty_fault_proven))",
            "  yields: plaintiff_reduced_recovery",
            f"  n_cases: {rule_n('comparative_reduction')}",
            f"  cite: {cites_for('comparative_reduction', [STAT_CONTRIB, STAT_APPORTION, STAT_NONPARTY_PROVE])}",
            "}",
            "",
            "rule full_recovery overrides restatement_duty_without_foreseeability {",
            fl,
            '  description: "Negligence established with no pleaded and proven comparative or nonparty fault: judgment for the full damages caused."',
            "  when: negligence_established",
            "  yields: plaintiff_full_recovery",
            f"  n_cases: {rule_n('full_recovery')}",
            f"  cite: {cites_for('full_recovery', [CLAY_ELEMENTS, R3_LIABILITY])}",
            "}",
            "",
            "rule restatement_duty_without_foreseeability {",
            '  jurisdiction: "model.restatement"',
            '  description: "Persuasive model rule: an actor whose conduct creates a risk of physical harm ordinarily owes reasonable care, with foreseeability excluded from duty; displaced in Florida by the McCain zone-of-risk rule."',
            "  when: not within_zone_of_risk and defendant_created_risk and breach_of_reasonable_care and factual_cause and proximate_cause and actual_damages",
            "  yields: plaintiff_full_recovery",
            "  n_cases: 0",
            f"  cite: {_cite_list([R3_DUTY])}",
            "}",
            "",
            "// --- Default Scenarios ---",
            'scenario "Premises Injury With Comparative Negligence Pleaded" {',
            "  observe: {",
            "    risk_foreseeability = 0.85,",
            "    defendant_created_risk = true,",
            "    harm_likelihood = 0.7,",
            "    harm_severity = 0.6,",
            "    precaution_burden = 0.2,",
            "    causal_proof_strength = 0.8,",
            "    harm_extraordinariness = 0.15,",
            "    actual_damages = true,",
            "    plaintiff_carelessness = 0.45,",
            "    plaintiff_fault_share = 0.3,",
            "    medical_negligence_claim = false,",
            "    filed_after_hb837 = true",
            "  }",
            "  moves: [plead_comparative_negligence]",
            "}",
            "",
            'scenario "Plaintiff Majority Fault After Ch. 2023-15" {',
            "  observe: {",
            "    within_zone_of_risk = true,",
            "    breach_of_reasonable_care = true,",
            "    factual_cause = true,",
            "    proximate_cause = true,",
            "    actual_damages = true,",
            "    plaintiff_found_negligent = true,",
            "    plaintiff_fault_share = 0.65,",
            "    medical_negligence_claim = false,",
            "    filed_after_hb837 = true",
            "  }",
            "  moves: [plead_comparative_negligence]",
            "}",
            "",
            'scenario "Medical Negligence Carve-Out From the Greater-Fault Bar" {',
            "  observe: {",
            "    within_zone_of_risk = true,",
            "    breach_of_reasonable_care = true,",
            "    factual_cause = true,",
            "    proximate_cause = true,",
            "    actual_damages = true,",
            "    plaintiff_found_negligent = true,",
            "    plaintiff_fault_share = 0.65,",
            "    medical_negligence_claim = true,",
            "    filed_after_hb837 = true",
            "  }",
            "  moves: [plead_comparative_negligence]",
            "}",
            "",
            'scenario "Unforeseeable Plaintiff Outside the Zone of Risk" {',
            "  observe: {",
            "    within_zone_of_risk = false,",
            "    defendant_created_risk = true,",
            "    breach_of_reasonable_care = true,",
            "    factual_cause = true,",
            "    proximate_cause = true,",
            "    actual_damages = true",
            "  }",
            "  moves: []",
            "}",
            "",
        ]
        return "\n".join(lines)
