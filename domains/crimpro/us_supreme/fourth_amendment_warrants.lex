// Formalization of Fourth Amendment Search, Warrant Requirement, Exceptions, and Exclusionary Rule.
// Doctrinally authored skeleton (U.S. Const. amend. IV & controlling SCOTUS precedent);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain FourthAmendmentWarrants {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Fourth Amendment search threshold (Katz / Jones), warrant requirement, defeasible warrant exceptions (exigent circumstances, search incident to arrest, automobile, consent), Leon good-faith exception, and exclusionary rule."
  outcomes: [evidence_admitted, evidence_suppressed]
  default_outcome: evidence_admitted
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact government_action: bool ~ bernoulli(0.95)
fact physical_intrusion_on_protected_area: bool ~ bernoulli(0.35)
fact information_gathering_purpose: bool ~ bernoulli(0.80)
fact privacy_expectation_strength: float ~ beta(3.0, 2.0)
fact probable_cause_strength: float ~ beta(3.0, 2.5)
fact neutral_detached_magistrate: bool ~ bernoulli(0.90)
fact exigency_urgency: float ~ beta(2.0, 3.0)
fact police_created_exigency: float ~ beta(1.5, 4.0)
fact lawful_custodial_arrest: bool ~ bernoulli(0.30)
fact within_wingspan: bool ~ bernoulli(0.40)
fact cell_phone_contents: bool ~ bernoulli(0.25)
fact readily_mobile_vehicle: bool ~ bernoulli(0.30)
fact consent_voluntariness: float ~ beta(2.0, 3.0)
fact coercion_indicators: float ~ beta(2.0, 3.0)
fact officer_reliance_reasonableness: float ~ beta(3.0, 2.5)
fact warrant_affidavit_recklessness: float ~ beta(1.5, 4.5)

// --- Procedural State ---
state warrant_obtained: bool = false
state suppression_motion_filed: bool = false
state good_faith_invoked: bool = false
state consent_asserted: bool = false

// --- Procedural & Investigative Moves ---
move obtain_search_warrant {
  actor: government
  jurisdiction: "us.const"
  description: "Law enforcement obtains a judicial search warrant describing the place to be searched and items to be seized."
  sets: { warrant_obtained = true }
  cite: ["U.S. Const. amend. IV", "Coolidge v. New Hampshire, 403 U.S. 443, 449-53 (1971)"]
}

move file_motion_to_suppress {
  actor: defendant
  jurisdiction: "us.supreme"
  description: "Defendant moves to suppress evidence obtained from an allegedly unconstitutional search or seizure."
  sets: { suppression_motion_filed = true }
  cite: ["Fed. R. Crim. P. 12(b)(3)(C)", "Mapp v. Ohio, 367 U.S. 643, 655 (1961)"]
}

move assert_voluntary_consent {
  actor: government
  jurisdiction: "us.supreme"
  description: "Government asserts that an authorized person voluntarily consented to the warrantless search."
  sets: { consent_asserted = true }
  cite: ["Schneckloth v. Bustamonte, 412 U.S. 218, 222 (1973)"]
}

move invoke_leon_good_faith {
  actor: government
  jurisdiction: "us.supreme"
  description: "Government invokes the good-faith exception for objectively reasonable reliance on a later-invalidated warrant."
  precondition: warrant_obtained
  sets: { good_faith_invoked = true }
  cite: ["United States v. Leon, 468 U.S. 897, 922-23 (1984)"]
}

// --- Evaluative Leaf Sublemmas & Threshold Gates ---
sublemma katz_reasonable_expectation {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Katz two-part test: whether government action intruded upon a subjective expectation of privacy that society recognizes as reasonable."
  weigh: {
    3.6 * privacy_expectation_strength,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Katz v. United States, 389 U.S. 347, 361 (1967)"]
}

sublemma jones_physical_trespass {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Jones trespass test: physical intrusion onto a constitutionally protected area (person, house, paper, or effect) to obtain information."
  expr: physical_intrusion_on_protected_area and information_gathering_purpose
  cite: ["United States v. Jones, 565 U.S. 400, 404-06 (2012)"]
}

sublemma fourth_amendment_search {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Threshold Fourth Amendment gate: government action coupled with either a Katz privacy intrusion or a Jones physical trespass."
  expr: government_action and (katz_reasonable_expectation or jones_physical_trespass)
  cite: ["U.S. Const. amend. IV", "Katz v. United States, 389 U.S. 347, 361 (1967)", "United States v. Jones, 565 U.S. 400, 409 (2012)"]
}

sublemma probable_cause_present {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Whether the totality of the circumstances establishes a fair probability that contraband or evidence of a crime will be found."
  weigh: {
    3.8 * probable_cause_strength,
    bias: -1.9
  } -> logistic
  n_cases: 0
  cite: ["U.S. Const. amend. IV", "Illinois v. Gates, 462 U.S. 213, 238 (1983)"]
}

sublemma exigent_circumstances {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Whether compelling law-enforcement urgency makes the warrantless search objectively reasonable without police-created Fourth Amendment violation."
  weigh: {
    3.2 * exigency_urgency,
    -2.2 * police_created_exigency,
    bias: -1.5
  } -> logistic
  n_cases: 0
  cite: ["Kentucky v. King, 563 U.S. 452, 460-62 (2011)"]
}

sublemma search_incident_to_arrest {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Search of arrestee's person and immediate grabbing area incident to lawful custodial arrest, excluding digital cell phone contents."
  expr: lawful_custodial_arrest and within_wingspan and not cell_phone_contents
  cite: ["Chimel v. California, 395 U.S. 752, 762-63 (1969)", "Riley v. California, 573 U.S. 373, 386 (2014)"]
}

sublemma automobile_exception {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Warrantless search of a readily mobile vehicle supported by probable cause to believe it contains contraband or evidence."
  expr: readily_mobile_vehicle and probable_cause_present
  cite: ["Carroll v. United States, 267 U.S. 132, 153 (1925)", "Pennsylvania v. Labron, 518 U.S. 938, 940 (1996)"]
}

sublemma voluntary_consent {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Whether consent to search was freely and voluntarily given under the totality of the circumstances rather than the product of coercion."
  weigh: {
    3.4 * consent_voluntariness,
    -2.6 * coercion_indicators,
    bias: -0.9
  } -> logistic
  n_cases: 0
  cite: ["Schneckloth v. Bustamonte, 412 U.S. 218, 227 (1973)"]
}

sublemma leon_good_faith {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Whether officers acted in objectively reasonable reliance on a warrant issued by a neutral magistrate without reckless falsity."
  weigh: {
    3.4 * officer_reliance_reasonableness,
    -3.0 * warrant_affidavit_recklessness,
    bias: -1.1
  } -> logistic
  n_cases: 0
  cite: ["United States v. Leon, 468 U.S. 897, 922-23 (1984)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule no_fourth_amendment_search overrides valid_warrant_search, warrant_exception_applies, leon_good_faith_exception, exclusionary_rule_suppression, default_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "Absent government action constituting a Fourth Amendment search or a suppression motion, the Fourth Amendment does not bar admission."
  when: (not fourth_amendment_search) or (not suppression_motion_filed)
  yields: evidence_admitted
  n_cases: 0
  cite: ["U.S. Const. amend. IV", "Katz v. United States, 389 U.S. 347, 351 (1967)"]
}

rule valid_warrant_search overrides warrant_exception_applies, leon_good_faith_exception, exclusionary_rule_suppression, default_admitted {
  jurisdiction: "us.const"
  decider: "judge"
  description: "A search executed pursuant to a valid warrant supported by probable cause and issued by a neutral magistrate is constitutional."
  when: fourth_amendment_search and warrant_obtained and probable_cause_present and neutral_detached_magistrate
  yields: evidence_admitted
  n_cases: 0
  cite: ["U.S. Const. amend. IV", "Illinois v. Gates, 462 U.S. 213, 238-39 (1983)"]
}

rule warrant_exception_applies overrides leon_good_faith_exception, exclusionary_rule_suppression, default_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "A warrantless search is constitutionally reasonable if a settled exception applies: exigent circumstances, search incident to arrest, automobile exception, or voluntary consent."
  when: fourth_amendment_search and (exigent_circumstances or search_incident_to_arrest or automobile_exception or (consent_asserted and voluntary_consent))
  yields: evidence_admitted
  n_cases: 0
  cite: ["Kentucky v. King, 563 U.S. 452, 460 (2011)", "Chimel v. California, 395 U.S. 752, 762-63 (1969)", "Carroll v. United States, 267 U.S. 132, 153 (1925)", "Schneckloth v. Bustamonte, 412 U.S. 218, 222 (1973)"]
}

rule leon_good_faith_exception overrides exclusionary_rule_suppression, default_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Even when a warrant lacks probable cause, evidence is not suppressed if officers reasonably relied on a facially valid warrant in good faith."
  when: fourth_amendment_search and warrant_obtained and good_faith_invoked and leon_good_faith
  yields: evidence_admitted
  n_cases: 0
  cite: ["United States v. Leon, 468 U.S. 897, 922-23 (1984)"]
}

rule exclusionary_rule_suppression overrides default_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Evidence obtained from an unconstitutional search lacking a valid warrant, exception, or good-faith reliance is suppressed."
  when: fourth_amendment_search and suppression_motion_filed
  yields: evidence_suppressed
  n_cases: 0
  cite: ["Mapp v. Ohio, 367 U.S. 643, 655 (1961)", "Weeks v. United States, 232 U.S. 383, 398 (1914)"]
}

rule default_admitted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Fallback admission when no exclusionary ground is established."
  when: true
  yields: evidence_admitted
  n_cases: 0
  cite: ["Fed. R. Evid. 402"]
}

// --- Default Scenarios ---
scenario "Warrantless Cell Phone Search Incident to Arrest (Riley)" {
  observe: {
    government_action = true,
    physical_intrusion_on_protected_area = true,
    information_gathering_purpose = true,
    lawful_custodial_arrest = true,
    within_wingspan = true,
    cell_phone_contents = true,
    readily_mobile_vehicle = false,
    exigency_urgency = 0.05
  }
  moves: [file_motion_to_suppress]
}

scenario "Search With Valid Warrant Supported by Probable Cause" {
  observe: {
    government_action = true,
    privacy_expectation_strength = 0.90,
    probable_cause_strength = 0.90,
    neutral_detached_magistrate = true
  }
  moves: [obtain_search_warrant, file_motion_to_suppress]
}

scenario "No Fourth Amendment Search (Private Actor / Exposed to Public)" {
  observe: {
    fourth_amendment_search = false
  }
  moves: [file_motion_to_suppress]
}
