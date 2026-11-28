// Auto-compiled by lexprob (pack: torts) from 0 legal documents.
// Doctrinally authored skeleton: McCain zone-of-risk duty, strict conjunctive negligence gate,
// Restatement (Third) duty displacement, and Fla. Stat. § 768.81 modified comparative fault (ch. 2023-15).
// Empirically calibrated leaves: zone of risk, breach, factual and proximate cause, plaintiff and nonparty fault.

domain FloridaNegligence {
  jurisdiction: "us.fl.supreme"
  description: "Florida negligence: strict conjunctive duty, breach, causation, and damages gate with McCain zone-of-risk duty as a threshold question of law (displacing Restatement (Third) foreseeability-free duty), and modified comparative fault under Fla. Stat. § 768.81 as amended by ch. 2023-15 (greater-than-50-percent bar, medical-negligence exception)."
  outcomes: [plaintiff_full_recovery, plaintiff_reduced_recovery, barred_greater_fault, defense_no_duty, defense_elements_unproven]
  default_outcome: defense_elements_unproven
}

// --- Exogenous Facts ---
fact risk_foreseeability: float ~ beta(4.0, 2.0)
fact harm_likelihood: float ~ beta(3.0, 2.0)
fact harm_severity: float ~ beta(3.0, 2.0)
fact precaution_burden: float ~ beta(2.0, 3.0)
fact causal_proof_strength: float ~ beta(3.5, 2.0)
fact harm_extraordinariness: float ~ beta(1.5, 4.0)
fact plaintiff_carelessness: float ~ beta(2.0, 3.0)
fact plaintiff_fault_share: float ~ beta(2.0, 5.0)
fact nonparty_fault_evidence: float ~ beta(1.5, 3.5)
fact defendant_created_risk: bool ~ bernoulli(0.8)
fact actual_damages: bool ~ bernoulli(0.9)
fact medical_negligence_claim: bool ~ bernoulli(0.1)
fact filed_after_hb837: bool ~ bernoulli(0.75)

// --- Pleading State ---
state comparative_fault_pleaded: bool = false
state nonparty_fault_pleaded: bool = false

// --- Pleading Moves (Settled Primary Authority) ---
move plead_comparative_negligence {
  actor: defendant
  jurisdiction: "us.fl.supreme"
  description: "Defendant affirmatively pleads the plaintiff's comparative negligence; unpleaded, the defense is waived and no reduction or bar applies."
  sets: { comparative_fault_pleaded = true }
  cite: ["Fla. R. Civ. P. 1.110(d)", "Fla. Stat. § 768.81(2) (2023)"]
}

move plead_nonparty_fault {
  actor: defendant
  jurisdiction: "us.fl.supreme"
  description: "Defendant affirmatively pleads and identifies the fault of a nonparty so that fault may be apportioned to it on the verdict form."
  sets: { nonparty_fault_pleaded = true }
  cite: ["Fla. Stat. § 768.81(3)(a)1. (2023)"]
}

// --- Evaluative Leaf Sublemmas (Probabilistic Layer) ---
sublemma within_zone_of_risk {
  jurisdiction: "us.fl.supreme"
  description: "Duty: whether the defendant's conduct foreseeably created a broader zone of risk posing a general threat of harm to others; a threshold question of law."
  weigh: {
    4.0 * risk_foreseeability,
    1.5 * defendant_created_risk,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["McCain v. Fla. Power Corp., 593 So. 2d 500, 502-03 (Fla. 1992)"]
}

sublemma breach_of_reasonable_care {
  jurisdiction: "us.fl.supreme"
  description: "Breach: failure to conform to the standard of reasonable care, weighing foreseeable likelihood and severity of harm against the burden of precautions."
  weigh: {
    3.0 * harm_likelihood,
    1.5 * harm_severity,
    -2.5 * precaution_burden,
    bias: -0.5
  } -> logistic
  n_cases: 0
  cite: ["Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d 1182, 1185 (Fla. 2003)", "Restatement (Third) of Torts: Liab. for Physical & Emotional Harm § 3 (Am. L. Inst. 2010)"]
}

sublemma factual_cause {
  jurisdiction: "us.fl.supreme"
  description: "Cause in fact: proof that the negligence more likely than not was a substantial factor in the injury; a mere possibility or evenly balanced proof fails."
  weigh: {
    5.0 * causal_proof_strength,
    bias: -2.75
  } -> logistic
  n_cases: 0
  cite: ["Gooding v. Univ. Hosp. Bldg., Inc., 445 So. 2d 1015, 1018 (Fla. 1984)", "Restatement (Third) of Torts: Liab. for Physical & Emotional Harm § 26 (Am. L. Inst. 2010)"]
}

sublemma proximate_cause {
  jurisdiction: "us.fl.supreme"
  description: "Proximate cause: whether the conduct foreseeably and substantially caused the specific injury; a jury question unless the harm was highly unusual, extraordinary, or bizarre."
  weigh: {
    -5.0 * harm_extraordinariness,
    bias: 3.0
  } -> logistic
  n_cases: 0
  cite: ["McCain v. Fla. Power Corp., 593 So. 2d 500, 502-04 (Fla. 1992)", "Restatement (Third) of Torts: Liab. for Physical & Emotional Harm § 29 (Am. L. Inst. 2010)"]
}

sublemma plaintiff_found_negligent {
  jurisdiction: "us.fl.supreme"
  description: "Whether the factfinder charges the claimant with contributory fault for the injury."
  weigh: {
    4.0 * plaintiff_carelessness,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Fla. Stat. § 768.81(2) (2023)"]
}

sublemma nonparty_fault_proven {
  jurisdiction: "us.fl.supreme"
  description: "Whether the defendant proves at trial, by a preponderance of the evidence, the fault of the nonparty in causing the injuries."
  weigh: {
    4.0 * nonparty_fault_evidence,
    bias: -2.2
  } -> logistic
  n_cases: 0
  cite: ["Fla. Stat. § 768.81(3)(a)2. (2023)"]
}

// --- Formal Gates (Deterministic Layer) ---
sublemma negligence_established {
  jurisdiction: "us.fl.supreme"
  description: "Strict conjunctive negligence gate: duty, breach, cause in fact, proximate cause, and actual damages must all hold; no element compensates for another."
  expr: within_zone_of_risk and breach_of_reasonable_care and factual_cause and proximate_cause and actual_damages
  cite: ["Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d 1182, 1185 (Fla. 2003)", "McCain v. Fla. Power Corp., 593 So. 2d 500, 502-03 (Fla. 1992)"]
}

sublemma greater_fault_bar_applies {
  jurisdiction: "us.fl.supreme"
  description: "Modified comparative fault bar: a pleaded, charged claimant more than 50 percent at fault for own harm recovers nothing, except in chapter 766 medical-negligence actions and suits filed on or before March 24, 2023."
  expr: comparative_fault_pleaded and plaintiff_found_negligent and plaintiff_fault_share > 0.5 and not medical_negligence_claim and filed_after_hb837
  cite: ["Fla. Stat. § 768.81(6) (2023)", "Ch. 2023-15, §§ 9, 30, Laws of Fla."]
}

// --- Doctrinal Rules ---
rule no_duty_outside_zone_of_risk overrides elements_unproven, greater_fault_bar, comparative_fault_reduction, full_recovery, restatement_duty_without_foreseeability {
  jurisdiction: "us.fl.supreme"
  description: "Absent a foreseeable zone of risk, no legal duty exists and the claim fails as a matter of law; Florida keeps foreseeability in the duty element, displacing Restatement (Third) section 7."
  when: not within_zone_of_risk
  yields: defense_no_duty
  n_cases: 0
  cite: ["McCain v. Fla. Power Corp., 593 So. 2d 500, 502-03 (Fla. 1992)"]
}

rule elements_unproven overrides greater_fault_bar, comparative_fault_reduction, full_recovery {
  jurisdiction: "us.fl.supreme"
  description: "Where duty exists but breach, cause in fact, proximate cause, or actual damages is not established, judgment goes to the defendant."
  when: within_zone_of_risk and not negligence_established
  yields: defense_elements_unproven
  n_cases: 0
  cite: ["Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d 1182, 1185 (Fla. 2003)", "Gooding v. Univ. Hosp. Bldg., Inc., 445 So. 2d 1015, 1018 (Fla. 1984)"]
}

rule greater_fault_bar overrides comparative_fault_reduction, full_recovery {
  jurisdiction: "us.fl.supreme"
  description: "Under ch. 2023-15, a claimant found greater than 50 percent at fault for own harm may not recover any damages in a negligence action filed after the act took effect."
  when: negligence_established and greater_fault_bar_applies
  yields: barred_greater_fault
  n_cases: 0
  cite: ["Fla. Stat. § 768.81(6) (2023)", "Ch. 2023-15, §§ 9, 30, Laws of Fla."]
}

rule comparative_fault_reduction overrides full_recovery {
  jurisdiction: "us.fl.supreme"
  description: "Pleaded claimant fault diminishes damages proportionately without barring recovery, and proven nonparty fault limits judgment to the defendant's own percentage; joint and several liability is abolished."
  when: negligence_established and ((comparative_fault_pleaded and plaintiff_found_negligent) or (nonparty_fault_pleaded and nonparty_fault_proven))
  yields: plaintiff_reduced_recovery
  n_cases: 0
  cite: ["Fla. Stat. § 768.81(2) (2023)", "Fla. Stat. § 768.81(3) (2023)", "Fla. Stat. § 768.81(3)(a)2. (2023)"]
}

rule full_recovery overrides restatement_duty_without_foreseeability {
  jurisdiction: "us.fl.supreme"
  description: "Negligence established with no pleaded and proven comparative or nonparty fault: judgment for the full damages caused."
  when: negligence_established
  yields: plaintiff_full_recovery
  n_cases: 0
  cite: ["Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d 1182, 1185 (Fla. 2003)", "Restatement (Third) of Torts: Liab. for Physical & Emotional Harm § 6 (Am. L. Inst. 2010)"]
}

rule restatement_duty_without_foreseeability {
  jurisdiction: "model.restatement"
  description: "Persuasive model rule: an actor whose conduct creates a risk of physical harm ordinarily owes reasonable care, with foreseeability excluded from duty; displaced in Florida by the McCain zone-of-risk rule."
  when: not within_zone_of_risk and defendant_created_risk and breach_of_reasonable_care and factual_cause and proximate_cause and actual_damages
  yields: plaintiff_full_recovery
  n_cases: 0
  cite: ["Restatement (Third) of Torts: Liab. for Physical & Emotional Harm § 7(a) & cmt. j (Am. L. Inst. 2010)"]
}

// --- Default Scenarios ---
scenario "Premises Injury With Comparative Negligence Pleaded" {
  observe: {
    risk_foreseeability = 0.85,
    defendant_created_risk = true,
    harm_likelihood = 0.7,
    harm_severity = 0.6,
    precaution_burden = 0.2,
    causal_proof_strength = 0.8,
    harm_extraordinariness = 0.15,
    actual_damages = true,
    plaintiff_carelessness = 0.45,
    plaintiff_fault_share = 0.3,
    medical_negligence_claim = false,
    filed_after_hb837 = true
  }
  moves: [plead_comparative_negligence]
}

scenario "Plaintiff Majority Fault After Ch. 2023-15" {
  observe: {
    within_zone_of_risk = true,
    breach_of_reasonable_care = true,
    factual_cause = true,
    proximate_cause = true,
    actual_damages = true,
    plaintiff_found_negligent = true,
    plaintiff_fault_share = 0.65,
    medical_negligence_claim = false,
    filed_after_hb837 = true
  }
  moves: [plead_comparative_negligence]
}

scenario "Medical Negligence Carve-Out From the Greater-Fault Bar" {
  observe: {
    within_zone_of_risk = true,
    breach_of_reasonable_care = true,
    factual_cause = true,
    proximate_cause = true,
    actual_damages = true,
    plaintiff_found_negligent = true,
    plaintiff_fault_share = 0.65,
    medical_negligence_claim = true,
    filed_after_hb837 = true
  }
  moves: [plead_comparative_negligence]
}

scenario "Unforeseeable Plaintiff Outside the Zone of Risk" {
  observe: {
    within_zone_of_risk = false,
    defendant_created_risk = true,
    breach_of_reasonable_care = true,
    factual_cause = true,
    proximate_cause = true,
    actual_damages = true
  }
  moves: []
}
