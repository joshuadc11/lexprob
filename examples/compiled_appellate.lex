// Auto-compiled by lexprob ingest from 16 legal documents.
// Empirical priors and logistic weights calibrated via MAP estimation.

domain AppellateReview {
  description: "Federal appellate review: preservation, waiver, plain error (Olano), harmless error (Chapman/Kotteakos), and structural/jurisdictional exceptions."
  outcomes: [reversed_remanded, affirmed_harmless, affirmed_forfeited, affirmed_waived, dismissed_jurisdiction]
  default_outcome: affirmed_harmless
}

// --- Exogenous Facts (Empirical Corpus Priors) ---
fact error_occurred: bool ~ bernoulli(0.889)
fact error_is_constitutional: bool ~ bernoulli(0.278)
fact error_is_structural: bool ~ bernoulli(0.111)
fact error_is_jurisdictional: bool ~ bernoulli(0.111)
fact error_obviousness: float ~ beta(6.45, 3.46)
fact prejudice_strength: float ~ beta(1.19, 1.0)
fact fairness_integrity_impact: float ~ beta(3.62, 3.73)
fact government_evidence_strength: float ~ beta(2.42, 1.65)

// --- Procedural State ---
state preserved: bool = false
state waived: bool = false
state invited_error: bool = false
state briefed_on_appeal: bool = false
state raised_in_reply_only: bool = false
state harmlessness_forfeited: bool = false

// --- Ordered Procedural Moves ---
move timely_objection {
  actor: appellant
  description: "Appellant lodges a contemporaneous, specific objection on the record at trial."
  sets: { preserved = true }
  cite: "Fed. R. Evid. 103(a)(1); Fed. R. Crim. P. 51(b)"
}

move affirmatively_consent {
  actor: appellant
  description: "Appellant intentionally relinquishes a known right or invites the challenged ruling."
  sets: { waived = true, invited_error = true, preserved = false }
  cite: "United States v. Olano, 507 U.S. 725, 733 (1993)"
}

move raise_in_opening_brief {
  actor: appellant
  description: "Appellant squarely presents and argues the issue in the opening appellate brief."
  sets: { briefed_on_appeal = true }
  cite: "Fed. R. App. P. 28(a)(8)"
}

move raise_in_reply_brief_only {
  actor: appellant
  description: "Appellant omits the issue from the opening brief and raises it for the first time in reply."
  precondition: not briefed_on_appeal
  sets: { raised_in_reply_only = true, waived = true }
  cite: "United States v. Levy, 379 F.3d 1241, 1244 (11th Cir. 2004)"
}

move appellee_forfeits_harmlessness {
  actor: appellee
  description: "Government/appellee fails to argue harmless error in its response brief."
  sets: { harmlessness_forfeited = true }
  cite: "United States v. Giovannetti, 928 F.2d 225, 226 (7th Cir. 1991)"
}

// --- Doctrinal Rules & Calibrated Standards ---
rule jurisdictional_defect overrides waiver_bar, structural_error_rule, harmless_error_constitutional, harmless_error_nonconstitutional, plain_error_review {
  when: error_occurred and error_is_jurisdictional
  yields: dismissed_jurisdiction
  n_cases: 1
  cite: ["Steel Co. v. Citizens for a Better Environment, 523 U.S. 83 (1998)"]
}

rule no_error_found overrides structural_error_rule, harmless_error_constitutional, harmless_error_nonconstitutional, plain_error_review {
  when: not error_occurred
  yields: affirmed_harmless
  n_cases: 1
  cite: ["United States v. Frazier, 387 F.3d 1244 (11th Cir. 2004) (en banc)"]
}

rule waiver_bar overrides structural_error_rule, harmless_error_constitutional, harmless_error_nonconstitutional, plain_error_review {
  when: waived or invited_error or (not briefed_on_appeal)
  yields: affirmed_waived
  n_cases: 2
  cite: ["United States v. Silvestri, 409 F.3d 1311 (11th Cir. 2005)", "United States v. Levy, 379 F.3d 1241 (11th Cir. 2004)"]
}

rule structural_error_rule overrides harmless_error_constitutional, harmless_error_nonconstitutional, plain_error_review {
  when: error_occurred and error_is_structural and preserved and briefed_on_appeal
  yields: reversed_remanded
  n_cases: 1
  cite: ["Arizona v. Fulminante, 499 U.S. 279 (1991)"]
}

rule harmlessness_waived_by_appellee overrides harmless_error_constitutional, harmless_error_nonconstitutional {
  when: error_occurred and preserved and briefed_on_appeal and harmlessness_forfeited
  prob: 0.82
  yields: reversed_remanded else: affirmed_harmless
  n_cases: 5
  cite: ["United States v. Giovannetti, 928 F.2d 225 (7th Cir. 1991)"]
}

rule harmless_error_constitutional {
  when: error_occurred and preserved and briefed_on_appeal and error_is_constitutional
  weigh: {
    2.82 * prejudice_strength,
    -2.468 * government_evidence_strength,
    bias: 0.589
  } -> logistic -> yields: reversed_remanded else: affirmed_harmless
  n_cases: 3
  cite: ["Chapman v. California, 386 U.S. 18 (1967)", "Delaware v. Van Arsdall, 475 U.S. 673 (1986) (on remand)", "United States v. Dominguez Benitez (cf. Crawford Confrontation Clause Appeal), 412 F.3d 901 (9th Cir. 2005)"]
}

rule harmless_error_nonconstitutional {
  when: error_occurred and preserved and briefed_on_appeal and not error_is_constitutional
  weigh: {
    2.608 * prejudice_strength,
    -2.36 * government_evidence_strength,
    bias: 0.119
  } -> logistic -> yields: reversed_remanded else: affirmed_harmless
  n_cases: 2
  cite: ["Kotteakos v. United States, 328 U.S. 750 (1946)", "United States v. Lane, 474 U.S. 438 (1986)"]
}

rule plain_error_review {
  when: error_occurred and not preserved and not waived and briefed_on_appeal
  weigh: {
    1.666 * error_obviousness,
    2.7 * prejudice_strength,
    2.062 * fairness_integrity_impact,
    -1.805 * government_evidence_strength,
    bias: -3.081
  } -> logistic -> yields: reversed_remanded else: affirmed_forfeited
  n_cases: 6
  cite: ["United States v. Marcus, 560 U.S. 258 (2010)", "Rosales-Mireles v. United States, 585 U.S. 129 (2018)", "Puckett v. United States, 556 U.S. 129 (2009)", "Greer v. United States, 593 U.S. 503 (2021)", "Molina-Martinez v. United States, 578 U.S. 189 (2016)", "Henderson v. United States, 568 U.S. 266 (2013)"]
}

// --- Default Scenarios ---
scenario "Preserved Constitutional Error (Chapman)" {
  observe: {
    error_occurred = true,
    error_is_constitutional = true,
    error_is_structural = false,
    error_is_jurisdictional = false
  }
  moves: [timely_objection, raise_in_opening_brief]
}

scenario "Unpreserved Error Under Plain-Error Review (Olano)" {
  observe: {
    error_occurred = true,
    error_is_constitutional = false,
    error_is_structural = false,
    error_is_jurisdictional = false,
    error_obviousness = 0.80
  }
  moves: [raise_in_opening_brief]
}

scenario "Invited Error / Affirmative Consent" {
  observe: {
    error_occurred = true,
    error_is_jurisdictional = false
  }
  moves: [affirmatively_consent, raise_in_opening_brief]
}
