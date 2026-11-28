// Auto-compiled by lexprob (pack: appellate) from 16 legal documents.
// Doctrinally authored skeleton: procedural moves, defeasible overrides, and conjunctive gates (settled primary authority).
// Empirically calibrated leaves: exogenous fact priors and evaluative sublemma weights (MAP logistic fit over corpus).

domain AppellateReview {
  jurisdiction: "us.supreme"
  description: "Federal appellate review: preservation, waiver, plain error (Olano four-prong conjunctive skeleton), harmless error (Chapman/Kotteakos), and structural/jurisdictional exceptions."
  outcomes: [reversed_remanded, affirmed_harmless, affirmed_forfeited, affirmed_waived, dismissed_jurisdiction]
  default_outcome: affirmed_harmless
}

// --- Exogenous Facts (Empirical Corpus Priors) ---
fact error_occurred: bool ~ bernoulli(0.889)
fact error_is_constitutional: bool ~ bernoulli(0.278)
fact error_is_structural: bool ~ bernoulli(0.111)
fact error_is_jurisdictional: bool ~ bernoulli(0.111)
fact error_obviousness: float ~ beta(6.21, 3.27)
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

// --- Ordered Procedural Moves (Settled Primary Authority) ---
move timely_objection {
  actor: appellant
  jurisdiction: "us.supreme"
  description: "Appellant lodges a contemporaneous, specific objection on the record at trial, preserving ordinary appellate review."
  sets: { preserved = true }
  cite: ["Fed. R. Evid. 103(a)(1)", "Fed. R. Crim. P. 51(b)", "Puckett v. United States, 556 U.S. 129, 134 (2009)"]
}

move affirmatively_consent {
  actor: appellant
  jurisdiction: "us.supreme"
  description: "Appellant intentionally relinquishes a known right or invites the challenged ruling, extinguishing appellate review."
  sets: { waived = true, invited_error = true, preserved = false }
  cite: ["United States v. Olano, 507 U.S. 725, 733 (1993)", "Johnson v. Zerbst, 304 U.S. 458, 464 (1938)"]
}

move raise_in_opening_brief {
  actor: appellant
  jurisdiction: "us.supreme"
  description: "Appellant squarely presents and argues the issue with authority in the opening appellate brief."
  sets: { briefed_on_appeal = true }
  cite: ["Fed. R. App. P. 28(a)(8)(A)"]
}

move raise_in_reply_brief_only {
  actor: appellant
  jurisdiction: "us.fed.cir11"
  description: "Appellant omits the issue from the opening brief and raises it for the first time in reply, abandoning the claim."
  precondition: not briefed_on_appeal
  sets: { raised_in_reply_only = true, waived = true }
  cite: ["Fed. R. App. P. 28(a)(8)(A)", "United States v. Levy, 379 F.3d 1241, 1244 (11th Cir. 2004)"]
}

move appellee_forfeits_harmlessness {
  actor: appellee
  jurisdiction: "us.fed.cir7"
  description: "Government or appellee fails to raise harmless error in its response brief, forfeiting harmlessness absent discretionary sua sponte review."
  sets: { harmlessness_forfeited = true }
  cite: ["United States v. Giovannetti, 928 F.2d 225, 226 (7th Cir. 1991)"]
}

// --- Calibrated Probabilistic Sublemmas (Evaluative Leaf Predicates) ---
sublemma error_is_plain {
  jurisdiction: "us.supreme"
  description: "Olano Prong 2: whether the error is clear or obvious under settled law rather than subject to reasonable dispute."
  weigh: {
    3.867 * error_obviousness,
    bias: -0.762
  } -> logistic
  n_cases: 6
  cite: ["Fed. R. Crim. P. 52(b)", "United States v. Olano, 507 U.S. 725, 734 (1993)", "Henderson v. United States, 568 U.S. 266, 273 (2013)", "United States v. Dominguez Benitez, 542 U.S. 74, 83 (2004)", "Rosales-Mireles v. United States, 585 U.S. 129 (2018)", "Puckett v. United States, 556 U.S. 129 (2009)"]
}

sublemma affects_substantial_rights {
  jurisdiction: "us.supreme"
  description: "Olano Prong 3 / Kotteakos standard: whether the error affected substantial rights (reasonable probability of a different outcome)."
  weigh: {
    3.248 * prejudice_strength,
    -2.711 * government_evidence_strength,
    bias: -0.108
  } -> logistic
  n_cases: 8
  cite: ["Fed. R. Crim. P. 52(a)-(b)", "Kotteakos v. United States, 328 U.S. 750, 776 (1946)", "United States v. Dominguez Benitez, 542 U.S. 74, 81-82 (2004)", "Kotteakos v. United States, 328 U.S. 750 (1946)", "United States v. Lane, 474 U.S. 438 (1986)"]
}

sublemma impugns_fairness_integrity {
  jurisdiction: "us.supreme"
  description: "Olano Prong 4: whether the error seriously affects the fairness, integrity, or public reputation of judicial proceedings."
  weigh: {
    2.58 * fairness_integrity_impact,
    1.668 * prejudice_strength,
    bias: -2.118
  } -> logistic
  n_cases: 6
  cite: ["United States v. Olano, 507 U.S. 725, 736 (1993)", "Rosales-Mireles v. United States, 585 U.S. 129, 135 (2018)", "United States v. Dominguez Benitez, 542 U.S. 74, 83 (2004)", "Rosales-Mireles v. United States, 585 U.S. 129 (2018)", "Puckett v. United States, 556 U.S. 129 (2009)", "Greer v. United States, 593 U.S. 503 (2021)"]
}

sublemma chapman_not_harmless {
  jurisdiction: "us.supreme"
  description: "Chapman standard: whether the government fails to prove a preserved constitutional error harmless beyond a reasonable doubt."
  weigh: {
    2.82 * prejudice_strength,
    -2.468 * government_evidence_strength,
    bias: 0.589
  } -> logistic
  n_cases: 3
  cite: ["Chapman v. California, 386 U.S. 18, 24 (1967)", "Neder v. United States, 527 U.S. 1, 15 (1999)", "Chapman v. California, 386 U.S. 18 (1967)", "Delaware v. Van Arsdall, 475 U.S. 673 (1986) (on remand)", "United States v. Dominguez Benitez (cf. Crawford Confrontation Clause Appeal), 412 F.3d 901 (9th Cir. 2005)"]
}

// --- Gaussian-Copula Leaf Sublemma Correlation (Rosales-Mireles) ---
correlate {
  affects_substantial_rights,
  impugns_fairness_integrity,
  rho: 0.60,
  cite: ["Rosales-Mireles v. United States, 585 U.S. 129, 137-39 (2018)"]
}

// --- Formalistic Deductive Skeleton (Deterministic Overrides & Conjunctive Gates) ---
rule jurisdictional_defect overrides waiver_bar, no_error_found, structural_error_rule, harmlessness_waived_by_appellee, harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, plain_error_reversal, plain_error_forfeited {
  jurisdiction: "us.const"
  description: "Lack of Article III standing or subject-matter jurisdiction is non-waivable and mandates dismissal regardless of preservation."
  when: error_occurred and error_is_jurisdictional
  yields: dismissed_jurisdiction
  n_cases: 1
  cite: ["U.S. Const. art. III, § 2", "Steel Co. v. Citizens for a Better Environment, 523 U.S. 83, 94-95 (1998)"]
}

rule waiver_bar overrides no_error_found, structural_error_rule, harmlessness_waived_by_appellee, harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, plain_error_reversal, plain_error_forfeited {
  jurisdiction: "us.supreme"
  description: "Intentional waiver, invited error, or failure to raise an issue in the opening brief bars appellate relief."
  when: waived or invited_error or (not briefed_on_appeal)
  yields: affirmed_waived
  n_cases: 2
  cite: ["United States v. Olano, 507 U.S. 725, 733 (1993)", "Fed. R. App. P. 28(a)(8)(A)"]
}

rule no_error_found overrides structural_error_rule, harmlessness_waived_by_appellee, harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, plain_error_reversal, plain_error_forfeited {
  jurisdiction: "us.supreme"
  description: "Where the lower court committed no legal error, the judgment must be affirmed."
  when: not error_occurred
  yields: affirmed_harmless
  n_cases: 1
  cite: ["Fed. R. Crim. P. 52(a)", "United States v. Olano, 507 U.S. 725, 732-33 (1993)"]
}

rule structural_error_rule overrides harmlessness_waived_by_appellee, harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed, plain_error_reversal, plain_error_forfeited {
  jurisdiction: "us.supreme"
  description: "Preserved structural defects affecting the framework of the trial require automatic reversal without harmless-error analysis."
  when: error_occurred and error_is_structural and preserved and briefed_on_appeal
  yields: reversed_remanded
  n_cases: 1
  cite: ["Arizona v. Fulminante, 499 U.S. 279, 309-10 (1991)", "Weaver v. Massachusetts, 582 U.S. 286, 294-95 (2017)"]
}

rule harmlessness_waived_by_appellee overrides harmless_error_constitutional_reversal, harmless_error_constitutional_affirmed, harmless_error_nonconstitutional_reversal, harmless_error_nonconstitutional_affirmed {
  jurisdiction: "us.supreme"
  description: "Under the party-presentation principle, when the government forfeits harmless-error argument on a preserved error, courts ordinarily reverse unless harmlessness is obvious sua sponte."
  when: error_occurred and preserved and briefed_on_appeal and harmlessness_forfeited
  prob: 0.82
  yields: reversed_remanded else: affirmed_harmless
  n_cases: 5
  cite: ["United States v. Sineneng-Smith, 590 U.S. 371, 375 (2020)", "United States v. Giovannetti, 928 F.2d 225, 226-27 (7th Cir. 1991)"]
}

rule harmless_error_constitutional_reversal overrides harmless_error_constitutional_affirmed {
  jurisdiction: "us.supreme"
  description: "Preserved constitutional error requires reversal unless proved harmless beyond a reasonable doubt."
  when: error_occurred and preserved and briefed_on_appeal and error_is_constitutional and (affects_substantial_rights or chapman_not_harmless)
  yields: reversed_remanded
  n_cases: 3
  cite: ["Chapman v. California, 386 U.S. 18, 24 (1967)", "28 U.S.C. § 2111"]
}

rule harmless_error_constitutional_affirmed {
  jurisdiction: "us.supreme"
  description: "Preserved constitutional error proved harmless beyond a reasonable doubt is affirmed."
  when: error_occurred and preserved and briefed_on_appeal and error_is_constitutional
  yields: affirmed_harmless
  n_cases: 3
  cite: ["Chapman v. California, 386 U.S. 18, 24 (1967)", "Fed. R. Crim. P. 52(a)"]
}

rule harmless_error_nonconstitutional_reversal overrides harmless_error_nonconstitutional_affirmed {
  jurisdiction: "us.supreme"
  description: "Preserved non-constitutional error requires reversal when it had a substantial and injurious effect on substantial rights."
  when: error_occurred and preserved and briefed_on_appeal and not error_is_constitutional and affects_substantial_rights
  yields: reversed_remanded
  n_cases: 2
  cite: ["Kotteakos v. United States, 328 U.S. 750, 776 (1946)", "Fed. R. Crim. P. 52(a)", "28 U.S.C. § 2111"]
}

rule harmless_error_nonconstitutional_affirmed {
  jurisdiction: "us.supreme"
  description: "Preserved non-constitutional error that did not affect substantial rights must be disregarded as harmless."
  when: error_occurred and preserved and briefed_on_appeal and not error_is_constitutional
  yields: affirmed_harmless
  n_cases: 2
  cite: ["Kotteakos v. United States, 328 U.S. 750, 776 (1946)", "Fed. R. Crim. P. 52(a)"]
}

// Strict Four-Prong Conjunctive Gate for Plain Error (Olano)
rule plain_error_reversal overrides plain_error_forfeited {
  jurisdiction: "us.supreme"
  description: "Forfeited error warrants reversal only if all four Olano prongs hold conjunctively: error, plainness, substantial-rights prejudice, and fairness/integrity impact."
  when: error_occurred and not preserved and not waived and briefed_on_appeal and error_is_plain and affects_substantial_rights and impugns_fairness_integrity
  yields: reversed_remanded
  n_cases: 6
  cite: ["Fed. R. Crim. P. 52(b)", "United States v. Olano, 507 U.S. 725, 732-36 (1993)", "Puckett v. United States, 556 U.S. 129, 135 (2009)"]
}

rule plain_error_forfeited {
  jurisdiction: "us.supreme"
  description: "Forfeited error that fails any single Olano prong is affirmed as forfeited."
  when: error_occurred and not preserved and not waived and briefed_on_appeal
  yields: affirmed_forfeited
  n_cases: 6
  cite: ["Fed. R. Crim. P. 52(b)", "United States v. Olano, 507 U.S. 725, 732-36 (1993)"]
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
