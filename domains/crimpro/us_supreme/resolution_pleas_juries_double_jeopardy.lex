// Formalization of Criminal Procedure: Adversary System — Drawer 3: Guilty Pleas, Jury Rights & Selection, and Double Jeopardy.
// Doctrinally authored skeleton (U.S. Const. amends. V & VI, Fed. R. Crim. P. 11(b), Boykin, Santobello, Frye/Lafler, Class, Baldwin, Ramos, Batson, Pena-Rodriguez, Crist, Blockburger, Ashe, Perez, Gamble);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain CrimProResolutionPleasJuriesDJ {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Adversary resolution: Boykin/Rule 11 guilty-plea validity, Santobello plea breach, Frye/Lafler plea IAC, Class facial challenge survival, Baldwin/Ramos jury rights, three-step Batson, Pena-Rodriguez racial bias, and Double Jeopardy (Crist, Blockburger, Ashe, Perez, Gamble dual sovereignty)."
  outcomes: [double_jeopardy_retrial_barred, plea_vacated_or_remedied, verdict_or_strike_invalidated, facial_challenge_preserved, judgment_or_prosecution_permitted]
  default_outcome: judgment_or_prosecution_permitted
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact jeopardy_attached: bool ~ bernoulli(0.85)
fact same_sovereign: bool ~ bernoulli(0.85)
fact each_offense_requires_distinct_element: bool ~ bernoulli(0.50)
fact prior_acquittal_decided_ultimate_issue: bool ~ bernoulli(0.15)
fact mistrial_manifest_necessity: bool ~ bernoulli(0.50)
fact prosecutor_breached_plea_agreement: bool ~ bernoulli(0.15)
fact facial_constitutional_challenge_to_statute: bool ~ bernoulli(0.15)
fact authorized_penalty_exceeds_six_months: bool ~ bernoulli(0.85)
fact non_unanimous_jury_verdict: bool ~ bernoulli(0.10)
fact juror_clear_racial_animus_statement: bool ~ bernoulli(0.10)
fact plea_colloquy_voluntariness_score: float ~ beta(3.5, 2.0)
fact plea_iac_deficiency_and_prejudice: float ~ beta(2.0, 3.0)
fact batson_prima_facie_strength: float ~ beta(2.5, 2.5)
fact batson_pretext_purposeful_discrim: float ~ beta(2.0, 3.0)

// --- Procedural State ---
state guilty_plea_entered: bool = false
state double_jeopardy_motion_filed: bool = false
state plea_challenge_filed: bool = false
state batson_or_jury_challenge_filed: bool = false
state mistrial_declared: bool = false

// --- Resolution & Trial Moves ---
move enter_guilty_plea {
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Defendant enters a guilty plea pursuant to Fed. R. Crim. P. 11(b)."
  sets: { guilty_plea_entered = true }
  cite: ["Fed. R. Crim. P. 11(b)", "Boykin v. Alabama, 395 U.S. 238, 242-44 (1969)"]
}

move raise_double_jeopardy_bar {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to bar successive prosecution or retrial under the Fifth Amendment Double Jeopardy Clause."
  sets: { double_jeopardy_motion_filed = true }
  cite: ["U.S. Const. amend. V", "Crist v. Bretz, 437 U.S. 28, 38 (1978)"]
}

move challenge_guilty_plea_or_breach {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant challenges guilty plea under Boykin, Santobello breach, Frye/Lafler IAC, or Class facial statutory invalidity."
  sets: { plea_challenge_filed = true }
  cite: ["Santobello v. New York, 404 U.S. 257, 262 (1971)", "Class v. United States, 583 U.S. 174, 181-82 (2018)"]
}

move raise_jury_or_batson_challenge {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant challenges jury-trial denial, non-unanimous verdict (Ramos), discriminatory peremptory strike (Batson), or juror racial animus (Pena-Rodriguez)."
  sets: { batson_or_jury_challenge_filed = true }
  cite: ["U.S. Const. amend. VI", "Batson v. Kentucky, 476 U.S. 79, 96-98 (1986)", "Ramos v. Louisiana, 590 U.S. 83, 93 (2020)"]
}

move declare_mistrial {
  actor: court
  jurisdiction: "us.supreme"
  description: "Trial court declares a mistrial after jeopardy has attached."
  sets: { mistrial_declared = true }
  cite: ["United States v. Perez, 22 U.S. 579, 580 (1824)"]
}

// --- Evaluative Leaf Sublemmas & Doctrinal Gates ---
sublemma blockburger_same_offense {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Blockburger same-elements test: two offenses are the 'same offense' unless each requires proof of a statutory element that the other does not."
  expr: not each_offense_requires_distinct_element
  cite: ["U.S. Const. amend. V", "Blockburger v. United States, 284 U.S. 299, 304 (1932)"]
}

sublemma boykin_plea_knowing_voluntary {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Boykin / Rule 11(b) gate: whether the record affirmatively shows the guilty plea was knowing, voluntary, and intelligent."
  weigh: {
    3.6 * plea_colloquy_voluntariness_score,
    bias: -1.6
  } -> logistic
  n_cases: 0
  cite: ["Boykin v. Alabama, 395 U.S. 238, 242-44 (1969)", "Fed. R. Crim. P. 11(b)(1)-(2)"]
}

sublemma frye_lafler_plea_iac_proven {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Frye/Lafler plea IAC: counsel failed to communicate a formal offer or gave deficient plea advice, with a reasonable probability of acceptance and a less severe outcome."
  weigh: {
    3.6 * plea_iac_deficiency_and_prejudice,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Missouri v. Frye, 566 U.S. 134, 145 (2012)", "Lafler v. Cooper, 566 U.S. 156, 163-64 (2012)"]
}

sublemma batson_step1_prima_facie {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Batson Step 1: whether the challenger established a prima facie inference of discriminatory purpose in peremptory strikes."
  weigh: {
    3.4 * batson_prima_facie_strength,
    bias: -1.7
  } -> logistic
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Batson v. Kentucky, 476 U.S. 79, 96 (1986)"]
}

sublemma batson_step3_purposeful_discrimination {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Batson Step 3: whether the court finds the proponent's race-neutral explanation pretextual and purposeful discrimination proven."
  weigh: {
    3.6 * batson_pretext_purposeful_discrim,
    bias: -1.9
  } -> logistic
  n_cases: 0
  cite: ["U.S. Const. amend. XIV, § 1", "Batson v. Kentucky, 476 U.S. 79, 98 (1986)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule double_jeopardy_bars_retrial overrides gamble_dual_sovereignty_permits, perez_manifest_necessity_permits, class_facial_challenge_survives_plea, santobello_or_boykin_or_lafler_plea_remedy, ramos_or_pena_rodriguez_or_batson_invalidates, resolution_permitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Double Jeopardy bars successive prosecution by the same sovereign after jeopardy attaches (Crist) for a Blockburger same offense, an Ashe collateral-estoppel issue, or a mistrial lacking manifest necessity."
  when: double_jeopardy_motion_filed and jeopardy_attached and same_sovereign and ((not mistrial_declared and (blockburger_same_offense or prior_acquittal_decided_ultimate_issue)) or (mistrial_declared and (not mistrial_manifest_necessity)))
  yields: double_jeopardy_retrial_barred
  n_cases: 0
  cite: ["U.S. Const. amend. V", "Crist v. Bretz, 437 U.S. 28, 38 (1978)", "Blockburger v. United States, 284 U.S. 299, 304 (1932)", "Ashe v. Swenson, 397 U.S. 436, 445 (1970)", "United States v. Perez, 22 U.S. 579, 580 (1824)"]
}

rule gamble_dual_sovereignty_permits overrides perez_manifest_necessity_permits, class_facial_challenge_survives_plea, santobello_or_boykin_or_lafler_plea_remedy, ramos_or_pena_rodriguez_or_batson_invalidates, resolution_permitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Under the dual-sovereignty doctrine (Gamble), separate sovereigns (e.g., State and Federal governments) may prosecute the same conduct without violating Double Jeopardy."
  when: double_jeopardy_motion_filed and (not same_sovereign)
  yields: judgment_or_prosecution_permitted
  n_cases: 0
  cite: ["U.S. Const. amend. V", "Gamble v. United States, 587 U.S. 678, 681 (2019)"]
}

rule perez_manifest_necessity_permits overrides class_facial_challenge_survives_plea, santobello_or_boykin_or_lafler_plea_remedy, ramos_or_pena_rodriguez_or_batson_invalidates, resolution_permitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "When a mistrial is declared due to manifest necessity (e.g., genuinely hung jury), retrial is permitted under the Fifth Amendment and Perez."
  when: double_jeopardy_motion_filed and mistrial_declared and mistrial_manifest_necessity
  yields: judgment_or_prosecution_permitted
  n_cases: 0
  cite: ["U.S. Const. amend. V", "United States v. Perez, 22 U.S. 579, 580 (1824)"]
}

rule class_facial_challenge_survives_plea overrides santobello_or_boykin_or_lafler_plea_remedy, ramos_or_pena_rodriguez_or_batson_invalidates, resolution_permitted {
  jurisdiction: "us.const"
  decider: "panel"
  description: "A valid guilty plea does not by itself bar a defendant from challenging the facial constitutionality of the statute of conviction on appeal (Class v. United States)."
  when: guilty_plea_entered and plea_challenge_filed and facial_constitutional_challenge_to_statute
  yields: facial_challenge_preserved
  n_cases: 0
  cite: ["Class v. United States, 583 U.S. 174, 181-82 (2018)"]
}

rule santobello_or_boykin_or_lafler_plea_remedy overrides ramos_or_pena_rodriguez_or_batson_invalidates, resolution_permitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Plea relief (vacatur or specific performance) is required upon prosecutorial breach (Santobello), an involuntary/unknowing plea (Boykin), or plea-stage IAC (Frye/Lafler)."
  when: plea_challenge_filed and (prosecutor_breached_plea_agreement or (guilty_plea_entered and (not boykin_plea_knowing_voluntary)) or frye_lafler_plea_iac_proven)
  yields: plea_vacated_or_remedied
  n_cases: 0
  cite: ["Santobello v. New York, 404 U.S. 257, 262 (1971)", "Boykin v. Alabama, 395 U.S. 238, 242-44 (1969)", "Missouri v. Frye, 566 U.S. 134, 145 (2012)", "Lafler v. Cooper, 566 U.S. 156, 163-64 (2012)"]
}

rule ramos_or_pena_rodriguez_or_batson_invalidates overrides resolution_permitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Verdict or jury selection is invalidated by a non-unanimous serious-offense verdict (Baldwin/Ramos), overt racial animus piercing Fed. R. Evid. 606(b) (Pena-Rodriguez), or conjunctive three-step Batson purposeful discrimination."
  when: batson_or_jury_challenge_filed and ((authorized_penalty_exceeds_six_months and non_unanimous_jury_verdict) or juror_clear_racial_animus_statement or (batson_step1_prima_facie and batson_step3_purposeful_discrimination))
  yields: verdict_or_strike_invalidated
  n_cases: 0
  cite: ["Baldwin v. New York, 399 U.S. 66, 69 (1970)", "Ramos v. Louisiana, 590 U.S. 83, 93 (2020)", "Pena-Rodriguez v. Colorado, 580 U.S. 206, 225 (2017)", "Fed. R. Evid. 606(b)", "Batson v. Kentucky, 476 U.S. 79, 96-98 (1986)"]
}

rule resolution_permitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Where no Double Jeopardy bar, plea defect, or jury constitutional defect is established, the judgment or prosecution proceeds."
  when: true
  yields: judgment_or_prosecution_permitted
  n_cases: 0
  cite: ["Fed. R. Crim. P. 11(b)", "Blockburger v. United States, 284 U.S. 299, 304 (1932)"]
}

// --- Default Scenarios ---
scenario "Blockburger Same-Elements Retrial by Same Sovereign (Double Jeopardy Bar)" {
  observe: {
    jeopardy_attached = true,
    same_sovereign = true,
    each_offense_requires_distinct_element = false
  }
  moves: [raise_double_jeopardy_bar]
}

scenario "Successive Federal Prosecution After State Trial (Gamble Dual Sovereignty)" {
  observe: {
    jeopardy_attached = true,
    same_sovereign = false,
    each_offense_requires_distinct_element = false
  }
  moves: [raise_double_jeopardy_bar]
}

scenario "Pena-Rodriguez Juror Racial Animus Piercing Rule 606(b)" {
  observe: {
    juror_clear_racial_animus_statement = true
  }
  moves: [raise_jury_or_batson_challenge]
}
