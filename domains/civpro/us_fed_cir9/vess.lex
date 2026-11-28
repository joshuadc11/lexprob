// Representative allegations on the section 17200 count in the first amended complaint.
domain Vess {
  jurisdiction: "us.fed.cir9"
  description: "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105–07 (9th Cir. 2003). Apply Rule 9(b) to the section 17200 count against one defendant at a time. The conspiracy allegations are common to both defendants. The funding and warning omissions represent two independent allegations against Novartis."
  outcomes: [independent_allegations_survive_rule_8_undecided, assess_remainder_under_rule_8, insufficient_under_rule_9b, fraud_averments_clear_rule_9b, outside_review]
  default_outcome: outside_review
}

fact funding_omission_alleged: bool ~ bernoulli(0.5) {
  description: "The complaint alleges this defendant negligently failed to disclose its financial relationship with the APA and CHADD."
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105 (9th Cir. 2003)"]
}
fact warning_omission_alleged: bool ~ bernoulli(0.5) {
  description: "The complaint alleges this defendant failed to warn consumers that the full range of Ritalin side effects had been inadequately studied."
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105 (9th Cir. 2003)"]
}

state fraud_challenge: bool = false {
  description: "This defendant has challenged the fraud pleading under Fed. R. Civ. P. 9(b)."
}
state sufficiency_motion: bool = false {
  description: "This defendant has moved under Fed. R. Civ. P. 12(b)(6)."
}

move challenge_fraud_averments {
  jurisdiction: "us.supreme"
  actor: defendant
  description: "Challenge whether the circumstances of the alleged fraud are pleaded with particularity."
  sets: { fraud_challenge = true }
  cite: ["Fed. R. Civ. P. 9(b)", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105–06 (9th Cir. 2003)"]
}
move file_sufficiency_motion {
  jurisdiction: "us.supreme"
  actor: defendant
  description: "Seek dismissal for failure to state a claim, putting the sufficiency of any remaining allegations at issue."
  sets: { sufficiency_motion = true }
  cite: ["Fed. R. Civ. P. 12(b)(6)", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1106 (9th Cir. 2003)"]
}

// Observed readings override these uncalibrated priors in all named scenarios.
sublemma fraud_particular {
  jurisdiction: "us.fed.cir9"
  description: "The fraud theory supplies sufficiently specific particulars of the alleged scheme. The complaint's general assertions about the conspiracy failed this inquiry."
  prob: 0.5
  n_cases: 0
  cite: ["Fed. R. Civ. P. 9(b)", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105–07 (9th Cir. 2003)"]
}
sublemma funding_read_independently {
  jurisdiction: "us.fed.cir9"
  description: "Read the alleged funding nondisclosure as negligent conduct that can support the count independently of the fraudulent conspiracy."
  prob: 0.5
  n_cases: 0
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1104–05 (9th Cir. 2003)"]
}
sublemma warning_read_independently {
  jurisdiction: "us.fed.cir9"
  description: "Read the alleged failure to warn about unstudied side effects as conduct independent of the fraudulent conspiracy."
  prob: 0.5
  n_cases: 0
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1104–05 (9th Cir. 2003)"]
}
sublemma independent_funding_omission {
  jurisdiction: "us.fed.cir9"
  description: "The funding allegation supplies a nonfraud basis for this defendant's section 17200 count."
  expr: funding_omission_alleged and funding_read_independently
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105–06 (9th Cir. 2003)"]
}
sublemma independent_warning_omission {
  jurisdiction: "us.fed.cir9"
  description: "The warning allegation supplies a nonfraud basis for this defendant's section 17200 count."
  expr: warning_omission_alleged and warning_read_independently
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1105–06 (9th Cir. 2003)"]
}

rule mixed_count overrides fraud_only_count {
  jurisdiction: "us.fed.cir9"
  description: "Disregard the deficient fraud allegations. The independent allegations remain. This defendant did not move under Rule 12(b)(6), and their Rule 8 sufficiency is undecided."
  when: fraud_challenge and not fraud_particular and (independent_funding_omission or independent_warning_omission) and not sufficiency_motion
  yields: independent_allegations_survive_rule_8_undecided
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1104–06 (9th Cir. 2003)"]
}
rule test_remainder overrides fraud_only_count {
  jurisdiction: "us.fed.cir9"
  description: "Disregard the deficient fraud allegations. Assess the independent allegations under Rule 8 on the pending Rule 12(b)(6) motion. This model leaves that inquiry open."
  when: fraud_challenge and not fraud_particular and (independent_funding_omission or independent_warning_omission) and sufficiency_motion
  yields: assess_remainder_under_rule_8
  cite: ["Fed. R. Civ. P. 8(a)(2), 12(b)(6)", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1104–06 (9th Cir. 2003)"]
}
rule fraud_only_count {
  jurisdiction: "us.fed.cir9"
  description: "The count depends entirely on the alleged fraudulent scheme. The failure to plead it with particularity defeats the count against this defendant."
  when: fraud_challenge and not fraud_particular
  yields: insufficient_under_rule_9b
  cite: ["Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1103–04, 1106–07 (9th Cir. 2003)"]
}
rule particular_fraud {
  jurisdiction: "us.fed.cir9"
  description: "The fraud allegations clear the particularity requirement. This result addresses only Rule 9(b)."
  when: fraud_challenge and fraud_particular
  yields: fraud_averments_clear_rule_9b
  cite: ["Fed. R. Civ. P. 9(b)", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1106 (9th Cir. 2003)"]
}

scenario "Novartis" {
  description: "Historical reading, section 17200. Novartis faced the common fraud theory and independent nondisclosure and warning allegations. It moved only under Rule 9(b). Vess, 317 F.3d at 1105–06."
  observe: { funding_omission_alleged = true, warning_omission_alleged = true, funding_read_independently = true, warning_read_independently = true, fraud_particular = false }
  moves: [challenge_fraud_averments]
}
scenario "American Psychiatric Association" {
  description: "Historical reading, section 17200. The asserted misrepresentations about diagnostic criteria and industry ties were part of the APA fraud theory. The independent omissions attributed to Novartis were not alleged against the APA. Vess, 317 F.3d at 1106–07."
  observe: { funding_omission_alleged = false, warning_omission_alleged = false, funding_read_independently = false, warning_read_independently = false, fraud_particular = false }
  moves: [challenge_fraud_averments, file_sufficiency_motion]
}
scenario "Novartis alternative reading" {
  description: "Counterfactual, same allegations and motion. Read both omissions as components of a unified fraud theory. Compare the effect on the count with the historical Novartis reading. Vess, 317 F.3d at 1103–06."
  observe: { funding_omission_alleged = true, warning_omission_alleged = true, funding_read_independently = false, warning_read_independently = false, fraud_particular = false }
  moves: [challenge_fraud_averments]
}
