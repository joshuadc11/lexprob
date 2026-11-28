// Formalization of Federal Evidentiary Privileges (FRE 501-502, Upjohn, Zolin, Hickman,
// Trammel, Jaffee) and Categorical Policy Exclusions (FRE 407-412).
// Evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain FederalPrivilegesAndPolicyExclusions {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal evidentiary privileges (Attorney-Client under Upjohn/Zolin, FRE 502 waiver protections, Work Product under Hickman/Rule 26(b)(3), Spousal Testimonial under Trammel, Psychotherapist-Patient under Jaffee) and categorical policy exclusions (FRE 407 subsequent remedial measures, 408 compromise, 409 medical payments, 410 pleas, 411 insurance, 412 Rape Shield)."
  outcomes: [excluded_privileged, excluded_work_product, excluded_policy_407_to_412, admitted_exception_or_waived]
  default_outcome: admitted_exception_or_waived
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact attorney_client_communication: bool ~ bernoulli(0.25)
fact communication_confidential: bool ~ bernoulli(0.80)
fact purpose_seeking_legal_advice: bool ~ bernoulli(0.75)
fact privilege_waived_voluntarily: bool ~ bernoulli(0.15)
fact inadvertent_disclosure_in_federal_proceeding: bool ~ bernoulli(0.10)
fact reasonable_steps_prevent_and_rectify_502b: bool ~ bernoulli(0.70)
fact crime_fraud_future_wrongdoing_zolin: bool ~ bernoulli(0.10)

fact work_product_prepared_for_litigation: bool ~ bernoulli(0.20)
fact opinion_work_product_mental_impressions: bool ~ bernoulli(0.45)

fact spousal_adverse_testimony_criminal_trammel: bool ~ bernoulli(0.10)
fact witness_spouse_elects_to_testify: bool ~ bernoulli(0.40)
fact confidential_marital_communication: bool ~ bernoulli(0.10)
fact psychotherapist_patient_jaffee: bool ~ bernoulli(0.10)

fact policy_407_subsequent_remedial_measure: bool ~ bernoulli(0.15)
fact policy_407_offered_for_culpability_or_defect: bool ~ bernoulli(0.70)
fact policy_408_compromise_negotiation: bool ~ bernoulli(0.15)
fact policy_408_offered_for_validity_amount_or_impeach: bool ~ bernoulli(0.70)
fact policy_409_offer_to_pay_medical: bool ~ bernoulli(0.10)
fact policy_409_accompanying_statement_of_fault: bool ~ bernoulli(0.40)
fact policy_410_withdrawn_plea_or_discussion: bool ~ bernoulli(0.10)
fact policy_411_liability_insurance_for_fault: bool ~ bernoulli(0.10)
fact policy_412_victim_sexual_behavior_or_predisposition: bool ~ bernoulli(0.10)
fact policy_412_constitutional_or_specific_source_exception: bool ~ bernoulli(0.20)

fact substantial_need_and_undue_hardship_proof: float ~ beta(2.0, 3.0)

// --- Procedural Trial State ---
state privilege_or_policy_objection_raised: bool = false

// --- Procedural Moves ---
move assert_privilege_or_policy_exclusion {
  actor: holder
  jurisdiction: "us.supreme"
  description: "Privilege holder or opposing party timely asserts an evidentiary privilege (FRE 501-502), work-product protection (Rule 26(b)(3)), or categorical policy exclusion (FRE 407-412)."
  sets: { privilege_or_policy_objection_raised = true }
  cite: ["Fed. R. Evid. 103(a)(1)", "Fed. R. Evid. 501"]
}

// --- Evaluative Leaf Sublemmas & Derived Gates ---
sublemma substantial_need_and_undue_hardship {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Fed. R. Civ. P. 26(b)(3)(A)(ii) & Hickman: party shows substantial need for ordinary fact work product and inability to obtain its substantial equivalent without undue hardship."
  weigh: {
    3.8 * substantial_need_and_undue_hardship_proof,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Civ. P. 26(b)(3)(A)(ii)", "Hickman v. Taylor, 329 U.S. 495, 511-12 (1947)"]
}

sublemma privilege_not_waived_under_502 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 502(a)-(b): privilege is preserved if not voluntarily waived, or if an inadvertent federal disclosure meets Rule 502(b) reasonable prevention and prompt rectification."
  expr: (not privilege_waived_voluntarily) or (inadvertent_disclosure_in_federal_proceeding and reasonable_steps_prevent_and_rectify_502b)
  cite: ["Fed. R. Evid. 502(a)", "Fed. R. Evid. 502(b)"]
}

sublemma attorney_client_privilege_holds {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Strict conjunctive Attorney-Client Privilege (Upjohn / Zolin): client-attorney communication AND confidential AND for legal advice AND not waived (FRE 502) AND not in furtherance of future crime/fraud."
  expr: attorney_client_communication and communication_confidential and purpose_seeking_legal_advice and privilege_not_waived_under_502 and (not crime_fraud_future_wrongdoing_zolin)
  cite: ["Upjohn Co. v. United States, 449 U.S. 383, 389-94 (1981)", "United States v. Zolin, 491 U.S. 554, 562-63 (1989)", "Fed. R. Evid. 501"]
}

sublemma spousal_or_psychotherapist_privilege_holds {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Federal common-law privileges under FRE 501: Spousal Testimonial Privilege (Trammel — witness-spouse alone holds privilege), Confidential Marital Communications, or Psychotherapist-Patient Privilege (Jaffee)."
  expr: (spousal_adverse_testimony_criminal_trammel and (not witness_spouse_elects_to_testify)) or (confidential_marital_communication and communication_confidential and privilege_not_waived_under_502) or (psychotherapist_patient_jaffee and communication_confidential and privilege_not_waived_under_502)
  cite: ["Trammel v. United States, 445 U.S. 40, 53 (1980)", "Jaffee v. Redmond, 518 U.S. 1, 15 (1996)", "Fed. R. Evid. 501"]
}

sublemma policy_407_to_412_bar_triggered {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Categorical policy exclusion triggered under FRE 407, 408(a), 409 (excluding payment only, NOT accompanying statements of fault), 410(a), 411, or 412(a)-(b)."
  expr: (policy_407_subsequent_remedial_measure and policy_407_offered_for_culpability_or_defect) or (policy_408_compromise_negotiation and policy_408_offered_for_validity_amount_or_impeach) or (policy_409_offer_to_pay_medical and (not policy_409_accompanying_statement_of_fault)) or policy_410_withdrawn_plea_or_discussion or policy_411_liability_insurance_for_fault or (policy_412_victim_sexual_behavior_or_predisposition and (not policy_412_constitutional_or_specific_source_exception))
  cite: ["Fed. R. Evid. 407", "Fed. R. Evid. 408(a)", "Fed. R. Evid. 409", "Fed. R. Evid. 410(a)", "Fed. R. Evid. 411", "Fed. R. Evid. 412(a)"]
}

// --- Formal Deductive Skeleton (Strict Override Hierarchy) ---
rule exclude_attorney_client_privilege overrides exclude_spousal_or_psychotherapist_privilege, exclude_opinion_work_product, exclude_ordinary_work_product, exclude_policy_407_to_412, admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Exclude confidential attorney-client communications protected under Upjohn and FRE 501-502."
  when: privilege_or_policy_objection_raised and attorney_client_privilege_holds
  yields: excluded_privileged
  cite: ["Upjohn Co. v. United States, 449 U.S. 383, 389-94 (1981)", "Fed. R. Evid. 501"]
}

rule exclude_spousal_or_psychotherapist_privilege overrides exclude_opinion_work_product, exclude_ordinary_work_product, exclude_policy_407_to_412, admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Exclude communications or testimony protected by Trammel spousal testimonial privilege, marital confidences, or Jaffee psychotherapist-patient privilege."
  when: privilege_or_policy_objection_raised and spousal_or_psychotherapist_privilege_holds
  yields: excluded_privileged
  cite: ["Trammel v. United States, 445 U.S. 40, 53 (1980)", "Jaffee v. Redmond, 518 U.S. 1, 15 (1996)"]
}

rule exclude_opinion_work_product overrides exclude_ordinary_work_product, exclude_policy_407_to_412, admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Hickman & Rule 26(b)(3)(B): attorney mental impressions, conclusions, opinions, or legal theories receive near-absolute protection against disclosure."
  when: privilege_or_policy_objection_raised and work_product_prepared_for_litigation and opinion_work_product_mental_impressions and privilege_not_waived_under_502
  yields: excluded_work_product
  cite: ["Hickman v. Taylor, 329 U.S. 495, 510-12 (1947)", "Fed. R. Civ. P. 26(b)(3)(B)"]
}

rule exclude_ordinary_work_product overrides exclude_policy_407_to_412, admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Rule 26(b)(3)(A): ordinary fact work product prepared in anticipation of litigation is protected unless the requesting party shows substantial need and undue hardship."
  when: privilege_or_policy_objection_raised and work_product_prepared_for_litigation and (not opinion_work_product_mental_impressions) and privilege_not_waived_under_502 and (not substantial_need_and_undue_hardship)
  yields: excluded_work_product
  cite: ["Fed. R. Civ. P. 26(b)(3)(A)(ii)", "Hickman v. Taylor, 329 U.S. 495, 509-12 (1947)"]
}

rule exclude_policy_407_to_412 overrides admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Exclude evidence barred by categorical social-policy exclusions (FRE 407-412)."
  when: privilege_or_policy_objection_raised and policy_407_to_412_bar_triggered
  yields: excluded_policy_407_to_412
  cite: ["Fed. R. Evid. 407", "Fed. R. Evid. 408(a)", "Fed. R. Evid. 409", "Fed. R. Evid. 410(a)", "Fed. R. Evid. 411", "Fed. R. Evid. 412(a)"]
}

rule admit_unprivileged_or_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Admit evidence when no privilege or policy bar applies, or an exception (e.g. Zolin crime-fraud, FRE 409 accompanying fault statement, Trammel willing witness-spouse, FRE 408(b)) permits admission."
  when: true
  yields: admitted_exception_or_waived
  cite: ["Fed. R. Evid. 402", "Fed. R. Evid. 408(b)", "Fed. R. Evid. 409"]
}

// --- Scenarios ---
scenario "Attorney-Client Privilege Pierced by Zolin Crime-Fraud Exception" {
  observe: {
    attorney_client_communication = true,
    communication_confidential = true,
    purpose_seeking_legal_advice = true,
    privilege_waived_voluntarily = false,
    crime_fraud_future_wrongdoing_zolin = true,
    work_product_prepared_for_litigation = false,
    spousal_adverse_testimony_criminal_trammel = false,
    confidential_marital_communication = false,
    psychotherapist_patient_jaffee = false,
    policy_407_subsequent_remedial_measure = false,
    policy_408_compromise_negotiation = false,
    policy_409_offer_to_pay_medical = false,
    policy_410_withdrawn_plea_or_discussion = false,
    policy_411_liability_insurance_for_fault = false,
    policy_412_victim_sexual_behavior_or_predisposition = false
  }
  moves: [assert_privilege_or_policy_exclusion]
}

scenario "FRE 409 — Accompanying Statement of Fault Is NOT Excluded" {
  observe: {
    attorney_client_communication = false,
    work_product_prepared_for_litigation = false,
    spousal_adverse_testimony_criminal_trammel = false,
    confidential_marital_communication = false,
    psychotherapist_patient_jaffee = false,
    policy_407_subsequent_remedial_measure = false,
    policy_408_compromise_negotiation = false,
    policy_409_offer_to_pay_medical = true,
    policy_409_accompanying_statement_of_fault = true,
    policy_410_withdrawn_plea_or_discussion = false,
    policy_411_liability_insurance_for_fault = false,
    policy_412_victim_sexual_behavior_or_predisposition = false
  }
  moves: [assert_privilege_or_policy_exclusion]
}

scenario "Jaffee v. Redmond Psychotherapist-Patient Privilege (FRE 501)" {
  observe: {
    attorney_client_communication = false,
    work_product_prepared_for_litigation = false,
    spousal_adverse_testimony_criminal_trammel = false,
    confidential_marital_communication = false,
    psychotherapist_patient_jaffee = true,
    communication_confidential = true,
    privilege_waived_voluntarily = false
  }
  moves: [assert_privilege_or_policy_exclusion]
}
