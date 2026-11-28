// Formalization of Criminal Procedure: Adversary System — Drawer 1: Right to Counsel, Self-Representation & Ineffective Assistance of Counsel.
// Doctrinally authored skeleton (U.S. Const. amend. VI & XIV, Gideon, Argersinger/Scott, Rothgery, Wade, Ross, Ake, Faretta/Edwards, Strickland, Cronic, McCoy, Cuyler);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain CrimProCounselAndIAC {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Sixth and Fourteenth Amendment right to counsel (Gideon, Argersinger/Scott actual-imprisonment gate, Rothgery attachment, Wade critical stages, Ross first appeal, Ake experts), Faretta/Edwards self-representation, Strickland two-prong conjunctive IAC, and structural presumed-prejudice overrides (Cronic, McCoy, Cuyler)."
  outcomes: [structural_reversal_presumed_prejudice, relief_granted_strickland_iac, self_representation_permitted, counsel_or_expert_required, relief_denied_conviction_affirmed]
  default_outcome: relief_denied_conviction_affirmed
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact felony_charge: bool ~ bernoulli(0.65)
fact actual_imprisonment_imposed: bool ~ bernoulli(0.45)
fact formal_adversarial_proceedings_initiated: bool ~ bernoulli(0.90)
fact critical_stage_proceeding: bool ~ bernoulli(0.85)
fact first_appeal_as_of_right: bool ~ bernoulli(0.20)
fact indigent_defendant: bool ~ bernoulli(0.80)
fact mental_condition_significant_factor: bool ~ bernoulli(0.20)
fact complete_denial_or_breakdown_of_counsel: bool ~ bernoulli(0.08)
fact counsel_conceded_guilt_over_objection: bool ~ bernoulli(0.10)
fact actual_conflict_adversely_affected_performance: bool ~ bernoulli(0.10)
fact severe_mental_illness_impairing_trial_competence: bool ~ bernoulli(0.10)
fact competence_and_waiver_clarity: float ~ beta(3.0, 2.5)
fact counsel_deficiency_strength: float ~ beta(2.5, 3.0)
fact outcome_prejudice_strength: float ~ beta(2.5, 3.0)

// --- Procedural State ---
state counsel_requested_or_denied: bool = false
state ake_expert_requested: bool = false
state faretta_self_rep_invoked: bool = false
state client_explicitly_objected_to_concession: bool = false
state iac_claim_raised: bool = false

// --- Procedural Moves ---
move deny_appointed_counsel {
  actor: court
  jurisdiction: "us.const"
  description: "Trial court declines to appoint counsel for an indigent defendant at a criminal proceeding."
  sets: { counsel_requested_or_denied = true }
  cite: ["U.S. Const. amend. VI", "Gideon v. Wainwright, 372 U.S. 335, 344 (1963)"]
}

move request_ake_expert {
  actor: defendant
  jurisdiction: "us.const"
  description: "Indigent defendant makes a preliminary showing that sanity or mental condition will be a significant factor at trial and requests expert assistance."
  sets: { ake_expert_requested = true }
  cite: ["U.S. Const. amend. XIV, § 1", "Ake v. Oklahoma, 470 U.S. 68, 83 (1985)"]
}

move invoke_faretta_self_representation {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant timely and unequivocally invokes the Sixth Amendment right to waive counsel and proceed pro se."
  sets: { faretta_self_rep_invoked = true }
  cite: ["U.S. Const. amend. VI", "Faretta v. California, 422 U.S. 806, 835 (1975)"]
}

move client_objects_to_guilt_concession {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant expressly and insistently objects to defense counsel's strategy of conceding guilt to the jury."
  sets: { client_explicitly_objected_to_concession = true }
  cite: ["U.S. Const. amend. VI", "McCoy v. Louisiana, 584 U.S. 414, 427-28 (2018)"]
}

move assert_strickland_iac_claim {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant challenges conviction or sentence on Sixth Amendment ineffective-assistance-of-counsel grounds."
  sets: { iac_claim_raised = true }
  cite: ["U.S. Const. amend. VI", "Strickland v. Washington, 466 U.S. 668, 687 (1984)"]
}

// --- Evaluative Leaf Sublemmas & Doctrinal Gates ---
sublemma sixth_amendment_counsel_attaches {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Right to counsel triggers for felonies (Gideon) or misdemeanors resulting in actual imprisonment (Argersinger/Scott), once adversarial judicial proceedings attach (Rothgery) at a critical stage (Wade), or on a first appeal as of right (Ross)."
  expr: ((felony_charge or actual_imprisonment_imposed) and formal_adversarial_proceedings_initiated and critical_stage_proceeding) or first_appeal_as_of_right
  cite: ["Gideon v. Wainwright, 372 U.S. 335, 344 (1963)", "Argersinger v. Hamlin, 407 U.S. 25, 37 (1972)", "Scott v. Illinois, 440 U.S. 367, 373-74 (1979)", "Rothgery v. Gillespie Cnty., 554 U.S. 191, 213 (2008)", "United States v. Wade, 388 U.S. 218, 227 (1967)", "Ross v. Moffitt, 417 U.S. 600, 610 (1974)"]
}

sublemma faretta_waiver_knowing_and_competent {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Whether the defendant knowingly, intelligently, and voluntarily waives counsel after Faretta warnings and does not fall within Indiana v. Edwards gray-area mental illness."
  weigh: {
    3.6 * competence_and_waiver_clarity,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Faretta v. California, 422 U.S. 806, 835 (1975)", "Indiana v. Edwards, 554 U.S. 164, 177-78 (2008)"]
}

sublemma deficient_performance {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Strickland Prong 1: whether counsel's representation fell below an objective standard of reasonableness prevailing under professional norms."
  weigh: {
    3.6 * counsel_deficiency_strength,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Strickland v. Washington, 466 U.S. 668, 687-88 (1984)"]
}

sublemma strickland_prejudice {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Strickland Prong 2: whether there is a reasonable probability that, but for counsel's unprofessional errors, the result of the proceeding would have been different."
  weigh: {
    3.6 * outcome_prejudice_strength,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Strickland v. Washington, 466 U.S. 668, 694 (1984)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule mccoy_autonomy_structural_error overrides cronic_complete_denial_structural_error, cuyler_actual_conflict_override, strickland_conjunctive_iac, faretta_self_representation_granted, right_to_counsel_or_ake_mandate, counsel_claim_denied {
  jurisdiction: "us.const"
  decider: "panel"
  description: "Sixth Amendment client autonomy: when defense counsel concedes guilt over the defendant's explicit, insistent objection, structural error requires automatic reversal without Strickland prejudice (distinguishing Florida v. Nixon silence)."
  when: counsel_conceded_guilt_over_objection and client_explicitly_objected_to_concession
  yields: structural_reversal_presumed_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "McCoy v. Louisiana, 584 U.S. 414, 427-28 (2018)", "Florida v. Nixon, 543 U.S. 175, 189 (2004)"]
}

rule cronic_complete_denial_structural_error overrides cuyler_actual_conflict_override, strickland_conjunctive_iac, faretta_self_representation_granted, right_to_counsel_or_ake_mandate, counsel_claim_denied {
  jurisdiction: "us.const"
  decider: "panel"
  description: "Complete denial of counsel at a critical stage or total failure to subject the prosecution's case to meaningful adversarial testing triggers presumed prejudice under Cronic."
  when: sixth_amendment_counsel_attaches and complete_denial_or_breakdown_of_counsel
  yields: structural_reversal_presumed_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "United States v. Cronic, 466 U.S. 648, 659 (1984)"]
}

rule cuyler_actual_conflict_override overrides strickland_conjunctive_iac, faretta_self_representation_granted, right_to_counsel_or_ake_mandate, counsel_claim_denied {
  jurisdiction: "us.const"
  decider: "panel"
  description: "Where an actual conflict of interest adversely affected defense counsel's performance, prejudice is presumed without requiring a full Strickland outcome showing."
  when: sixth_amendment_counsel_attaches and iac_claim_raised and actual_conflict_adversely_affected_performance
  yields: structural_reversal_presumed_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "Cuyler v. Sullivan, 446 U.S. 335, 348-50 (1980)"]
}

rule strickland_conjunctive_iac overrides faretta_self_representation_granted, right_to_counsel_or_ake_mandate, counsel_claim_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Strict two-prong conjunctive Strickland gate: IAC relief requires BOTH deficient performance AND a reasonable probability of a different outcome."
  when: sixth_amendment_counsel_attaches and iac_claim_raised and deficient_performance and strickland_prejudice
  yields: relief_granted_strickland_iac
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "Strickland v. Washington, 466 U.S. 668, 687 (1984)"]
}

rule faretta_self_representation_granted overrides right_to_counsel_or_ake_mandate, counsel_claim_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "A competent defendant who knowingly and voluntarily waives counsel has a Sixth Amendment right to self-representation unless severe mental illness bars trial self-representation under Indiana v. Edwards."
  when: faretta_self_rep_invoked and faretta_waiver_knowing_and_competent and (not severe_mental_illness_impairing_trial_competence)
  yields: self_representation_permitted
  n_cases: 0
  cite: ["Faretta v. California, 422 U.S. 806, 835 (1975)", "Indiana v. Edwards, 554 U.S. 164, 177-78 (2008)"]
}

rule right_to_counsel_or_ake_mandate overrides counsel_claim_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "An indigent defendant is entitled to appointed counsel where the Sixth/Fourteenth Amendment right attaches, and to Ake psychiatric expert assistance when mental condition is a significant factor."
  when: indigent_defendant and ((counsel_requested_or_denied and sixth_amendment_counsel_attaches) or (ake_expert_requested and mental_condition_significant_factor))
  yields: counsel_or_expert_required
  n_cases: 0
  cite: ["Gideon v. Wainwright, 372 U.S. 335, 344 (1963)", "Scott v. Illinois, 440 U.S. 367, 373-74 (1979)", "Ake v. Oklahoma, 470 U.S. 68, 83 (1985)"]
}

rule counsel_claim_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Absent structural error, conjunctive Strickland satisfaction, valid Faretta invocation, or an attached right to counsel/expert assistance, relief is denied."
  when: true
  yields: relief_denied_conviction_affirmed
  n_cases: 0
  cite: ["Strickland v. Washington, 466 U.S. 668, 687 (1984)", "Scott v. Illinois, 440 U.S. 367, 373-74 (1979)"]
}

// --- Default Scenarios ---
scenario "McCoy Guilt Concession Over Client's Explicit Objection" {
  observe: {
    felony_charge = true,
    formal_adversarial_proceedings_initiated = true,
    critical_stage_proceeding = true,
    counsel_conceded_guilt_over_objection = true,
    strickland_prejudice = false
  }
  moves: [client_objects_to_guilt_concession, assert_strickland_iac_claim]
}

scenario "Strickland IAC Claim on Felony Conviction" {
  observe: {
    felony_charge = true,
    formal_adversarial_proceedings_initiated = true,
    critical_stage_proceeding = true,
    complete_denial_or_breakdown_of_counsel = false,
    counsel_conceded_guilt_over_objection = false,
    actual_conflict_adversely_affected_performance = false,
    counsel_deficiency_strength = 0.80,
    outcome_prejudice_strength = 0.70
  }
  moves: [assert_strickland_iac_claim]
}

scenario "Fine-Only Misdemeanor Without Actual Imprisonment (Scott v. Illinois)" {
  observe: {
    felony_charge = false,
    actual_imprisonment_imposed = false,
    first_appeal_as_of_right = false,
    indigent_defendant = true,
    complete_denial_or_breakdown_of_counsel = false,
    counsel_conceded_guilt_over_objection = false
  }
  moves: [deny_appointed_counsel]
}
