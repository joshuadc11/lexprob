// Formalization of Federal Evidence Week 3 (Credibility / Impeachment: FRE 607, 608, 609, 613,
// 801(d)(1)(B) / Abel / Tome) & Week 5 (Lay & Expert Opinions: FRE 701-703, 2023 FRE 702 Amendment,
// Daubert, and Smith v. Arizona Sixth Amendment Confrontation override).
// Evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain EvidenceImpeachmentAndOpinions {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal witness impeachment (FRE 607, Abel bias, 608(b) no-extrinsic bar, 609 prior convictions, 613(b), Tome 801(d)(1)(B) pre-motive rehabilitation) and lay/expert opinions (FRE 701, 2023 FRE 702 Daubert 104(a) preponderance gate, FRE 703, and Smith v. Arizona Confrontation Clause override)."
  outcomes: [admitted_impeachment_or_rehab, admitted_lay_or_expert_opinion, excluded_608b_no_extrinsic, excluded_609_or_tome, excluded_701_or_702_daubert, excluded_smith_confrontation]
  default_outcome: admitted_lay_or_expert_opinion
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact criminal_case: bool ~ bernoulli(0.60)
fact impeachment_issue: bool ~ bernoulli(0.50)
fact bias_impeachment_abel: bool ~ bernoulli(0.15)
fact specific_untruthful_act_608b: bool ~ bernoulli(0.20)
fact extrinsic_evidence_offered: bool ~ bernoulli(0.40)
fact prior_conviction_609: bool ~ bernoulli(0.20)
fact conviction_is_crimen_falsi_609a2: bool ~ bernoulli(0.25)
fact witness_is_criminal_defendant: bool ~ bernoulli(0.45)
fact conviction_older_than_10_years_609b: bool ~ bernoulli(0.20)
fact prior_consistent_rehab_801d1b: bool ~ bernoulli(0.15)
fact made_before_motive_to_fabricate_tome: bool ~ bernoulli(0.50)
fact prior_inconsistent_613b: bool ~ bernoulli(0.15)
fact opportunity_to_explain_or_deny_613b: bool ~ bernoulli(0.75)

fact expert_opinion_offered: bool ~ bernoulli(0.40)
fact lay_opinion_offered: bool ~ bernoulli(0.25)
fact surrogate_relays_absent_analyst_notes_for_truth: bool ~ bernoulli(0.15)
fact absent_analyst_notes_testimonial: bool ~ bernoulli(0.70)
fact prior_cross_of_absent_analyst: bool ~ bernoulli(0.10)

fact conviction_probative_vs_prejudice: float ~ beta(2.5, 2.5)
fact daubert_reliability_proof: float ~ beta(3.0, 2.0)
fact lay_perception_and_helpfulness: float ~ beta(3.0, 2.0)

// --- Procedural Trial State ---
state confrontation_objection_raised: bool = false
state daubert_motion_filed: bool = false

// --- Procedural Moves ---
move invoke_smith_confrontation {
  actor: defendant
  jurisdiction: "us.const"
  description: "Criminal defendant objects under the Sixth Amendment Confrontation Clause to a surrogate expert relaying an absent analyst's testimonial statements for their truth (Smith v. Arizona)."
  sets: { confrontation_objection_raised = true }
  cite: ["U.S. Const. amend. VI", "Smith v. Arizona, 602 U.S. 779, 795-96 (2024)"]
}

move file_daubert_702_challenge {
  actor: opponent
  jurisdiction: "us.supreme"
  description: "Opposing party moves to exclude expert testimony under FRE 702 and Daubert, triggering the judge's FRE 104(a) preponderance gatekeeping duty."
  sets: { daubert_motion_filed = true }
  cite: ["Fed. R. Evid. 702", "Daubert v. Merrell Dow Pharms., Inc., 509 U.S. 579, 592-94 (1993)"]
}

// --- Probabilistic Leaf Sublemmas ---
sublemma passes_609a1b_defendant_balancing {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 609(a)(1)(B): for a criminal defendant witness, probative value of a non-crimen-falsi felony conviction outweighs its prejudicial effect."
  weigh: {
    3.6 * conviction_probative_vs_prejudice,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 609(a)(1)(B)"]
}

sublemma passes_609b_stale_reverse_balancing {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 609(b): for convictions over 10 years old, probative value substantially outweighs prejudicial effect (strict reverse balancing)."
  weigh: {
    3.8 * conviction_probative_vs_prejudice,
    bias: -2.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 609(b)"]
}

sublemma passes_701_lay_opinion_gate {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 701: lay opinion is rationally based on the witness's perception, helpful to clearly understanding testimony, and not based on scientific/technical/specialized knowledge."
  weigh: {
    3.6 * lay_perception_and_helpfulness,
    bias: -1.6
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 701"]
}

sublemma passes_702_daubert_preponderance_2023 {
  jurisdiction: "us.supreme"
  decider: "judge"
  effective_from: "2023-12-01"
  description: "Amended FRE 702 (eff. Dec. 1, 2023) & Daubert: proponent demonstrates by a FRE 104(a) preponderance that expert testimony is based on sufficient facts/data, reliable principles/methods, and reliable application to the facts."
  weigh: {
    3.8 * daubert_reliability_proof,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 702", "Daubert v. Merrell Dow Pharms., Inc., 509 U.S. 579, 592-94 (1993)", "Fed. R. Evid. 104(a)"]
}

// --- Formal Deductive Skeleton (Strict Override Hierarchy) ---
rule smith_v_arizona_confrontation_bar overrides exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay, admit_bias_extrinsic_abel, exclude_608b_extrinsic_bar, admit_609a2_crimen_falsi, exclude_609b_stale, exclude_609a1b_defendant, admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Smith v. Arizona (Sixth Amendment override): a surrogate expert may not relay an absent analyst's testimonial statements for their truth under FRE 703 without prior cross-examination."
  when: criminal_case and expert_opinion_offered and confrontation_objection_raised and surrogate_relays_absent_analyst_notes_for_truth and absent_analyst_notes_testimonial and (not prior_cross_of_absent_analyst)
  yields: excluded_smith_confrontation
  cite: ["U.S. Const. amend. VI", "Smith v. Arizona, 602 U.S. 779, 795-96 (2024)", "Fed. R. Evid. 703"]
}

rule exclude_608b_extrinsic_bar overrides admit_bias_extrinsic_abel, admit_609a2_crimen_falsi, exclude_609b_stale, exclude_609a1b_defendant, admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 608(b) strict ban: extrinsic evidence is NEVER admissible to prove specific instances of a witness's untruthfulness (questioner must take the witness's answer on cross)."
  when: impeachment_issue and specific_untruthful_act_608b and extrinsic_evidence_offered and (not bias_impeachment_abel)
  yields: excluded_608b_no_extrinsic
  cite: ["Fed. R. Evid. 608(b)"]
}

rule admit_bias_extrinsic_abel overrides admit_609a2_crimen_falsi, exclude_609b_stale, exclude_609a1b_defendant, admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "United States v. Abel: witness bias is always relevant and may be proved by extrinsic evidence (not barred by Rule 608(b))."
  when: impeachment_issue and bias_impeachment_abel
  yields: admitted_impeachment_or_rehab
  cite: ["United States v. Abel, 469 U.S. 45, 52 (1984)", "Fed. R. Evid. 607"]
}

rule exclude_609b_stale overrides admit_609a2_crimen_falsi, exclude_609a1b_defendant, admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 609(b): convictions over 10 years old are excluded unless probative value substantially outweighs prejudicial effect."
  when: impeachment_issue and prior_conviction_609 and conviction_older_than_10_years_609b and (not passes_609b_stale_reverse_balancing)
  yields: excluded_609_or_tome
  cite: ["Fed. R. Evid. 609(b)"]
}

rule admit_609a2_crimen_falsi overrides exclude_609a1b_defendant, admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 609(a)(2): recent convictions involving a dishonest act or false statement (crimen falsi) MUST be admitted without Rule 403 balancing."
  when: impeachment_issue and prior_conviction_609 and conviction_is_crimen_falsi_609a2 and (not conviction_older_than_10_years_609b)
  yields: admitted_impeachment_or_rehab
  cite: ["Fed. R. Evid. 609(a)(2)"]
}

rule exclude_609a1b_defendant overrides admit_609_conviction, exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 609(a)(1)(B): exclude non-crimen-falsi felony conviction against a criminal defendant unless probative value outweighs prejudicial effect."
  when: impeachment_issue and prior_conviction_609 and witness_is_criminal_defendant and (not conviction_is_crimen_falsi_609a2) and (not passes_609a1b_defendant_balancing)
  yields: excluded_609_or_tome
  cite: ["Fed. R. Evid. 609(a)(1)(B)"]
}

rule admit_609_conviction overrides exclude_tome_post_motive, admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Admit qualifying prior conviction for impeachment under FRE 609."
  when: impeachment_issue and prior_conviction_609
  yields: admitted_impeachment_or_rehab
  cite: ["Fed. R. Evid. 609(a)(1)"]
}

rule exclude_tome_post_motive overrides admit_impeachment_fallback, exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Tome v. United States & FRE 801(d)(1)(B)(i): a prior consistent statement offered to rebut recent fabrication is inadmissible unless made BEFORE the alleged motive to fabricate arose."
  when: impeachment_issue and prior_consistent_rehab_801d1b and (not made_before_motive_to_fabricate_tome)
  yields: excluded_609_or_tome
  cite: ["Tome v. United States, 513 U.S. 150, 156 (1995)", "Fed. R. Evid. 801(d)(1)(B)"]
}

rule admit_impeachment_fallback overrides exclude_702_daubert, admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Admit permissible impeachment or rehabilitation (FRE 607, 608(a), 613(b) prior inconsistent statements, or Tome pre-motive prior consistent statements)."
  when: impeachment_issue and ((not prior_inconsistent_613b) or opportunity_to_explain_or_deny_613b)
  yields: admitted_impeachment_or_rehab
  cite: ["Fed. R. Evid. 607", "Fed. R. Evid. 613(b)", "Fed. R. Evid. 801(d)(1)(B)"]
}

rule exclude_702_daubert overrides admit_702_expert, exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  effective_from: "2023-12-01"
  description: "FRE 702 (2023 amendment) & Daubert: exclude expert testimony when proponent fails to establish reliability and reliable application by a FRE 104(a) preponderance."
  when: expert_opinion_offered and daubert_motion_filed and (not passes_702_daubert_preponderance_2023)
  yields: excluded_701_or_702_daubert
  cite: ["Fed. R. Evid. 702", "Daubert v. Merrell Dow Pharms., Inc., 509 U.S. 579, 592-94 (1993)"]
}

rule admit_702_expert overrides exclude_701_lay, admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Admit expert opinion satisfying FRE 702 / Daubert reliability and Confrontation gates."
  when: expert_opinion_offered
  yields: admitted_lay_or_expert_opinion
  cite: ["Fed. R. Evid. 702", "Fed. R. Evid. 703"]
}

rule exclude_701_lay overrides admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 701: exclude lay opinion lacking rational perception basis, helpfulness, or crossing into Rule 702 specialized knowledge."
  when: lay_opinion_offered and (not passes_701_lay_opinion_gate)
  yields: excluded_701_or_702_daubert
  cite: ["Fed. R. Evid. 701"]
}

rule admit_701_lay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Admit lay opinion meeting FRE 701 perception and helpfulness requirements."
  when: true
  yields: admitted_lay_or_expert_opinion
  cite: ["Fed. R. Evid. 701"]
}

// --- Exam Scenarios ---
scenario "Smith v. Arizona Surrogate Expert Confrontation Bar (Sixth Amendment)" {
  as_of: "2025-01-15"
  observe: {
    criminal_case = true,
    impeachment_issue = false,
    expert_opinion_offered = true,
    surrogate_relays_absent_analyst_notes_for_truth = true,
    absent_analyst_notes_testimonial = true,
    prior_cross_of_absent_analyst = false,
    passes_702_daubert_preponderance_2023 = true
  }
  moves: [invoke_smith_confrontation, file_daubert_702_challenge]
}

scenario "FRE 608(b) Extrinsic Evidence Strictly Barred (Take the Answer)" {
  observe: {
    impeachment_issue = true,
    specific_untruthful_act_608b = true,
    extrinsic_evidence_offered = true,
    bias_impeachment_abel = false,
    expert_opinion_offered = false
  }
  moves: []
}

scenario "United States v. Abel — Extrinsic Evidence Permitted for Witness Bias" {
  observe: {
    impeachment_issue = true,
    bias_impeachment_abel = true,
    specific_untruthful_act_608b = true,
    extrinsic_evidence_offered = true,
    expert_opinion_offered = false
  }
  moves: []
}
