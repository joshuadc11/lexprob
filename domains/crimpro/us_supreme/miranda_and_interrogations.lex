// Formalization of Fifth & Fourteenth Amendment Confessions, Miranda Custodial Interrogation, Invocations, Waivers, and Exceptions.
// Doctrinally authored skeleton (U.S. Const. amends. V & XIV, Connelly, Mincey, Miranda, Berkemer, J.D.B., Innis, Thompkins, Mosley, Davis, Edwards, Shatzer, Quarles, Harris, Patane, Seibert, Elstad);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain MirandaAndInterrogations {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Fifth and Fourteenth Amendment interrogation law: Due Process involuntariness (Connelly / Mincey), Miranda conjunctive custody-and-interrogation trigger (Berkemer, J.D.B., Innis), waiver and unambiguous invocations (Thompkins, Mosley, Davis, Edwards, Shatzer 14-day break), public-safety, impeachment, physical-fruits, and two-step interrogation rules (Quarles, Harris, Patane, Seibert, Elstad)."
  outcomes: [barred_all_uses_involuntary, suppressed_case_in_chief_only, admitted_impeachment_only, admitted_physical_fruits, admitted_statement]
  default_outcome: admitted_statement
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact coercive_police_activity: bool ~ bernoulli(0.15)
fact routine_traffic_stop_only: bool ~ bernoulli(0.25)
fact juvenile_age_known_to_officer: bool ~ bernoulli(0.15)
fact express_questioning: bool ~ bernoulli(0.75)
fact miranda_warnings_given: bool ~ bernoulli(0.65)
fact unambiguous_silence_invoked: bool ~ bernoulli(0.15)
fact mosley_scrupulously_honored: bool ~ bernoulli(0.50)
fact unambiguous_counsel_invoked: bool ~ bernoulli(0.15)
fact suspect_reinitiated_communication: bool ~ bernoulli(0.20)
fact fourteen_day_break_in_custody: bool ~ bernoulli(0.10)
fact immediate_public_safety_threat: bool ~ bernoulli(0.10)
fact offered_for_impeachment_only: bool ~ bernoulli(0.15)
fact derivative_physical_evidence_only: bool ~ bernoulli(0.15)
fact deliberate_two_step_question_first: bool ~ bernoulli(0.10)
fact curative_measures_taken: bool ~ bernoulli(0.30)
fact will_overborne_coercion_strength: float ~ beta(2.0, 3.5)
fact custody_restraint_degree: float ~ beta(3.0, 2.5)
fact functional_equivalent_likelihood: float ~ beta(2.5, 2.5)
fact waiver_knowing_voluntary_strength: float ~ beta(3.0, 2.5)

// --- Procedural State ---
state suppression_motion_filed: bool = false
state suspect_invoked_silence: bool = false
state suspect_invoked_counsel: bool = false
state post_warning_statement_obtained: bool = false

// --- Investigative & Litigation Moves ---
move file_confession_suppression_motion {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to suppress custodial statements or derivative evidence under the Fifth and Fourteenth Amendments."
  sets: { suppression_motion_filed = true }
  cite: ["U.S. Const. amend. V", "Miranda v. Arizona, 384 U.S. 436, 444, 478-79 (1966)"]
}

move invoke_right_to_silence {
  actor: suspect
  jurisdiction: "us.const"
  description: "Suspect unambiguously invokes the Fifth Amendment right to remain silent and cut off questioning."
  sets: { suspect_invoked_silence = true }
  cite: ["Michigan v. Mosley, 423 U.S. 96, 103-04 (1975)", "Berghuis v. Thompkins, 560 U.S. 370, 381-82 (2010)"]
}

move invoke_right_to_counsel {
  actor: suspect
  jurisdiction: "us.const"
  description: "Suspect unambiguously requests counsel, triggering the Edwards bright-line bar on police-initiated reinterrogation."
  sets: { suspect_invoked_counsel = true }
  cite: ["Edwards v. Arizona, 451 U.S. 477, 484-85 (1981)", "Davis v. United States, 512 U.S. 452, 459 (1994)"]
}

move administer_midstream_warnings {
  actor: government
  jurisdiction: "us.supreme"
  description: "Officers administer Miranda warnings after obtaining an initial unwarned statement and elicit a second confession."
  sets: { post_warning_statement_obtained = true }
  cite: ["Missouri v. Seibert, 542 U.S. 600, 622 (2004)", "Oregon v. Elstad, 470 U.S. 298, 309 (1985)"]
}

// --- Evaluative Leaf Sublemmas & Conjunctive Gates ---
sublemma due_process_involuntary {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Fourteenth Amendment voluntariness: coercive police activity (necessary predicate under Connelly) overbore the suspect's will under the totality of the circumstances."
  weigh: {
    3.8 * will_overborne_coercion_strength,
    bias: -2.2
  } -> logistic
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Colorado v. Connelly, 479 U.S. 157, 163-67 (1986)", "Mincey v. Arizona, 437 U.S. 385, 398-402 (1978)"]
}

sublemma miranda_custody {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Miranda custody prong: objective restraint on freedom of movement of the degree associated with a formal arrest (considering known juvenile age under J.D.B., excluding routine traffic stops under Berkemer)."
  weigh: {
    3.6 * custody_restraint_degree,
    0.8 * juvenile_age_known_to_officer,
    -2.2 * routine_traffic_stop_only,
    bias: -1.7
  } -> logistic
  n_cases: 0
  cite: ["Miranda v. Arizona, 384 U.S. 436, 444 (1966)", "Berkemer v. McCarty, 468 U.S. 420, 440-42 (1984)", "J.D.B. v. North Carolina, 564 U.S. 261, 277 (2011)"]
}

sublemma miranda_interrogation {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Miranda interrogation prong: express questioning or its functional equivalent — words or actions police should know are reasonably likely to elicit an incriminating response (Innis)."
  weigh: {
    3.4 * express_questioning,
    3.0 * functional_equivalent_likelihood,
    bias: -2.2
  } -> logistic
  n_cases: 0
  cite: ["Rhode Island v. Innis, 446 U.S. 291, 300-02 (1980)"]
}

sublemma miranda_triggered {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Strict conjunctive Miranda trigger: both custody AND interrogation must hold simultaneously."
  expr: miranda_custody and miranda_interrogation
  cite: ["Miranda v. Arizona, 384 U.S. 436, 444 (1966)", "Rhode Island v. Innis, 446 U.S. 291, 300-01 (1980)"]
}

sublemma valid_miranda_waiver {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Whether the government proves by a preponderance that the suspect knowingly and voluntarily waived Miranda rights (including implied waiver after understanding warnings under Thompkins)."
  weigh: {
    3.6 * waiver_knowing_voluntary_strength,
    bias: -1.7
  } -> logistic
  n_cases: 0
  cite: ["Colorado v. Connelly, 479 U.S. 157, 168 (1986)", "Berghuis v. Thompkins, 560 U.S. 370, 384-86 (2010)"]
}

sublemma edwards_bar_violated {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Edwards bright-line counsel bar: violated when suspect unambiguously invoked counsel and police reinitiated questioning without suspect reinitiation and without a 14-day break in custody (Shatzer)."
  expr: suspect_invoked_counsel and unambiguous_counsel_invoked and (not suspect_reinitiated_communication) and (not fourteen_day_break_in_custody)
  cite: ["Edwards v. Arizona, 451 U.S. 477, 484-85 (1981)", "Davis v. United States, 512 U.S. 452, 459 (1994)", "Maryland v. Shatzer, 559 U.S. 98, 110 (2010)"]
}

sublemma mosley_silence_violated {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Mosley silence rule: violated when suspect unambiguously invoked the right to remain silent and police failed to scrupulously honor the right to cut off questioning."
  expr: suspect_invoked_silence and unambiguous_silence_invoked and (not mosley_scrupulously_honored)
  cite: ["Michigan v. Mosley, 423 U.S. 96, 104 (1975)", "Berghuis v. Thompkins, 560 U.S. 370, 381-82 (2010)"]
}

sublemma miranda_violation_occurred {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Miranda violation when custodial interrogation occurs without valid warnings/waiver, in violation of Edwards or Mosley, or via deliberate uncurated two-step questioning (Seibert)."
  expr: miranda_triggered and (not immediate_public_safety_threat) and ((not miranda_warnings_given) or (not valid_miranda_waiver) or edwards_bar_violated or mosley_silence_violated or (post_warning_statement_obtained and deliberate_two_step_question_first and (not curative_measures_taken)))
  cite: ["Miranda v. Arizona, 384 U.S. 436, 478-79 (1966)", "Missouri v. Seibert, 542 U.S. 600, 622 (2004)", "Oregon v. Elstad, 470 U.S. 298, 309 (1985)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule involuntary_confession_barred_all_uses overrides quarles_public_safety_admits, patane_physical_fruits_admitted, harris_impeachment_use_admitted, miranda_suppresses_case_in_chief, statement_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "A confession obtained through coercive police conduct that overbears the suspect's will violates Due Process and is inadmissible for ALL purposes, including impeachment (Mincey / Connelly)."
  when: suppression_motion_filed and coercive_police_activity and due_process_involuntary
  yields: barred_all_uses_involuntary
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Colorado v. Connelly, 479 U.S. 157, 167 (1986)", "Mincey v. Arizona, 437 U.S. 385, 398, 402 (1978)"]
}

rule quarles_public_safety_admits overrides patane_physical_fruits_admitted, harris_impeachment_use_admitted, miranda_suppresses_case_in_chief, statement_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Under the Quarles public-safety exception, unwarned custodial questions prompted by an objectively immediate threat to public safety are admissible."
  when: suppression_motion_filed and miranda_triggered and immediate_public_safety_threat
  yields: admitted_statement
  n_cases: 0
  cite: ["New York v. Quarles, 467 U.S. 649, 655-56 (1984)"]
}

rule patane_physical_fruits_admitted overrides harris_impeachment_use_admitted, miranda_suppresses_case_in_chief, statement_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Failure to give Miranda warnings does not require suppression of nontestimonial physical fruits derived from a voluntary unwarned statement (Patane)."
  when: suppression_motion_filed and miranda_violation_occurred and derivative_physical_evidence_only
  yields: admitted_physical_fruits
  n_cases: 0
  cite: ["United States v. Patane, 542 U.S. 630, 636-37 (2004)"]
}

rule harris_impeachment_use_admitted overrides miranda_suppresses_case_in_chief, statement_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "A voluntary statement taken in violation of Miranda may be used to impeach the defendant's inconsistent trial testimony (Harris v. New York)."
  when: suppression_motion_filed and miranda_violation_occurred and offered_for_impeachment_only
  yields: admitted_impeachment_only
  n_cases: 0
  cite: ["Harris v. New York, 401 U.S. 222, 226 (1971)"]
}

rule miranda_suppresses_case_in_chief overrides statement_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Statements obtained in violation of Miranda, Edwards, Mosley, or Seibert are inadmissible in the prosecution's case-in-chief."
  when: suppression_motion_filed and miranda_violation_occurred
  yields: suppressed_case_in_chief_only
  n_cases: 0
  cite: ["Miranda v. Arizona, 384 U.S. 436, 479 (1966)", "Edwards v. Arizona, 451 U.S. 477, 484-85 (1981)", "Missouri v. Seibert, 542 U.S. 600, 622 (2004)"]
}

rule statement_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Voluntary statements made outside custodial interrogation, or following valid Miranda warnings and waiver, are admissible."
  when: true
  yields: admitted_statement
  n_cases: 0
  cite: ["Miranda v. Arizona, 384 U.S. 436, 478 (1966)", "Oregon v. Elstad, 470 U.S. 298, 309 (1985)"]
}

// --- Default Scenarios ---
scenario "Coerced Hospital Confession Offered for Impeachment (Mincey)" {
  observe: {
    coercive_police_activity = true,
    due_process_involuntary = true,
    offered_for_impeachment_only = true
  }
  moves: [file_confession_suppression_motion]
}

scenario "Police-Initiated Questioning After Unambiguous Counsel Invocation (Edwards)" {
  observe: {
    coercive_police_activity = false,
    miranda_custody = true,
    miranda_interrogation = true,
    miranda_warnings_given = true,
    valid_miranda_waiver = true,
    unambiguous_counsel_invoked = true,
    suspect_reinitiated_communication = false,
    fourteen_day_break_in_custody = false,
    immediate_public_safety_threat = false,
    offered_for_impeachment_only = false,
    derivative_physical_evidence_only = false
  }
  moves: [invoke_right_to_counsel, file_confession_suppression_motion]
}

scenario "Voluntary Unwarned Statement Yielding Physical Weapon (Patane)" {
  observe: {
    coercive_police_activity = false,
    miranda_custody = true,
    miranda_interrogation = true,
    miranda_warnings_given = false,
    immediate_public_safety_threat = false,
    derivative_physical_evidence_only = true
  }
  moves: [file_confession_suppression_motion]
}
