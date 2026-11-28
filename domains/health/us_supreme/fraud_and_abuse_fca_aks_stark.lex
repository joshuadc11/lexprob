// Federal Healthcare Fraud and Abuse: False Claims Act, Anti-Kickback Statute & Stark Law.
domain HealthcareFraudAbuse {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal healthcare fraud and abuse enforcement gates: False Claims Act (31 U.S.C. § 3729, SuperValu subjective scienter, Escobar demanding materiality), Anti-Kickback Statute (42 U.S.C. § 1320a-7b(b)/(g), Greber one-purpose test, OIG safe harbors), and strict-liability Stark Law (42 U.S.C. § 1395nn)."
  outcomes: [
    aks_criminal_and_fca_liability,
    fca_treble_liability,
    stark_strict_liability_denial,
    safe_harbor_or_exception_protected,
    no_fraud_or_abuse_liability
  ]
  default_outcome: no_fraud_or_abuse_liability
}

// --- Exogenous Factual Inputs ---
fact federal_program_claim_submitted: bool ~ bernoulli(0.85) {
  description: "Claim for payment or approval was presented to a federal healthcare program (e.g., Medicare or Medicaid)."
  cite: ["31 U.S.C. § 3729(a)(1)(A)"]
}

fact claim_factually_or_legally_false: bool ~ bernoulli(0.55) {
  description: "Claim contains an affirmative misstatement or an implied false certification half-truth."
  cite: ["31 U.S.C. § 3729(a)(1)(A)", "Universal Health Servs., Inc. v. United States ex rel. Escobar, 579 U.S. 176, 187-88 (2016)"]
}

fact remuneration_offered_or_paid: bool ~ bernoulli(0.45) {
  description: "Remuneration (direct or indirect, cash or in-kind) was offered, paid, solicited, or received."
  cite: ["42 U.S.C. § 1320a-7b(b)"]
}

fact physician_dhs_referral: bool ~ bernoulli(0.40) {
  description: "Physician referred a Medicare patient for Designated Health Services (DHS)."
  cite: ["42 U.S.C. § 1395nn(a)(1)"]
}

fact financial_relationship_with_dhs_entity: bool ~ bernoulli(0.45) {
  description: "Referring physician or immediate family member has an ownership, investment, or compensation arrangement with the DHS entity."
  cite: ["42 U.S.C. § 1395nn(a)(2)"]
}

fact government_paid_despite_actual_knowledge: bool ~ bernoulli(0.15) {
  description: "Government regularly paid the particular type of claim in full despite actual knowledge of the underlying violation."
  cite: ["Universal Health Servs., Inc. v. United States ex rel. Escobar, 579 U.S. 176, 194-95 (2016)"]
}

// --- Compliance & Safe-Harbor States ---
state aks_safe_harbor_satisfied: bool = false {
  description: "Arrangement strictly satisfies every element of an OIG regulatory safe harbor under 42 C.F.R. § 1001.952."
}

state stark_exception_satisfied: bool = false {
  description: "Financial relationship strictly satisfies a statutory or regulatory Stark Law exception."
}

// --- Compliance Moves ---
move structure_within_aks_safe_harbor {
  actor: provider
  jurisdiction: "us.supreme"
  description: "Structure remuneration squarely within all elements of an OIG Anti-Kickback Safe Harbor."
  sets: { aks_safe_harbor_satisfied = true }
  cite: ["42 C.F.R. § 1001.952"]
}

move structure_within_stark_exception {
  actor: provider
  jurisdiction: "us.supreme"
  description: "Structure physician financial relationship strictly within a Stark Law statutory or regulatory exception."
  sets: { stark_exception_satisfied = true }
  cite: ["42 U.S.C. § 1395nn(b)", "42 C.F.R. § 411.355", "42 C.F.R. § 411.357"]
}

// --- Evaluative Leaf Sublemmas ---
sublemma fca_subjective_scienter {
  jurisdiction: "us.supreme"
  decider: "jury"
  description: "Defendant acted with actual knowledge, deliberate ignorance, or reckless disregard based on its contemporaneous subjective belief (SuperValu)."
  quote: "The FCA's scienter element refers to respondents' knowledge and subjective beliefs—not to what an objectively reasonable person may have known or believed."
  prob: 0.65
  n_cases: 0
  cite: ["31 U.S.C. § 3729(b)(1)", "United States ex rel. Schutte v. SuperValu Inc., 598 U.S. 739, 749-52 (2023)"]
}

sublemma fca_escobar_materiality {
  jurisdiction: "us.supreme"
  decider: "jury"
  description: "Noncompliance was material to the government's payment decision under Escobar's demanding, holistic standard."
  weigh: {
    -2.6 * government_paid_despite_actual_knowledge,
    bias: 1.3
  } -> logistic
  n_cases: 0
  cite: ["31 U.S.C. § 3729(b)(4)", "Universal Health Servs., Inc. v. United States ex rel. Escobar, 579 U.S. 176, 191-96 (2016)"]
}

sublemma aks_one_purpose_to_induce {
  jurisdiction: "us.fed.cir3"
  decider: "jury"
  description: "Even one purpose of the knowing and willful remuneration was to induce federal healthcare program referrals (Greber)."
  prob: 0.70
  n_cases: 0
  cite: ["42 U.S.C. § 1320a-7b(b)", "United States v. Greber, 760 F.2d 68, 69-72 (3d Cir. 1985)"]
}

sublemma aca_aks_fca_taint_active {
  jurisdiction: "us.supreme"
  decider: "judge"
  effective_from: "2010-03-23"
  description: "Post-2010 Affordable Care Act provision establishing that a claim resulting from an AKS violation constitutes a false claim under the FCA."
  expr: federal_program_claim_submitted
  cite: ["42 U.S.C. § 1320a-7b(g)"]
}

// --- Formalistic Doctrinal Gates ---
rule aks_safe_harbor_shield {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 100
  description: "An arrangement meeting every requirement of an OIG safe harbor is immunized from Anti-Kickback liability."
  when: remuneration_offered_or_paid and aks_safe_harbor_satisfied and not (physician_dhs_referral and financial_relationship_with_dhs_entity and not stark_exception_satisfied) and not (federal_program_claim_submitted and claim_factually_or_legally_false and fca_subjective_scienter and fca_escobar_materiality)
  yields: safe_harbor_or_exception_protected
  n_cases: 0
  cite: ["42 C.F.R. § 1001.952"]
}

rule aks_violation_and_aca_fca_taint {
  jurisdiction: "us.supreme"
  decider: "jury"
  priority: 90
  description: "Knowing and willful remuneration with at least one referral-inducement purpose outside a safe harbor violates the AKS and taints resulting federal claims under the FCA."
  when: remuneration_offered_or_paid and not aks_safe_harbor_satisfied and aks_one_purpose_to_induce and aca_aks_fca_taint_active
  yields: aks_criminal_and_fca_liability
  n_cases: 0
  cite: ["42 U.S.C. § 1320a-7b(b)", "42 U.S.C. § 1320a-7b(g)", "United States v. Greber, 760 F.2d 68, 69-72 (3d Cir. 1985)"]
}

rule stark_strict_liability_prohibition {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 80
  description: "Stark Law imposes strict civil liability (regardless of intent) when a physician refers Medicare DHS to an entity with a non-exempt financial relationship."
  when: physician_dhs_referral and financial_relationship_with_dhs_entity and not stark_exception_satisfied
  yields: stark_strict_liability_denial
  n_cases: 0
  cite: ["42 U.S.C. § 1395nn(a)(1)"]
}

rule fca_direct_or_implied_certification {
  jurisdiction: "us.supreme"
  decider: "jury"
  priority: 70
  description: "False Claims Act treble damages require strict conjunction of a federal claim, falsity, subjective scienter (SuperValu), and demanding materiality (Escobar)."
  when: federal_program_claim_submitted and claim_factually_or_legally_false and fca_subjective_scienter and fca_escobar_materiality
  yields: fca_treble_liability
  n_cases: 0
  cite: ["31 U.S.C. § 3729(a)(1)(A)", "31 U.S.C. § 3729(a)(1)(B)", "United States ex rel. Schutte v. SuperValu Inc., 598 U.S. 739, 749-52 (2023)", "Universal Health Servs., Inc. v. United States ex rel. Escobar, 579 U.S. 176, 180-82 (2016)"]
}

rule stark_exception_shield {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 60
  description: "A DHS referral backed by a compliant Stark Law statutory or regulatory exception is lawfully payable."
  when: physician_dhs_referral and financial_relationship_with_dhs_entity and stark_exception_satisfied
  yields: safe_harbor_or_exception_protected
  n_cases: 0
  cite: ["42 U.S.C. § 1395nn(b)", "42 C.F.R. § 411.355", "42 C.F.R. § 411.357"]
}

// --- Scenarios ---
scenario "Stark Law Strict Liability Without Corrupt Intent" {
  description: "Physician refers Medicare DHS to an owned imaging center without a Stark exception, even with zero corrupt intent."
  observe: {
    federal_program_claim_submitted = true,
    claim_factually_or_legally_false = false,
    remuneration_offered_or_paid = false,
    physician_dhs_referral = true,
    financial_relationship_with_dhs_entity = true,
    fca_subjective_scienter = false
  }
  moves: []
}

scenario "SuperValu Subjective Scienter With Escobar Materiality" {
  description: "Pharmacy knowingly submits inflated usual-and-customary claims while contemporaneously believing its reporting is false."
  observe: {
    federal_program_claim_submitted = true,
    claim_factually_or_legally_false = true,
    remuneration_offered_or_paid = false,
    physician_dhs_referral = false,
    fca_subjective_scienter = true,
    government_paid_despite_actual_knowledge = false
  }
  moves: []
}

scenario "Greber Consulting Kickback Tainted Under ACA 1320a-7b(g)" {
  description: "Diagnostic lab pays physician consulting fees partly to induce Medicare referrals without satisfying an OIG safe harbor."
  observe: {
    federal_program_claim_submitted = true,
    remuneration_offered_or_paid = true,
    aks_one_purpose_to_induce = true,
    physician_dhs_referral = false
  }
  moves: []
}
