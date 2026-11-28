"""Federal pleading gates and a small, hand-coded opinion calibration."""

from __future__ import annotations

import json
import re
from pathlib import Path

from lexprob.domains.base import CaseRecord, DomainPack, ans_choice, parse_kv_header


PLAUSIBILITY = "plausible_entitlement"
PARTICULARITY = "particular_circumstances"
IQBAL = "Ashcroft v. Iqbal, 556 U.S. 662, 678–79 (2009)"
_REPORTER_PAGE = re.compile(r", (\d+ [A-Z][\w. ]*? \d+)(?=,| \(|$)")
TWOMBLY = "Bell Atl. Corp. v. Twombly, 550 U.S. 544, 555–57, 570 (2007)"

# One expressly resolved prong for a specified claim per majority opinion.
# This purposive pilot combines different claim types and circuits. It supplies
# illustrative base rates, not a representative sample or a circuit-specific fit.
_PILOT = {
    PLAUSIBILITY: (
        (TWOMBLY, False),  # Sherman Act agreement
        ("Ashcroft v. Iqbal, 556 U.S. 662, 680–83 (2009)", False),  # Discriminatory purpose
        ("Starr v. Baca, 652 F.3d 1202, 1216–17 (9th Cir. 2011)", True),  # Deliberate indifference
        ("Swanson v. Citibank, N.A., 614 F.3d 400, 404–05 (7th Cir. 2010)", True),  # FHA discrimination
        ("McCleary-Evans v. Md. Dep't of Transp., State Highway Admin., 780 F.3d 582, 585–88 (4th Cir. 2015)", False),  # Hiring
        ("Amgen Inc. v. Harris, 577 U.S. 308, 311–12 (2016)", False),  # ERISA duty of prudence
    ),
    PARTICULARITY: (
        ("United States ex rel. Grubbs v. Kanneganti, 565 F.3d 180, 190–92 (5th Cir. 2009)", True),
        ("Foglia v. Renal Ventures Mgmt., LLC, 754 F.3d 153, 156–58 (3d Cir. 2014)", True),
        ("United States ex rel. Chorches v. Am. Med. Response, Inc., 865 F.3d 71, 81–87 (2d Cir. 2017)", True),
        ("United States ex rel. Grant v. United Airlines Inc., 912 F.3d 190, 196–99 (4th Cir. 2018)", False),
        ("United States ex rel. Nathan v. Takeda Pharms. N. Am., Inc., 707 F.3d 451, 456–61 (4th Cir. 2013)", False),
        ("Kearns v. Ford Motor Co., 567 F.3d 1120, 1125–27 (9th Cir. 2009)", False),
    ),
}


class CivilPleadingPack(DomainPack):
    name = "civpro_12b6"
    title = "Federal Civil Pleading"
    description = (
        "Federal pleading sufficiency for one claim in one complaint under Rules 8(a)(2), "
        "9(b), and 12(b)(6). Leaf rates come from a hand-picked pilot of published opinions."
    )
    outcomes = [
        "sufficiently_pleaded",
        "outside_pleading_review",
        "converted_to_summary_judgment",
        "insufficient_under_rule_8",
        "insufficient_under_rule_9b",
    ]
    default_domain_name = "CivilPleading"

    def decision_questions(self) -> dict:
        criteria = {
            "satisfied": "The court expressly held this prong satisfied for the reviewed claim.",
            "failed": "The court expressly held this prong unsatisfied for the reviewed claim.",
            "undecided": "The prong was inapplicable, assumed, or not expressly decided for the claim.",
        }
        return {
            PLAUSIBILITY: {
                "type": "choice",
                "instructions": "Did the opinion decide Rule 8(a)(2) factual plausibility for the claim on Rule 12(b)(6) review?",
                "criteria": criteria,
            },
            PARTICULARITY: {
                "type": "choice",
                "instructions": "Did the opinion decide Rule 9(b) particularity of fraud or mistake circumstances for the same claim?",
                "criteria": criteria,
            },
        }

    def parse_decision_answers(
        self, answers: dict, source_name: str, citation: str | None = None,
    ) -> CaseRecord:
        labels = {}
        for leaf in _PILOT:
            choice = ans_choice(answers, leaf, "undecided")
            if choice in {"satisfied", "failed"}:
                labels[leaf] = choice == "satisfied"
        return CaseRecord(
            case_id=Path(source_name).stem,
            citation=citation or "",
            domain=self.name,
            sublemmas=labels,
            source_file=source_name,
        )

    def extract_offline(self, text: str, source_name: str) -> CaseRecord:
        """Read explicit opinion annotations. Unlabeled prose contributes no votes."""
        meta = parse_kv_header(text)
        answers = {leaf: {"choice": meta.get(leaf, "").lower()} for leaf in _PILOT}
        return self.parse_decision_answers(answers, source_name, citation=meta.get("citation"))

    def compile_lex(self, records: list[CaseRecord], domain_name: str | None = None) -> str:
        plausibility = self._compile_leaf(
            PLAUSIBILITY,
            "After disregarding conclusory allegations and accepting well-pleaded facts as true, "
            "the facts support a reasonable inference of entitlement to relief.",
            [IQBAL, TWOMBLY],
            records,
        )
        particularity = self._compile_leaf(
            PARTICULARITY,
            "The pleading states the circumstances constituting fraud or mistake with particularity. "
            "Mental conditions may be alleged generally, subject to Rule 8 plausibility.",
            ["Fed. R. Civ. P. 9(b)", "Ashcroft v. Iqbal, 556 U.S. 662, 686–87 (2009)"],
            records,
        )
        return f"""// Compiled by the civpro_12b6 pack.
domain {domain_name or self.default_domain_name} {{
  jurisdiction: "us.supreme"
  description: {json.dumps(self.description)}
  outcomes: [{", ".join(self.outcomes)}]
  default_outcome: outside_pleading_review
}}

fact requires_particularity: bool ~ bernoulli(0.5) {{
  description: "Scenario input. Set true when the claim as evaluated depends on allegations of fraud or mistake subject to Rule 9(b)."
  cite: ["Fed. R. Civ. P. 9(b)"]
}}

state motion_pending: bool = false {{
  description: "A motion challenging this claim is pending under Fed. R. Civ. P. 12(b)(6)."
}}

state outside_material_considered: bool = false {{
  description: "Matters outside the pleadings were presented and accepted under Fed. R. Civ. P. 12(d)."
}}

move file_motion_to_dismiss {{
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Move to dismiss for failure to state a claim upon which relief can be granted."
  sets: {{ motion_pending = true }}
  cite: ["Fed. R. Civ. P. 12(b)(6)"]
}}

move accept_outside_material {{
  actor: court
  jurisdiction: "us.supreme"
  description: "Consider matters outside the pleadings on the pending motion. Conversion requires a reasonable opportunity for all parties to present pertinent material."
  precondition: motion_pending
  sets: {{ outside_material_considered = true }}
  cite: ["Fed. R. Civ. P. 12(d)"]
}}

{plausibility}

{particularity}

rule rule_12d_conversion overrides rule_8_deficiency, rule_9b_deficiency, pleading_gate {{
  jurisdiction: "us.supreme"
  description: "Treat the motion as one for summary judgment under Rule 56 when matters outside the pleadings are presented and the court does not exclude them."
  when: motion_pending and outside_material_considered
  yields: converted_to_summary_judgment
  cite: ["Fed. R. Civ. P. 12(d)"]
}}

rule rule_8_deficiency {{
  jurisdiction: "us.supreme"
  description: "A claim with insufficient well-pleaded factual content fails Rule 8(a)(2), regardless of particularity."
  when: motion_pending and not plausible_entitlement
  yields: insufficient_under_rule_8
  cite: ["Fed. R. Civ. P. 8(a)(2), 12(b)(6)", {json.dumps(IQBAL, ensure_ascii=False)}]
}}

rule rule_9b_deficiency overrides pleading_gate {{
  jurisdiction: "us.supreme"
  description: "A plausible claim still fails if the circumstances subject to Rule 9(b) are insufficiently particular."
  when: motion_pending and plausible_entitlement and requires_particularity and not particular_circumstances
  yields: insufficient_under_rule_9b
  cite: ["Fed. R. Civ. P. 8(a)(2), 9(b), 12(b)(6)", "Ashcroft v. Iqbal, 556 U.S. 662, 686–87 (2009)"]
}}

rule pleading_gate {{
  jurisdiction: "us.supreme"
  description: "The claim clears the modeled pleading requirements only if Rule 8 is satisfied and any applicable Rule 9(b) requirement is also satisfied."
  when: motion_pending and plausible_entitlement and (not requires_particularity or particular_circumstances)
  yields: sufficiently_pleaded
  cite: ["Fed. R. Civ. P. 8(a)(2), 9(b), 12(b)(6)", {json.dumps(IQBAL, ensure_ascii=False)}]
}}

scenario fraud_claim {{
  description: "One claim depending on fraud allegations. The pilot samples the two uncertain prongs independently."
  observe: {{ requires_particularity = true }}
  moves: [file_motion_to_dismiss]
}}

scenario ordinary_claim {{
  description: "One ordinary civil claim challenged under Rule 12(b)(6)."
  observe: {{ requires_particularity = false }}
  moves: [file_motion_to_dismiss]
}}
"""

    @staticmethod
    def _compile_leaf(
        name: str, description: str, authorities: list[str], records: list[CaseRecord],
    ) -> str:
        # Key by the case's opening reporter page so extractions with a different
        # pinpoint do not double-count a pilot opinion. The hand-coded label wins.
        votes = {}
        for citation, vote in _PILOT[name]:
            reporter_page = _REPORTER_PAGE.search(citation)
            assert reporter_page is not None, citation
            votes[reporter_page[1]] = (citation, vote)
        for record in records:
            vote = record.sublemmas.get(name)
            reporter_page = _REPORTER_PAGE.search(record.citation)
            if reporter_page and type(vote) is bool and record.domain == CivilPleadingPack.name:
                votes.setdefault(reporter_page[1], (record.citation, vote))
        n_cases = len(votes)
        pass_rate = sum(vote for _, vote in votes.values()) / n_cases
        citations = list(dict.fromkeys(authorities + [cite for cite, _ in votes.values()]))
        return f"""sublemma {name} {{
  jurisdiction: "us.supreme"
  description: {json.dumps(description)}
  prob: {pass_rate:.9f}
  n_cases: {n_cases}
  cite: {json.dumps(citations, ensure_ascii=False)}
}}"""
