// Formalization of Criminal Procedure: Adversary System — Drawer 2: Pretrial Detention, Charging Discretion, Speedy Trial & Brady Discovery.
// Doctrinally authored skeleton (18 U.S.C. §§ 3142, 3161, Salerno/Stack, Armstrong, Blackledge/Goodwin, Lovasco, Barker, Brady/Strickler, Youngblood, Ruiz);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain CrimProPretrialBradySpeedy {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Pretrial criminal procedure: Bail Reform Act detention (Salerno / Stack), selective & vindictive prosecution (Armstrong, Blackledge / Goodwin), pre-charge delay (Lovasco), Sixth Amendment Barker speedy trial & Speedy Trial Act clocks, and Brady / Youngblood / Ruiz discovery."
  outcomes: [dismissal_with_prejudice, new_trial_brady_relief, pretrial_detention_ordered, pretrial_release_ordered, pretrial_motion_denied]
  default_outcome: pretrial_motion_denied
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact nonexcludable_days_exceed_sta_clock: bool ~ bernoulli(0.15)
fact pre_charge_actual_prejudice: bool ~ bernoulli(0.20)
fact pre_charge_improper_tactical_purpose: bool ~ bernoulli(0.10)
fact post_trial_retaliatory_upcharge: bool ~ bernoulli(0.10)
fact pretrial_plea_negotiation_upcharge: bool ~ bernoulli(0.20)
fact evidence_favorable: bool ~ bernoulli(0.65)
fact evidence_suppressed: bool ~ bernoulli(0.60)
fact lost_evidence_only_potentially_useful: bool ~ bernoulli(0.20)
fact police_bad_faith_destruction: bool ~ bernoulli(0.10)
fact guilty_plea_impeachment_only: bool ~ bernoulli(0.15)
fact discriminatory_effect_evidence: float ~ beta(2.0, 3.5)
fact discriminatory_purpose_evidence: float ~ beta(1.5, 4.0)
fact barker_delay_length: float ~ beta(2.5, 2.5)
fact barker_government_fault: float ~ beta(2.0, 3.0)
fact barker_defendant_assertion: float ~ beta(2.5, 2.5)
fact barker_prejudice_strength: float ~ beta(2.5, 2.5)
fact brady_materiality_strength: float ~ beta(2.5, 2.5)
fact flight_or_danger_clear_convincing: float ~ beta(2.5, 2.5)

// --- Procedural State ---
state bail_hearing_held: bool = false
state selective_prosecution_motion_filed: bool = false
state vindictive_prosecution_motion_filed: bool = false
state speedy_trial_motion_filed: bool = false
state brady_motion_filed: bool = false

// --- Pretrial Moves ---
move hold_bail_detention_hearing {
  actor: court
  jurisdiction: "us.supreme"
  description: "Magistrate or district judge conducts a Bail Reform Act detention hearing under 18 U.S.C. § 3142(f)."
  sets: { bail_hearing_held = true }
  cite: ["18 U.S.C. § 3142(e)-(f)", "United States v. Salerno, 481 U.S. 739, 750-51 (1987)"]
}

move move_dismiss_selective_prosecution {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to dismiss indictment for Equal Protection selective prosecution under Armstrong."
  sets: { selective_prosecution_motion_filed = true }
  cite: ["U.S. Const. amend. V", "United States v. Armstrong, 517 U.S. 456, 465 (1996)"]
}

move move_dismiss_vindictive_prosecution {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to dismiss enhanced charges as unconstitutional prosecutorial vindictiveness."
  sets: { vindictive_prosecution_motion_filed = true }
  cite: ["U.S. Const. amend. XIV, § 1", "Blackledge v. Perry, 417 U.S. 21, 27-28 (1974)", "United States v. Goodwin, 457 U.S. 368, 381-84 (1982)"]
}

move move_dismiss_speedy_trial {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to dismiss under the Sixth Amendment (Barker), Due Process pre-charge delay (Lovasco), or Speedy Trial Act (18 U.S.C. § 3161)."
  sets: { speedy_trial_motion_filed = true }
  cite: ["U.S. Const. amend. VI", "Barker v. Wingo, 407 U.S. 514, 530 (1972)", "18 U.S.C. § 3161(b), (c)(1)"]
}

move assert_brady_or_youngblood_claim {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant asserts Due Process nondisclosure under Brady/Strickler or bad-faith destruction of evidence under Youngblood."
  sets: { brady_motion_filed = true }
  cite: ["U.S. Const. amend. XIV, § 1", "Brady v. Maryland, 373 U.S. 83, 87 (1963)", "Strickler v. Greene, 527 U.S. 263, 281-82 (1999)"]
}

// --- Evaluative Leaf Sublemmas & Conjunctive Gates ---
sublemma armstrong_discriminatory_effect {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Armstrong Prong 1: whether similarly situated individuals of a different race or protected class were not prosecuted."
  weigh: {
    3.8 * discriminatory_effect_evidence,
    bias: -2.3
  } -> logistic
  n_cases: 0
  cite: ["United States v. Armstrong, 517 U.S. 456, 465 (1996)"]
}

sublemma armstrong_discriminatory_purpose {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Armstrong Prong 2: whether the prosecution was motivated by an invidious discriminatory purpose."
  weigh: {
    3.8 * discriminatory_purpose_evidence,
    bias: -2.4
  } -> logistic
  n_cases: 0
  cite: ["United States v. Armstrong, 517 U.S. 456, 465 (1996)"]
}

sublemma barker_speedy_trial_violation {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Barker v. Wingo four-factor balancing test: length of delay, reason for delay, defendant's assertion of the right, and prejudice to the defendant."
  weigh: {
    1.6 * barker_delay_length,
    1.8 * barker_government_fault,
    1.2 * barker_defendant_assertion,
    2.2 * barker_prejudice_strength,
    bias: -3.8
  } -> logistic
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "Barker v. Wingo, 407 U.S. 514, 530-33 (1972)"]
}

sublemma brady_material {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Brady/Strickler Prong 3: whether there is a reasonable probability that disclosure of the suppressed favorable evidence would have produced a different outcome."
  weigh: {
    3.8 * brady_materiality_strength,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Brady v. Maryland, 373 U.S. 83, 87 (1963)", "Strickler v. Greene, 527 U.S. 263, 281-82 (1999)", "Kyles v. Whitley, 514 U.S. 419, 434 (1995)"]
}

sublemma bail_no_condition_assures_safety_or_appearance {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Bail Reform Act gate: whether clear and convincing evidence shows no condition or combination of conditions will reasonably assure community safety or appearance."
  weigh: {
    3.6 * flight_or_danger_clear_convincing,
    bias: -1.9
  } -> logistic
  n_cases: 0
  cite: ["18 U.S.C. § 3142(e)(1)", "United States v. Salerno, 481 U.S. 739, 750-51 (1987)", "Stack v. Boyle, 342 U.S. 1, 5 (1951)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy: us.const above us.supreme) ---
rule sixth_amendment_or_lovasco_speedy_dismissal overrides selective_prosecution_dismissal, vindictive_prosecution_dismissal, youngblood_bad_faith_destruction, ruiz_pre_plea_impeachment_bar, brady_conjunctive_relief, speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "A Sixth Amendment Barker speedy-trial violation or Due Process Lovasco pre-charge delay (actual prejudice AND improper tactical purpose) mandates dismissal with prejudice."
  when: speedy_trial_motion_filed and (barker_speedy_trial_violation or (pre_charge_actual_prejudice and pre_charge_improper_tactical_purpose))
  yields: dismissal_with_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. VI", "Barker v. Wingo, 407 U.S. 514, 522, 530 (1972)", "United States v. Lovasco, 431 U.S. 783, 790 (1977)"]
}

rule selective_prosecution_dismissal overrides vindictive_prosecution_dismissal, youngblood_bad_faith_destruction, ruiz_pre_plea_impeachment_bar, brady_conjunctive_relief, speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Strict two-prong conjunctive Armstrong gate: selective prosecution dismissal requires BOTH discriminatory effect AND discriminatory purpose."
  when: selective_prosecution_motion_filed and armstrong_discriminatory_effect and armstrong_discriminatory_purpose
  yields: dismissal_with_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. V", "United States v. Armstrong, 517 U.S. 456, 465 (1996)"]
}

rule vindictive_prosecution_dismissal overrides youngblood_bad_faith_destruction, ruiz_pre_plea_impeachment_bar, brady_conjunctive_relief, speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Post-trial retaliatory upcharging triggers a presumption of vindictiveness under Blackledge, whereas pretrial plea-negotiation upcharging does not under Goodwin."
  when: vindictive_prosecution_motion_filed and post_trial_retaliatory_upcharge and (not pretrial_plea_negotiation_upcharge)
  yields: dismissal_with_prejudice
  n_cases: 0
  cite: ["Blackledge v. Perry, 417 U.S. 21, 27-28 (1974)", "United States v. Goodwin, 457 U.S. 368, 381-84 (1982)"]
}

rule youngblood_bad_faith_destruction overrides ruiz_pre_plea_impeachment_bar, brady_conjunctive_relief, speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Failure to preserve merely potentially useful evidence violates Due Process under Youngblood ONLY if the defendant proves police bad faith."
  when: brady_motion_filed and lost_evidence_only_potentially_useful and police_bad_faith_destruction
  yields: dismissal_with_prejudice
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Arizona v. Youngblood, 488 U.S. 51, 58 (1988)"]
}

rule ruiz_pre_plea_impeachment_bar overrides brady_conjunctive_relief, speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Under United States v. Ruiz, the Fifth and Sixth Amendments do not require pre-guilty-plea disclosure of impeachment information."
  when: brady_motion_filed and guilty_plea_impeachment_only
  yields: pretrial_motion_denied
  n_cases: 0
  cite: ["U.S. Const. amend. V", "United States v. Ruiz, 536 U.S. 622, 629 (2002)"]
}

rule brady_conjunctive_relief overrides speedy_trial_act_dismissal, bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Strict three-prong conjunctive Brady/Strickler gate: relief requires favorable evidence AND suppression by the State AND materiality (prejudice)."
  when: brady_motion_filed and (not lost_evidence_only_potentially_useful) and evidence_favorable and evidence_suppressed and brady_material
  yields: new_trial_brady_relief
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Brady v. Maryland, 373 U.S. 83, 87 (1963)", "Strickler v. Greene, 527 U.S. 263, 281-82 (1999)"]
}

rule speedy_trial_act_dismissal overrides bail_detention_order, bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Exceeding the Speedy Trial Act's 30-day indictment or 70-day trial clock (after § 3161(h) exclusions) requires dismissal under 18 U.S.C. § 3162(a)."
  when: speedy_trial_motion_filed and nonexcludable_days_exceed_sta_clock
  yields: dismissal_with_prejudice
  n_cases: 0
  cite: ["18 U.S.C. § 3161(b), (c)(1), (h)", "18 U.S.C. § 3162(a)(2)"]
}

rule bail_detention_order overrides bail_release_order, pretrial_relief_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Under the Bail Reform Act and Salerno, pretrial detention is ordered when no release condition will reasonably assure appearance or community safety."
  when: bail_hearing_held and bail_no_condition_assures_safety_or_appearance
  yields: pretrial_detention_ordered
  n_cases: 0
  cite: ["18 U.S.C. § 3142(e)(1)", "United States v. Salerno, 481 U.S. 739, 750-51 (1987)"]
}

rule bail_release_order overrides pretrial_relief_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Default Bail Reform Act rule: release on personal recognizance or least restrictive conditions when appearance and safety can be reasonably assured."
  when: bail_hearing_held
  yields: pretrial_release_ordered
  n_cases: 0
  cite: ["18 U.S.C. § 3142(b)-(c)", "Stack v. Boyle, 342 U.S. 1, 5 (1951)"]
}

rule pretrial_relief_denied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Pretrial motion denied when no constitutional or statutory ground is established."
  when: true
  yields: pretrial_motion_denied
  n_cases: 0
  cite: ["Fed. R. Crim. P. 12(b)"]
}

// --- Default Scenarios ---
scenario "Brady Claim With All Three Strickler Prongs Satisfied" {
  observe: {
    evidence_favorable = true,
    evidence_suppressed = true,
    brady_material = true,
    lost_evidence_only_potentially_useful = false,
    guilty_plea_impeachment_only = false
  }
  moves: [assert_brady_or_youngblood_claim]
}

scenario "Youngblood Lost Evidence Without Police Bad Faith" {
  observe: {
    lost_evidence_only_potentially_useful = true,
    police_bad_faith_destruction = false,
    guilty_plea_impeachment_only = false
  }
  moves: [assert_brady_or_youngblood_claim]
}

scenario "Barker v. Wingo Sixth Amendment Speedy Trial Challenge" {
  observe: {
    nonexcludable_days_exceed_sta_clock = false,
    pre_charge_actual_prejudice = false,
    barker_delay_length = 0.90,
    barker_government_fault = 0.80,
    barker_defendant_assertion = 0.85,
    barker_prejudice_strength = 0.80
  }
  moves: [move_dismiss_speedy_trial]
}
