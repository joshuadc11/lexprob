// Formalization of Federal Hearsay Doctrine (Fed. R. Evid. 801-804) & Sixth Amendment Confrontation Clause.
// Doctrinally authored skeleton (U.S. Const. amend. VI, Fed. R. Evid. 801-804, Crawford v. Washington);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain FederalHearsayAndConfrontation {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal hearsay admissibility (Fed. R. Evid. 801-804: definition, 801(d) exclusions, 803(1)/(2)/(6) exceptions, 804 unavailability) strictly overridden by the Sixth Amendment Confrontation Clause (Crawford v. Washington) for testimonial statements against a criminal defendant."
  outcomes: [admitted_not_hearsay, admitted_exception, excluded_hearsay, excluded_confrontation_clause]
  default_outcome: admitted_not_hearsay
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact criminal_prosecution: bool ~ bernoulli(0.55)
fact out_of_court_statement: bool ~ bernoulli(0.90)
fact offered_for_truth: bool ~ bernoulli(0.80)
fact rule_801d_exclusion: bool ~ bernoulli(0.20)
fact declarant_testifies_at_trial: bool ~ bernoulli(0.25)
fact prior_opportunity_to_cross_examine: bool ~ bernoulli(0.15)
fact primary_purpose_prosecution: float ~ beta(3.0, 2.5)
fact ongoing_emergency_strength: float ~ beta(2.0, 3.0)
fact startling_event_excitement: float ~ beta(2.5, 2.5)
fact contemporaneous_perception: float ~ beta(2.0, 3.0)
fact regular_course_reliability: float ~ beta(2.5, 2.5)
fact unavailability_showing: float ~ beta(2.5, 2.5)
fact rule_804b_qualifying_strength: float ~ beta(2.0, 3.0)

// --- Trial Procedural State ---
state hearsay_objection_raised: bool = false
state confrontation_objection_raised: bool = false
state business_record_foundation_laid: bool = false
state unavailability_asserted: bool = false

// --- Evidentiary Moves ---
move object_hearsay {
  actor: opponent
  jurisdiction: "us.supreme"
  description: "Opposing party lodges a timely hearsay objection under Fed. R. Evid. 802."
  sets: { hearsay_objection_raised = true }
  cite: ["Fed. R. Evid. 103(a)(1)", "Fed. R. Evid. 802"]
}

move raise_confrontation_clause {
  actor: defendant
  jurisdiction: "us.const"
  description: "Criminal defendant invokes the Sixth Amendment Confrontation Clause against a testimonial out-of-court statement."
  sets: { confrontation_objection_raised = true }
  cite: ["U.S. Const. amend. VI", "Crawford v. Washington, 541 U.S. 36, 53-54 (2004)"]
}

move lay_business_record_foundation {
  actor: proponent
  jurisdiction: "us.supreme"
  description: "Proponent lays custodian or Rule 902(11) certification foundation for a record of a regularly conducted activity."
  sets: { business_record_foundation_laid = true }
  cite: ["Fed. R. Evid. 803(6)", "Fed. R. Evid. 902(11)"]
}

move establish_unavailability {
  actor: proponent
  jurisdiction: "us.supreme"
  description: "Proponent moves to establish that the declarant is unavailable as a witness under Fed. R. Evid. 804(a)."
  sets: { unavailability_asserted = true }
  cite: ["Fed. R. Evid. 804(a)"]
}

// --- Evaluative Leaf Sublemmas & Gates ---
sublemma is_hearsay_statement {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 801(c)-(d) definition: an out-of-court statement offered to prove the truth of the matter asserted and not excluded as non-hearsay under Rule 801(d)."
  expr: out_of_court_statement and offered_for_truth and (not rule_801d_exclusion)
  cite: ["Fed. R. Evid. 801(c)", "Fed. R. Evid. 801(d)"]
}

sublemma statement_is_testimonial {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Primary-purpose test: whether the statement was made primarily to establish past events potentially relevant to later criminal prosecution rather than to meet an ongoing emergency."
  weigh: {
    3.6 * primary_purpose_prosecution,
    -2.8 * ongoing_emergency_strength,
    bias: -0.6
  } -> logistic
  n_cases: 0
  cite: ["Crawford v. Washington, 541 U.S. 36, 68 (2004)", "Davis v. Washington, 547 U.S. 813, 822 (2006)", "Ohio v. Clark, 576 U.S. 237, 244-46 (2015)"]
}

sublemma present_sense_impression_803_1 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 803(1): statement describing or explaining an event made while or immediately after the declarant perceived it."
  weigh: {
    3.4 * contemporaneous_perception,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 803(1)"]
}

sublemma excited_utterance_803_2 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 803(2): statement relating to a startling event or condition made while the declarant was under the stress of excitement that it caused."
  weigh: {
    3.6 * startling_event_excitement,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 803(2)", "White v. Illinois, 502 U.S. 346, 355-56 (1992)"]
}

sublemma business_record_803_6 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 803(6): record made at or near the time by someone with knowledge and kept in the course of a regularly conducted activity."
  weigh: {
    3.6 * regular_course_reliability,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 803(6)"]
}

sublemma declarant_unavailable_804a {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 804(a): declarant is exempted by privilege, refuses to testify, lacks memory, is dead/ill, or cannot be procured by process."
  weigh: {
    3.6 * unavailability_showing,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 804(a)"]
}

sublemma rule_804b_exception_met {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 804(b): statement satisfies former testimony, dying declaration, statement against interest, or forfeiture by wrongdoing."
  weigh: {
    3.4 * rule_804b_qualifying_strength,
    bias: -1.7
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 804(b)"]
}

// --- Formalistic Deductive Skeleton (Constitutional Supremacy Over FRE) ---
rule confrontation_clause_bar overrides not_offered_for_truth_or_801d, fre_803_exception_admits, fre_804_exception_admits, hearsay_rule_802_excludes, default_admitted_nonhearsay {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Sixth Amendment Confrontation Clause strictly bars testimonial hearsay offered against a criminal defendant unless the declarant testifies at trial or is unavailable with a prior opportunity for cross-examination, overriding any FRE exception."
  when: criminal_prosecution and confrontation_objection_raised and is_hearsay_statement and statement_is_testimonial and (not declarant_testifies_at_trial) and (not prior_opportunity_to_cross_examine)
  yields: excluded_confrontation_clause
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "Crawford v. Washington, 541 U.S. 36, 53-54, 68 (2004)"]
}

rule not_offered_for_truth_or_801d overrides fre_803_exception_admits, fre_804_exception_admits, hearsay_rule_802_excludes, default_admitted_nonhearsay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Statements not constituting hearsay under Rule 801(c)-(d), or admitted without objection, are not barred by Rule 802."
  when: (not is_hearsay_statement) or (not hearsay_objection_raised)
  yields: admitted_not_hearsay
  n_cases: 0
  cite: ["Fed. R. Evid. 801(c)-(d)", "Fed. R. Evid. 802"]
}

rule fre_803_exception_admits overrides fre_804_exception_admits, hearsay_rule_802_excludes, default_admitted_nonhearsay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Hearsay falling within Rule 803(1) present sense impression, 803(2) excited utterance, or 803(6) business records is admissible regardless of declarant availability."
  when: is_hearsay_statement and (present_sense_impression_803_1 or excited_utterance_803_2 or (business_record_foundation_laid and business_record_803_6))
  yields: admitted_exception
  n_cases: 0
  cite: ["Fed. R. Evid. 803(1)", "Fed. R. Evid. 803(2)", "Fed. R. Evid. 803(6)"]
}

rule fre_804_exception_admits overrides hearsay_rule_802_excludes, default_admitted_nonhearsay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Hearsay is admissible under Rule 804 only when the declarant is unavailable under 804(a) and a 804(b) exception applies."
  when: is_hearsay_statement and unavailability_asserted and declarant_unavailable_804a and rule_804b_exception_met
  yields: admitted_exception
  n_cases: 0
  cite: ["Fed. R. Evid. 804(a)-(b)"]
}

rule hearsay_rule_802_excludes overrides default_admitted_nonhearsay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Hearsay not covered by a federal statute or FRE exception is inadmissible upon timely objection."
  when: is_hearsay_statement and hearsay_objection_raised
  yields: excluded_hearsay
  n_cases: 0
  cite: ["Fed. R. Evid. 802"]
}

rule default_admitted_nonhearsay {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Fallback admission for non-hearsay evidence."
  when: true
  yields: admitted_not_hearsay
  n_cases: 0
  cite: ["Fed. R. Evid. 402"]
}

// --- Default Scenarios ---
scenario "Testimonial Police Interview vs. Excited Utterance (Crawford Override)" {
  observe: {
    criminal_prosecution = true,
    out_of_court_statement = true,
    offered_for_truth = true,
    rule_801d_exclusion = false,
    declarant_testifies_at_trial = false,
    prior_opportunity_to_cross_examine = false,
    statement_is_testimonial = true,
    excited_utterance_803_2 = true
  }
  moves: [object_hearsay, raise_confrontation_clause]
}

scenario "Civil Business Record With Custodian Foundation (Rule 803(6))" {
  observe: {
    criminal_prosecution = false,
    out_of_court_statement = true,
    offered_for_truth = true,
    rule_801d_exclusion = false,
    regular_course_reliability = 0.90
  }
  moves: [object_hearsay, lay_business_record_foundation]
}
