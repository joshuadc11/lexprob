// Compiled by the civpro_12b6 pack.
domain CivilPleading {
  jurisdiction: "us.supreme"
  description: "Federal pleading sufficiency for one claim in one complaint under Rules 8(a)(2), 9(b), and 12(b)(6). Leaf rates come from a hand-picked pilot of published opinions."
  outcomes: [sufficiently_pleaded, outside_pleading_review, converted_to_summary_judgment, insufficient_under_rule_8, insufficient_under_rule_9b]
  default_outcome: outside_pleading_review
}

fact requires_particularity: bool ~ bernoulli(0.5) {
  description: "Scenario input. Set true when the claim as evaluated depends on allegations of fraud or mistake subject to Rule 9(b)."
  cite: ["Fed. R. Civ. P. 9(b)"]
}

state motion_pending: bool = false {
  description: "A motion challenging this claim is pending under Fed. R. Civ. P. 12(b)(6)."
}

state outside_material_considered: bool = false {
  description: "Matters outside the pleadings were presented and accepted under Fed. R. Civ. P. 12(d)."
}

move file_motion_to_dismiss {
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Move to dismiss for failure to state a claim upon which relief can be granted."
  sets: { motion_pending = true }
  cite: ["Fed. R. Civ. P. 12(b)(6)"]
}

move accept_outside_material {
  actor: court
  jurisdiction: "us.supreme"
  description: "Consider matters outside the pleadings on the pending motion. Conversion requires a reasonable opportunity for all parties to present pertinent material."
  precondition: motion_pending
  sets: { outside_material_considered = true }
  cite: ["Fed. R. Civ. P. 12(d)"]
}

sublemma plausible_entitlement {
  jurisdiction: "us.supreme"
  description: "After disregarding conclusory allegations and accepting well-pleaded facts as true, the facts support a reasonable inference of entitlement to relief."
  prob: 0.333333333
  n_cases: 6
  cite: ["Ashcroft v. Iqbal, 556 U.S. 662, 678–79 (2009)", "Bell Atl. Corp. v. Twombly, 550 U.S. 544, 555–57, 570 (2007)", "Ashcroft v. Iqbal, 556 U.S. 662, 680–83 (2009)", "Starr v. Baca, 652 F.3d 1202, 1216–17 (9th Cir. 2011)", "Swanson v. Citibank, N.A., 614 F.3d 400, 404–05 (7th Cir. 2010)", "McCleary-Evans v. Md. Dep't of Transp., State Highway Admin., 780 F.3d 582, 585–88 (4th Cir. 2015)", "Amgen Inc. v. Harris, 577 U.S. 308, 311–12 (2016)"]
}

sublemma particular_circumstances {
  jurisdiction: "us.supreme"
  description: "The pleading states the circumstances constituting fraud or mistake with particularity. Mental conditions may be alleged generally, subject to Rule 8 plausibility."
  prob: 0.500000000
  n_cases: 6
  cite: ["Fed. R. Civ. P. 9(b)", "Ashcroft v. Iqbal, 556 U.S. 662, 686–87 (2009)", "United States ex rel. Grubbs v. Kanneganti, 565 F.3d 180, 190–92 (5th Cir. 2009)", "Foglia v. Renal Ventures Mgmt., LLC, 754 F.3d 153, 156–58 (3d Cir. 2014)", "United States ex rel. Chorches v. Am. Med. Response, Inc., 865 F.3d 71, 81–87 (2d Cir. 2017)", "United States ex rel. Grant v. United Airlines Inc., 912 F.3d 190, 196–99 (4th Cir. 2018)", "United States ex rel. Nathan v. Takeda Pharms. N. Am., Inc., 707 F.3d 451, 456–61 (4th Cir. 2013)", "Kearns v. Ford Motor Co., 567 F.3d 1120, 1125–27 (9th Cir. 2009)"]
}

rule rule_12d_conversion overrides rule_8_deficiency, rule_9b_deficiency, pleading_gate {
  jurisdiction: "us.supreme"
  description: "Treat the motion as one for summary judgment under Rule 56 when matters outside the pleadings are presented and the court does not exclude them."
  when: motion_pending and outside_material_considered
  yields: converted_to_summary_judgment
  cite: ["Fed. R. Civ. P. 12(d)"]
}

rule rule_8_deficiency {
  jurisdiction: "us.supreme"
  description: "A claim with insufficient well-pleaded factual content fails Rule 8(a)(2), regardless of particularity."
  when: motion_pending and not plausible_entitlement
  yields: insufficient_under_rule_8
  cite: ["Fed. R. Civ. P. 8(a)(2), 12(b)(6)", "Ashcroft v. Iqbal, 556 U.S. 662, 678–79 (2009)"]
}

rule rule_9b_deficiency overrides pleading_gate {
  jurisdiction: "us.supreme"
  description: "A plausible claim still fails if the circumstances subject to Rule 9(b) are insufficiently particular."
  when: motion_pending and plausible_entitlement and requires_particularity and not particular_circumstances
  yields: insufficient_under_rule_9b
  cite: ["Fed. R. Civ. P. 8(a)(2), 9(b), 12(b)(6)", "Ashcroft v. Iqbal, 556 U.S. 662, 686–87 (2009)"]
}

rule pleading_gate {
  jurisdiction: "us.supreme"
  description: "The claim clears the modeled pleading requirements only if Rule 8 is satisfied and any applicable Rule 9(b) requirement is also satisfied."
  when: motion_pending and plausible_entitlement and (not requires_particularity or particular_circumstances)
  yields: sufficiently_pleaded
  cite: ["Fed. R. Civ. P. 8(a)(2), 9(b), 12(b)(6)", "Ashcroft v. Iqbal, 556 U.S. 662, 678–79 (2009)"]
}

scenario fraud_claim {
  description: "One claim depending on fraud allegations. The pilot samples the two uncertain prongs independently."
  observe: { requires_particularity = true }
  moves: [file_motion_to_dismiss]
}

scenario ordinary_claim {
  description: "One ordinary civil claim challenged under Rule 12(b)(6)."
  observe: { requires_particularity = false }
  moves: [file_motion_to_dismiss]
}
