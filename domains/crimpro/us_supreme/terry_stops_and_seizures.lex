// Formalization of Fourth Amendment Seizures, Terry Stop-and-Frisk, Traffic Stops, and Fruit of the Poisonous Tree Exceptions.
// Doctrinally authored skeleton (U.S. Const. amend. IV, Mendenhall, Hodari D., Torres, Terry, Whren, Rodriguez, Murray, Nix, Strieff);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain TerryStopsAndSeizures {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Fourth Amendment seizure threshold (Mendenhall / Hodari D. / Torres), separate Terry stop and protective frisk gates, traffic stop pretext and mission-prolongation rules (Whren / Rodriguez), and Fruit of the Poisonous Tree exceptions (Murray independent source, Nix inevitable discovery, Strieff attenuation)."
  outcomes: [evidence_admitted_lawful_or_no_seizure, evidence_admitted_taint_purged, evidence_suppressed_unlawful_seizure]
  default_outcome: evidence_admitted_lawful_or_no_seizure
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact physical_force_with_intent_to_restrain: bool ~ bernoulli(0.25)
fact suspect_submitted_to_show_of_authority: bool ~ bernoulli(0.75)
fact traffic_stop_encounter: bool ~ bernoulli(0.40)
fact objective_traffic_violation_pc: bool ~ bernoulli(0.70)
fact stop_prolonged_beyond_traffic_mission: bool ~ bernoulli(0.25)
fact officer_performed_frisk: bool ~ bernoulli(0.45)
fact untainted_independent_source: bool ~ bernoulli(0.10)
fact preexisting_valid_arrest_warrant: bool ~ bernoulli(0.15)
fact flagrant_or_purposeful_misconduct: bool ~ bernoulli(0.15)
fact show_of_authority_coerciveness: float ~ beta(3.0, 2.5)
fact reasonable_suspicion_crime_strength: float ~ beta(3.0, 2.5)
fact reasonable_suspicion_armed_dangerous: float ~ beta(2.5, 3.0)
fact inevitable_discovery_preponderance: float ~ beta(2.0, 3.5)
fact attenuation_temporal_intervening_score: float ~ beta(2.5, 3.0)

// --- Procedural State ---
state suppression_motion_filed: bool = false
state frisk_challenged: bool = false
state taint_exception_asserted: bool = false

// --- Street & Litigation Moves ---
move file_seizure_suppression_motion {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant moves to suppress evidence as the fruit of an unlawful Fourth Amendment stop, frisk, or prolonged traffic detention."
  sets: { suppression_motion_filed = true }
  cite: ["U.S. Const. amend. IV", "Terry v. Ohio, 392 U.S. 1, 16-19 (1968)"]
}

move challenge_protective_frisk {
  actor: defendant
  jurisdiction: "us.const"
  description: "Defendant separately challenges the protective pat-down frisk as lacking reasonable suspicion that the suspect was armed and dangerous."
  sets: { frisk_challenged = true }
  cite: ["Terry v. Ohio, 392 U.S. 1, 24, 27 (1968)"]
}

move assert_taint_purged_exception {
  actor: government
  jurisdiction: "us.supreme"
  description: "Government asserts that derivative evidence is admissible via independent source (Murray), inevitable discovery (Nix), or attenuation (Strieff)."
  sets: { taint_exception_asserted = true }
  cite: ["Murray v. United States, 487 U.S. 533, 537 (1988)", "Nix v. Williams, 467 U.S. 431, 444 (1984)", "Utah v. Strieff, 579 U.S. 232, 239 (2016)"]
}

// --- Evaluative Leaf Sublemmas & Gates ---
sublemma show_of_authority_not_free_to_leave {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Mendenhall test: whether a reasonable person under the circumstances would have believed they were not free to leave or terminate the encounter."
  weigh: {
    3.6 * show_of_authority_coerciveness,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["United States v. Mendenhall, 446 U.S. 544, 554 (1980)"]
}

sublemma fourth_amendment_seizure_occurred {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Hodari D. / Torres seizure gate: either application of physical force with intent to restrain (even if suspect flees) OR actual submission to a Mendenhall show of authority."
  expr: physical_force_with_intent_to_restrain or (show_of_authority_not_free_to_leave and suspect_submitted_to_show_of_authority)
  cite: ["California v. Hodari D., 499 U.S. 621, 626 (1991)", "Torres v. Madrid, 592 U.S. 306, 311, 317 (2021)", "United States v. Mendenhall, 446 U.S. 544, 554 (1980)"]
}

sublemma reasonable_suspicion_for_stop {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Terry stop gate: specific and articulable facts supporting reasonable suspicion that criminal activity is afoot."
  weigh: {
    3.6 * reasonable_suspicion_crime_strength,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Terry v. Ohio, 392 U.S. 1, 21-22 (1968)"]
}

sublemma reasonable_suspicion_armed_and_dangerous {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Independent Terry frisk gate: specific and articulable facts supporting reasonable suspicion that the stopped individual is armed and presently dangerous."
  weigh: {
    3.6 * reasonable_suspicion_armed_dangerous,
    bias: -1.9
  } -> logistic
  n_cases: 0
  cite: ["Terry v. Ohio, 392 U.S. 1, 24, 27 (1968)"]
}

sublemma stop_or_frisk_unlawful {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Seizure or frisk violates the Fourth Amendment if: (a) traffic stop lacks objective PC/RS (Whren) or is prolonged beyond its mission without independent RS (Rodriguez); (b) street stop lacks Terry RS; or (c) frisk lacks independent armed-and-dangerous RS."
  expr: fourth_amendment_seizure_occurred and ((traffic_stop_encounter and ((not objective_traffic_violation_pc) or (stop_prolonged_beyond_traffic_mission and (not reasonable_suspicion_for_stop)))) or ((not traffic_stop_encounter) and (not reasonable_suspicion_for_stop)) or (officer_performed_frisk and frisk_challenged and (not reasonable_suspicion_armed_and_dangerous)))
  cite: ["Terry v. Ohio, 392 U.S. 1, 21-27 (1968)", "Whren v. United States, 517 U.S. 806, 813 (1996)", "Rodriguez v. United States, 575 U.S. 348, 354-57 (2015)"]
}

sublemma nix_inevitable_discovery_proven {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Nix v. Williams: prosecution proves by a preponderance of the evidence that the challenged evidence inevitably would have been discovered by lawful means."
  weigh: {
    3.6 * inevitable_discovery_preponderance,
    bias: -2.0
  } -> logistic
  n_cases: 0
  cite: ["Nix v. Williams, 467 U.S. 431, 444 (1984)"]
}

sublemma strieff_attenuation_purges_taint {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Utah v. Strieff attenuation balancing: temporal proximity, intervening circumstances (such as a valid preexisting arrest warrant), and lack of purposeful or flagrant police misconduct."
  weigh: {
    2.4 * attenuation_temporal_intervening_score,
    2.2 * preexisting_valid_arrest_warrant,
    -3.2 * flagrant_or_purposeful_misconduct,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Utah v. Strieff, 579 U.S. 232, 239-43 (2016)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule no_seizure_or_lawful_stop_admits overrides fruit_of_poisonous_tree_suppressed, taint_purged_exception_admits, default_seizure_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "When no Fourth Amendment seizure occurred (Hodari D. fleeing suspect without force), or the stop, traffic mission (Whren/Rodriguez), and any frisk were lawful, evidence is admitted."
  when: (not suppression_motion_filed) or (not fourth_amendment_seizure_occurred) or (not stop_or_frisk_unlawful)
  yields: evidence_admitted_lawful_or_no_seizure
  n_cases: 0
  cite: ["U.S. Const. amend. IV", "California v. Hodari D., 499 U.S. 621, 626 (1991)", "Whren v. United States, 517 U.S. 806, 813 (1996)"]
}

rule fruit_of_poisonous_tree_suppressed overrides taint_purged_exception_admits, default_seizure_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Evidence derived from an unlawful seizure, prolonged Rodriguez traffic stop, or unsupported Terry frisk is suppressed unless an exclusionary exception purges the taint."
  when: suppression_motion_filed and stop_or_frisk_unlawful and (not (taint_exception_asserted and (untainted_independent_source or nix_inevitable_discovery_proven or strieff_attenuation_purges_taint)))
  yields: evidence_suppressed_unlawful_seizure
  n_cases: 0
  cite: ["U.S. Const. amend. IV", "Terry v. Ohio, 392 U.S. 1, 29 (1968)", "Rodriguez v. United States, 575 U.S. 348, 354-57 (2015)"]
}

rule taint_purged_exception_admits overrides default_seizure_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Even after an unlawful stop, derivative evidence is admissible if the government proves an independent source (Murray), inevitable discovery (Nix), or attenuation (Strieff)."
  when: suppression_motion_filed and stop_or_frisk_unlawful and taint_exception_asserted and (untainted_independent_source or nix_inevitable_discovery_proven or strieff_attenuation_purges_taint)
  yields: evidence_admitted_taint_purged
  n_cases: 0
  cite: ["Murray v. United States, 487 U.S. 533, 537 (1988)", "Nix v. Williams, 467 U.S. 431, 444 (1984)", "Utah v. Strieff, 579 U.S. 232, 239 (2016)"]
}

rule default_seizure_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Fallback admission when no unlawful Fourth Amendment seizure is established."
  when: true
  yields: evidence_admitted_lawful_or_no_seizure
  n_cases: 0
  cite: ["Fed. R. Evid. 402"]
}

// --- Default Scenarios ---
scenario "Traffic Stop Prolonged for Dog Sniff Without Reasonable Suspicion (Rodriguez)" {
  observe: {
    physical_force_with_intent_to_restrain = false,
    show_of_authority_not_free_to_leave = true,
    suspect_submitted_to_show_of_authority = true,
    traffic_stop_encounter = true,
    objective_traffic_violation_pc = true,
    stop_prolonged_beyond_traffic_mission = true,
    reasonable_suspicion_for_stop = false
  }
  moves: [file_seizure_suppression_motion]
}

scenario "Lawful Terry Stop Followed by Unsupported Frisk" {
  observe: {
    physical_force_with_intent_to_restrain = false,
    show_of_authority_not_free_to_leave = true,
    suspect_submitted_to_show_of_authority = true,
    traffic_stop_encounter = false,
    reasonable_suspicion_for_stop = true,
    officer_performed_frisk = true,
    reasonable_suspicion_armed_and_dangerous = false
  }
  moves: [file_seizure_suppression_motion, challenge_protective_frisk]
}

scenario "Unlawful Stop Attenuated by Preexisting Arrest Warrant (Strieff)" {
  observe: {
    show_of_authority_not_free_to_leave = true,
    suspect_submitted_to_show_of_authority = true,
    traffic_stop_encounter = false,
    reasonable_suspicion_for_stop = false,
    strieff_attenuation_purges_taint = true
  }
  moves: [file_seizure_suppression_motion, assert_taint_purged_exception]
}
