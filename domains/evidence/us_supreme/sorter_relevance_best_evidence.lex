// Formalization of Federal Evidence Week 1: The Sorter, Relevance, Foundation, Authentication,
// Best Evidence (FRE 104, 401-403, 105, 601-603, 901-902, 1002-1004) & Old Chief v. United States.
// Evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain EvidenceSorterRelevanceBestEvidence {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal evidentiary threshold gates: FRE 104(a) preponderance vs. 104(b) conditional relevance, witness foundation (601-603), authentication (901-902), Best Evidence Rule (1002-1004), relevance (401-402), Rule 403 balancing, Old Chief felony-status stipulations, and Rule 105 limiting instructions."
  outcomes: [admitted, admitted_with_limiting_instruction, excluded_irrelevant, excluded_foundation_or_best_evidence, excluded_rule_403_or_old_chief]
  default_outcome: admitted
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact witness_competent_601: bool ~ bernoulli(0.95)
fact witness_oath_taken_603: bool ~ bernoulli(0.95)
fact proving_content_of_writing_1002: bool ~ bernoulli(0.35)
fact original_produced_1002: bool ~ bernoulli(0.40)
fact duplicate_offered_1003: bool ~ bernoulli(0.45)
fact genuine_authenticity_question_1003: bool ~ bernoulli(0.15)
fact original_lost_not_bad_faith_1004: bool ~ bernoulli(0.25)
fact self_authenticating_902: bool ~ bernoulli(0.25)
fact felony_status_element_issue: bool ~ bernoulli(0.15)
fact limited_purpose_admissibility: bool ~ bernoulli(0.25)

fact probative_value_strength: float ~ beta(3.5, 2.0)
fact unfair_prejudice_risk: float ~ beta(2.0, 3.0)
fact personal_knowledge_proof: float ~ beta(3.5, 1.5)
fact authentication_proof: float ~ beta(3.5, 1.5)
fact preliminary_104a_proof: float ~ beta(3.5, 1.5)

// --- Procedural Trial State ---
state defendant_offers_old_chief_stipulation: bool = false
state rule_105_instruction_requested: bool = false
state rule_403_objection_raised: bool = false

// --- Procedural Moves ---
move offer_old_chief_stipulation {
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Criminal defendant offers to stipulate to prior-conviction status to bar the prosecution from introducing the name and nature of the prior felony under Old Chief."
  sets: { defendant_offers_old_chief_stipulation = true }
  cite: ["Old Chief v. United States, 519 U.S. 172, 191-92 (1997)", "Fed. R. Evid. 403"]
}

move request_rule_105_limiting_instruction {
  actor: opponent
  jurisdiction: "us.supreme"
  description: "Party timely requests a Rule 105 instruction restricting evidence admissible for one purpose to its proper scope."
  sets: { rule_105_instruction_requested = true }
  cite: ["Fed. R. Evid. 105"]
}

move object_under_rule_403 {
  actor: opponent
  jurisdiction: "us.supreme"
  description: "Opposing party objects that probative value is substantially outweighed by a danger of unfair prejudice, confusion, or waste of time."
  sets: { rule_403_objection_raised = true }
  cite: ["Fed. R. Evid. 103(a)(1)", "Fed. R. Evid. 403"]
}

// --- Probabilistic Leaf Sublemmas & Derived Gates ---
sublemma passes_104a_preponderance {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 104(a): trial judge finds preliminary admissibility facts by a preponderance of the evidence (Bourjaily)."
  weigh: {
    3.6 * preliminary_104a_proof,
    bias: -1.6
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 104(a)", "Bourjaily v. United States, 483 U.S. 171, 175 (1987)"]
}

sublemma sufficient_personal_knowledge_602 {
  jurisdiction: "us.supreme"
  decider: "jury"
  description: "FRE 602 & 104(b): evidence sufficient to support a finding that the witness has personal knowledge of the matter."
  weigh: {
    3.8 * personal_knowledge_proof,
    bias: -1.4
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 602", "Fed. R. Evid. 104(b)"]
}

sublemma authenticated_901_or_902 {
  jurisdiction: "us.supreme"
  decider: "jury"
  description: "FRE 901(a) / 902: item is self-authenticating or supported by evidence sufficient to support a finding that it is what the proponent claims."
  weigh: {
    3.8 * authentication_proof,
    2.5 * self_authenticating_902,
    bias: -1.5
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 901(a)", "Fed. R. Evid. 902"]
}

sublemma relevant_under_401 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 401: evidence has any tendency to make a fact of consequence more or less probable than it would be without the evidence."
  weigh: {
    4.0 * probative_value_strength,
    bias: -1.2
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 401", "Fed. R. Evid. 402"]
}

sublemma prejudice_substantially_outweighs_403 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 403: danger of unfair prejudice, confusing the issues, or misleading the jury substantially outweighs probative value."
  weigh: {
    4.0 * unfair_prejudice_risk,
    -3.0 * probative_value_strength,
    bias: -0.6
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 403", "Old Chief v. United States, 519 U.S. 172, 180-84 (1997)"]
}

sublemma best_evidence_satisfied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 1002-1004: Original Document Rule is inapplicable, or satisfied by original, admissible Rule 1003 duplicate, or Rule 1004 excused absence."
  expr: (not proving_content_of_writing_1002) or original_produced_1002 or (duplicate_offered_1003 and (not genuine_authenticity_question_1003)) or original_lost_not_bad_faith_1004
  cite: ["Fed. R. Evid. 1002", "Fed. R. Evid. 1003", "Fed. R. Evid. 1004"]
}

sublemma foundation_gate_satisfied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Conjunctive threshold foundation: FRE 104(a) preponderance, witness competency (601), oath (603), personal knowledge (602/104(b)), authentication (901/902), and Best Evidence (1002-1004)."
  expr: passes_104a_preponderance and witness_competent_601 and witness_oath_taken_603 and sufficient_personal_knowledge_602 and authenticated_901_or_902 and best_evidence_satisfied
  cite: ["Fed. R. Evid. 104(a)", "Fed. R. Evid. 601", "Fed. R. Evid. 602", "Fed. R. Evid. 603", "Fed. R. Evid. 901(a)", "Fed. R. Evid. 1002"]
}

// --- Formal Deductive Skeleton (Strict Override Hierarchy) ---
rule exclude_irrelevant_402 overrides exclude_foundation_or_best_evidence, exclude_old_chief_felony_details, exclude_rule_403, admit_with_rule_105_instruction, admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Irrelevant evidence is never admissible under Fed. R. Evid. 402."
  when: not relevant_under_401
  yields: excluded_irrelevant
  cite: ["Fed. R. Evid. 401", "Fed. R. Evid. 402"]
}

rule exclude_foundation_or_best_evidence overrides exclude_old_chief_felony_details, exclude_rule_403, admit_with_rule_105_instruction, admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Exclude when any threshold foundation gate fails (104(a), 601-603, 901-902, or 1002-1004 Best Evidence)."
  when: relevant_under_401 and (not foundation_gate_satisfied)
  yields: excluded_foundation_or_best_evidence
  cite: ["Fed. R. Evid. 104(a)", "Fed. R. Evid. 602", "Fed. R. Evid. 901(a)", "Fed. R. Evid. 1002"]
}

rule exclude_old_chief_felony_details overrides exclude_rule_403, admit_with_rule_105_instruction, admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Old Chief rule: when a defendant offers to stipulate to felony-convict status, admitting the name and nature of the prior felony is an abuse of discretion under Rule 403."
  when: relevant_under_401 and foundation_gate_satisfied and felony_status_element_issue and defendant_offers_old_chief_stipulation
  yields: excluded_rule_403_or_old_chief
  cite: ["Old Chief v. United States, 519 U.S. 172, 191-92 (1997)", "Fed. R. Evid. 403"]
}

rule exclude_rule_403 overrides admit_with_rule_105_instruction, admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 403 balancing exclusion when unfair prejudice substantially outweighs probative value."
  when: relevant_under_401 and foundation_gate_satisfied and rule_403_objection_raised and prejudice_substantially_outweighs_403
  yields: excluded_rule_403_or_old_chief
  cite: ["Fed. R. Evid. 403"]
}

rule admit_with_rule_105_instruction overrides admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Evidence admissible for a limited purpose is admitted with a mandatory Rule 105 limiting instruction upon timely request."
  when: relevant_under_401 and foundation_gate_satisfied and limited_purpose_admissibility and rule_105_instruction_requested
  yields: admitted_with_limiting_instruction
  cite: ["Fed. R. Evid. 105"]
}

rule admit_evidence {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Relevant evidence satisfying all threshold foundation, authentication, Best Evidence, and Rule 403 gates is admissible."
  when: relevant_under_401 and foundation_gate_satisfied
  yields: admitted
  cite: ["Fed. R. Evid. 402"]
}

// --- Exam Scenarios ---
scenario "Old Chief Felony-Status Stipulation (Rule 403)" {
  observe: {
    relevant_under_401 = true,
    passes_104a_preponderance = true,
    sufficient_personal_knowledge_602 = true,
    authenticated_901_or_902 = true,
    witness_competent_601 = true,
    witness_oath_taken_603 = true,
    proving_content_of_writing_1002 = false,
    felony_status_element_issue = true
  }
  moves: [offer_old_chief_stipulation, object_under_rule_403]
}

scenario "Best Evidence Failure — Unexcused Copy With Authenticity Dispute (FRE 1002-1003)" {
  observe: {
    relevant_under_401 = true,
    passes_104a_preponderance = true,
    sufficient_personal_knowledge_602 = true,
    authenticated_901_or_902 = true,
    witness_competent_601 = true,
    witness_oath_taken_603 = true,
    proving_content_of_writing_1002 = true,
    original_produced_1002 = false,
    duplicate_offered_1003 = true,
    genuine_authenticity_question_1003 = true,
    original_lost_not_bad_faith_1004 = false
  }
  moves: []
}

scenario "Limited-Purpose Evidence With Rule 105 Limiting Instruction" {
  observe: {
    relevant_under_401 = true,
    passes_104a_preponderance = true,
    sufficient_personal_knowledge_602 = true,
    authenticated_901_or_902 = true,
    witness_competent_601 = true,
    witness_oath_taken_603 = true,
    proving_content_of_writing_1002 = false,
    felony_status_element_issue = false,
    limited_purpose_admissibility = true,
    prejudice_substantially_outweighs_403 = false
  }
  moves: [object_under_rule_403, request_rule_105_limiting_instruction]
}
