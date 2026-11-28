// Formalization of Federal Evidence Week 2: Propensity Ban, MIMIC 404(b)(2), Mercy Rule 404(a)(2),
// Methods of Proving Character (FRE 405 / Michelson), and Habit / Routine Practice (FRE 406).
// Evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain EvidencePropensityCharacterHabit {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal character and propensity rules: strict FRE 404(a)(1)/(b)(1) propensity ban, conjunctive FRE 404(b)(2) MIMIC gate (Huddleston 104(b) + 404(b)(3) notice + 403 balancing), FRE 404(a)(2) Mercy Rule, FRE 405(a)-(b) methods of proof (Michelson), and FRE 406 habit/routine practice."
  outcomes: [admitted_habit_406, admitted_mimic_404b, admitted_character_mercy_or_405, excluded_propensity_404, excluded_improper_method_405, excluded_rule_403]
  default_outcome: excluded_propensity_404
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact criminal_case: bool ~ bernoulli(0.70)
fact offered_as_habit_406: bool ~ bernoulli(0.15)
fact offered_for_mimic_purpose_404b2: bool ~ bernoulli(0.40)
fact character_is_essential_element_405b: bool ~ bernoulli(0.10)
fact method_is_reputation_or_opinion_405a: bool ~ bernoulli(0.55)
fact method_is_specific_instances: bool ~ bernoulli(0.45)
fact elicited_on_cross_examination: bool ~ bernoulli(0.35)

fact habit_specificity_and_regularity: float ~ beta(2.5, 2.5)
fact mimic_non_propensity_fit: float ~ beta(3.0, 2.5)
fact huddleston_104b_proof: float ~ beta(3.0, 2.0)
fact probative_vs_prejudice_403: float ~ beta(2.5, 2.5)

// --- Procedural Trial State ---
state defendant_opened_mercy_door: bool = false
state prosecution_rebuts_mercy_trait: bool = false
state prosecutor_gave_404b3_notice: bool = false

// --- Procedural Moves ---
move defendant_opens_character_door {
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Criminal defendant introduces pertinent character trait under the FRE 404(a)(2)(A) Mercy Rule."
  sets: { defendant_opened_mercy_door = true }
  cite: ["Fed. R. Evid. 404(a)(2)(A)", "Michelson v. United States, 335 U.S. 469, 476 (1948)"]
}

move prosecution_rebuts_character {
  actor: prosecution
  jurisdiction: "us.supreme"
  description: "Prosecution offers character evidence to rebut the pertinent trait opened by the criminal defendant."
  precondition: defendant_opened_mercy_door
  sets: { prosecution_rebuts_mercy_trait = true }
  cite: ["Fed. R. Evid. 404(a)(2)(A)", "Michelson v. United States, 335 U.S. 469, 479 (1948)"]
}

move provide_404b3_reasonable_notice {
  actor: prosecution
  jurisdiction: "us.supreme"
  description: "Prosecutor provides reasonable written notice articulating the permitted non-propensity purpose and reasoning under FRE 404(b)(3)."
  sets: { prosecutor_gave_404b3_notice = true }
  cite: ["Fed. R. Evid. 404(b)(3)"]
}

// --- Probabilistic Leaf Sublemmas & Derived Gates ---
sublemma qualifies_as_habit_406 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 406: regular, specific, semi-automatic response to a repeated specific situation (bypasses Rule 404 propensity ban)."
  weigh: {
    4.0 * habit_specificity_and_regularity,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 406"]
}

sublemma valid_non_propensity_purpose_404b2 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 404(b)(2): other-act evidence genuinely proves motive, opportunity, intent, preparation, plan, knowledge, identity, absence of mistake, or lack of accident without relying on a propensity chain."
  weigh: {
    3.8 * mimic_non_propensity_fit,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 404(b)(2)", "Huddleston v. United States, 485 U.S. 681, 686 (1988)"]
}

sublemma huddleston_104b_sufficient {
  jurisdiction: "us.supreme"
  decider: "jury"
  description: "Huddleston / FRE 104(b): jury could reasonably find by a preponderance that the conditional fact (the other act) occurred."
  weigh: {
    3.8 * huddleston_104b_proof,
    bias: -1.6
  } -> logistic
  n_cases: 0
  cite: ["Huddleston v. United States, 485 U.S. 681, 689 (1988)", "Fed. R. Evid. 104(b)"]
}

sublemma survives_rule_403_balancing {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 403: probative value of the character or other-act evidence is not substantially outweighed by unfair propensity prejudice."
  weigh: {
    3.6 * probative_vs_prejudice_403,
    bias: -1.6
  } -> logistic
  n_cases: 0
  cite: ["Fed. R. Evid. 403", "Huddleston v. United States, 485 U.S. 681, 691 (1988)"]
}

sublemma notice_404b3_satisfied {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 404(b)(3): notice requirement is satisfied (either non-criminal case or prosecutor provided written notice)."
  expr: (not criminal_case) or prosecutor_gave_404b3_notice
  cite: ["Fed. R. Evid. 404(b)(3)"]
}

sublemma proper_method_of_proof_405 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 405(a)-(b) & Michelson: reputation/opinion permitted on direct; specific instances permitted ONLY on cross-examination or when character is an essential element of a claim or defense."
  expr: method_is_reputation_or_opinion_405a or (method_is_specific_instances and (elicited_on_cross_examination or character_is_essential_element_405b))
  cite: ["Fed. R. Evid. 405(a)", "Fed. R. Evid. 405(b)", "Michelson v. United States, 335 U.S. 469, 479 (1948)"]
}

// --- Formal Deductive Skeleton (Strict Override Hierarchy) ---
rule admit_habit_406 overrides admit_mimic_404b, exclude_mimic_403, admit_character_essential_element, admit_mercy_rule_character, exclude_improper_method_405, exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 406 habit or routine practice is admissible to prove conduct in accordance with the habit, bypassing Rule 404."
  when: offered_as_habit_406 and qualifies_as_habit_406
  yields: admitted_habit_406
  cite: ["Fed. R. Evid. 406"]
}

rule admit_mimic_404b overrides exclude_mimic_403, admit_character_essential_element, admit_mercy_rule_character, exclude_improper_method_405, exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Strict four-prong FRE 404(b)(2) MIMIC gate: valid non-propensity purpose AND Huddleston 104(b) sufficiency AND 404(b)(3) notice AND survives Rule 403."
  when: offered_for_mimic_purpose_404b2 and valid_non_propensity_purpose_404b2 and huddleston_104b_sufficient and notice_404b3_satisfied and survives_rule_403_balancing
  yields: admitted_mimic_404b
  cite: ["Fed. R. Evid. 404(b)(2)", "Fed. R. Evid. 404(b)(3)", "Huddleston v. United States, 485 U.S. 681, 689-91 (1988)"]
}

rule exclude_mimic_403 overrides admit_character_essential_element, admit_mercy_rule_character, exclude_improper_method_405, exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Other-act evidence that satisfies MIMIC purpose, Huddleston, and notice is still excluded if it fails Rule 403 balancing."
  when: offered_for_mimic_purpose_404b2 and valid_non_propensity_purpose_404b2 and huddleston_104b_sufficient and notice_404b3_satisfied and (not survives_rule_403_balancing)
  yields: excluded_rule_403
  cite: ["Fed. R. Evid. 403", "Huddleston v. United States, 485 U.S. 681, 691 (1988)"]
}

rule admit_character_essential_element overrides admit_mercy_rule_character, exclude_improper_method_405, exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 405(b): when character is an essential element of a charge, claim, or defense, character may be proved by reputation, opinion, or specific instances."
  when: character_is_essential_element_405b and proper_method_of_proof_405
  yields: admitted_character_mercy_or_405
  cite: ["Fed. R. Evid. 405(b)"]
}

rule admit_mercy_rule_character overrides exclude_improper_method_405, exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 404(a)(2) Mercy Rule: criminal defendant may offer pertinent character trait (and prosecution may rebut), using a proper FRE 405(a) method of proof."
  when: criminal_case and (defendant_opened_mercy_door or prosecution_rebuts_mercy_trait) and proper_method_of_proof_405
  yields: admitted_character_mercy_or_405
  cite: ["Fed. R. Evid. 404(a)(2)(A)", "Fed. R. Evid. 405(a)", "Michelson v. United States, 335 U.S. 469, 476-79 (1948)"]
}

rule exclude_improper_method_405 overrides exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 405(a) & Michelson: exclude specific instances of conduct offered on direct examination when character is not an essential element."
  when: criminal_case and (defendant_opened_mercy_door or prosecution_rebuts_mercy_trait) and (not proper_method_of_proof_405)
  yields: excluded_improper_method_405
  cite: ["Fed. R. Evid. 405(a)", "Michelson v. United States, 335 U.S. 469, 479 (1948)"]
}

rule exclude_propensity_ban_404 {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "FRE 404(a)(1) & 404(b)(1): evidence of a person's character or other crimes/wrongs/acts is inadmissible to prove action in accordance with character."
  when: true
  yields: excluded_propensity_404
  cite: ["Fed. R. Evid. 404(a)(1)", "Fed. R. Evid. 404(b)(1)"]
}

// --- Exam Scenarios ---
scenario "FRE 404(b)(2) MIMIC Unnoticed Criminal Prior Act" {
  observe: {
    criminal_case = true,
    offered_as_habit_406 = false,
    offered_for_mimic_purpose_404b2 = true,
    character_is_essential_element_405b = false,
    valid_non_propensity_purpose_404b2 = true,
    huddleston_104b_sufficient = true,
    survives_rule_403_balancing = true
  }
  moves: []
}

scenario "Michelson Mercy Rule — Specific Instances Barred on Direct (FRE 405(a))" {
  observe: {
    criminal_case = true,
    offered_as_habit_406 = false,
    offered_for_mimic_purpose_404b2 = false,
    character_is_essential_element_405b = false,
    method_is_reputation_or_opinion_405a = false,
    method_is_specific_instances = true,
    elicited_on_cross_examination = false
  }
  moves: [defendant_opens_character_door]
}

scenario "FRE 406 Habit Bypasses Rule 404 Propensity Ban" {
  observe: {
    criminal_case = false,
    offered_as_habit_406 = true,
    qualifies_as_habit_406 = true,
    offered_for_mimic_purpose_404b2 = false
  }
  moves: []
}
