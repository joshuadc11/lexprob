// Formalization of Delaware Corporate Fiduciary Duty Litigation.
// Doctrinally authored skeleton (Delaware Supreme Court controlling precedent);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain DelawareFiduciaryDuties {
  jurisdiction: "us.de.supreme"
  law_type: "state"
  description: "Delaware fiduciary duty review: Business Judgment Rule presumption (Aronson / Cede), Entire Fairness conjunctive review (Weinberger: fair dealing and fair price), MFW dual cleansing restoring BJR, and Corwin cleansing."
  outcomes: [business_judgment_protected, entire_fairness_upheld, fiduciary_breach_liability, dismissed_corwin_cleansed]
  default_outcome: business_judgment_protected
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact conflicted_controller: bool ~ bernoulli(0.35)
fact board_independence_score: float ~ beta(3.0, 2.5)
fact process_deliberation_quality: float ~ beta(3.0, 2.5)
fact bad_faith_indicators: float ~ beta(1.5, 4.0)
fact valuation_fairness_score: float ~ beta(3.0, 2.5)

// --- Transactional & Governance State ---
state mfw_ab_initio_conditioned: bool = false
state independent_special_committee_empowered: bool = false
state uncoerced_informed_minority_vote: bool = false
state transaction_challenged: bool = false

// --- Corporate Governance & Litigation Moves ---
move condition_ab_initio_on_mfw {
  actor: controller
  jurisdiction: "us.de.supreme"
  description: "Controlling stockholder conditions the transaction ab initio upon both independent special committee approval and an uncoerced, informed majority-of-the-minority vote."
  sets: { mfw_ab_initio_conditioned = true }
  cite: ["Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)", "In re Match Grp., Inc. Derivative Litig., 315 A.3d 446, 462-64 (Del. 2024)"]
}

move empower_special_committee {
  actor: board
  jurisdiction: "us.de.supreme"
  description: "Board establishes a wholly independent special committee empowered to select independent advisors and freely say no."
  sets: { independent_special_committee_empowered = true }
  cite: ["Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)"]
}

move obtain_informed_minority_vote {
  actor: stockholders
  jurisdiction: "us.de.supreme"
  description: "Fully informed, uncoerced disinterested stockholders approve the transaction."
  sets: { uncoerced_informed_minority_vote = true }
  cite: ["Corwin v. KKR Fin. Holdings LLC, 125 A.3d 304, 309 (Del. 2015)", "Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)"]
}

move challenge_conflicted_transaction {
  actor: plaintiff
  jurisdiction: "us.de.supreme"
  description: "Stockholder plaintiff files fiduciary-duty action challenging the board or controller transaction."
  sets: { transaction_challenged = true }
  cite: ["Aronson v. Lewis, 473 A.2d 805, 812 (Del. 1984)"]
}

// --- Evaluative Leaf Sublemmas & Doctrinal Gates ---
sublemma disinterested_independent_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Whether a majority of directors approving the transaction are disinterested and independent of any conflicted party."
  weigh: {
    3.6 * board_independence_score,
    bias: -1.8
  } -> logistic
  n_cases: 0
  cite: ["Aronson v. Lewis, 473 A.2d 805, 812 (Del. 1984)", "Cede & Co. v. Technicolor, Inc., 634 A.2d 345, 361 (Del. 1993)"]
}

sublemma good_faith_informed_process {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Whether directors acted on an informed basis and in good faith in the honest belief that the action was in the company's best interests."
  weigh: {
    3.2 * process_deliberation_quality,
    -2.8 * bad_faith_indicators,
    bias: -0.9
  } -> logistic
  n_cases: 0
  cite: ["Aronson v. Lewis, 473 A.2d 805, 812 (Del. 1984)", "In re Walt Disney Co. Derivative Litig., 906 A.2d 27, 67 (Del. 2006)"]
}

sublemma mfw_dual_cleansing {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Strict conjunctive MFW cleansing gate: ab initio conditioning, wholly independent empowered special committee, and fully informed uncoerced minority vote."
  expr: mfw_ab_initio_conditioned and independent_special_committee_empowered and uncoerced_informed_minority_vote
  cite: ["Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)", "In re Match Grp., Inc. Derivative Litig., 315 A.3d 446, 462-64 (Del. 2024)"]
}

sublemma corwin_cleansing {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Corwin cleansing gate: non-controller transaction approved by a fully informed, uncoerced vote of disinterested stockholders."
  expr: (not conflicted_controller) and uncoerced_informed_minority_vote
  cite: ["Corwin v. KKR Fin. Holdings LLC, 125 A.3d 304, 309 (Del. 2015)"]
}

sublemma fair_dealing {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Weinberger fair-dealing prong: timing, initiation, structure, negotiation, disclosure to directors, and how approvals were obtained."
  weigh: {
    2.8 * process_deliberation_quality,
    1.4 * board_independence_score,
    bias: -2.1
  } -> logistic
  n_cases: 0
  cite: ["Weinberger v. UOP, Inc., 457 A.2d 701, 711 (Del. 1983)"]
}

sublemma fair_price {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Weinberger fair-price prong: economic and financial considerations of the transaction, including assets, market value, earnings, and future prospects."
  weigh: {
    3.8 * valuation_fairness_score,
    bias: -1.9
  } -> logistic
  n_cases: 0
  cite: ["Weinberger v. UOP, Inc., 457 A.2d 701, 711 (Del. 1983)"]
}

sublemma entire_fairness_met {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Conjunctive Entire Fairness standard requiring both fair dealing and fair price."
  expr: fair_dealing and fair_price
  cite: ["Weinberger v. UOP, Inc., 457 A.2d 701, 711 (Del. 1983)"]
}

sublemma bjr_rebutted {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Business Judgment Rule presumption is rebutted by a conflicted controller, lack of board independence, or bad-faith/uninformed process unless cleansed under MFW."
  expr: (conflicted_controller or (not disinterested_independent_board) or (not good_faith_informed_process)) and (not mfw_dual_cleansing)
  cite: ["Cede & Co. v. Technicolor, Inc., 634 A.2d 345, 361 (Del. 1993)", "Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule mfw_dual_cleansing_restores_bjr overrides corwin_cleansing_dismissal, entire_fairness_satisfied, entire_fairness_breach, bjr_presumption_protects_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "When a conflicted-controller transaction satisfies all MFW dual protections ab initio, the standard of review reverts to the Business Judgment Rule."
  when: transaction_challenged and conflicted_controller and mfw_dual_cleansing
  yields: business_judgment_protected
  n_cases: 0
  cite: ["Kahn v. M & F Worldwide Corp., 88 A.3d 635, 644 (Del. 2014)", "In re Match Grp., Inc. Derivative Litig., 315 A.3d 446, 462-64 (Del. 2024)"]
}

rule corwin_cleansing_dismissal overrides entire_fairness_satisfied, entire_fairness_breach, bjr_presumption_protects_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "In a transaction not subject to entire fairness ab initio, a fully informed, uncoerced disinterested stockholder vote invokes business judgment dismissal."
  when: transaction_challenged and corwin_cleansing
  yields: dismissed_corwin_cleansed
  n_cases: 0
  cite: ["Corwin v. KKR Fin. Holdings LLC, 125 A.3d 304, 309 (Del. 2015)"]
}

rule entire_fairness_satisfied overrides entire_fairness_breach, bjr_presumption_protects_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "When Entire Fairness applies, defendants prevail if they prove both fair dealing and fair price."
  when: transaction_challenged and bjr_rebutted and entire_fairness_met
  yields: entire_fairness_upheld
  n_cases: 0
  cite: ["Weinberger v. UOP, Inc., 457 A.2d 701, 711 (Del. 1983)"]
}

rule entire_fairness_breach overrides bjr_presumption_protects_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "When the Business Judgment Rule is rebutted and defendants fail to establish both fair dealing and fair price, fiduciary breach liability attaches."
  when: transaction_challenged and bjr_rebutted
  yields: fiduciary_breach_liability
  n_cases: 0
  cite: ["Weinberger v. UOP, Inc., 457 A.2d 701, 711 (Del. 1983)", "Cede & Co. v. Technicolor, Inc., 634 A.2d 345, 361 (Del. 1993)"]
}

rule bjr_presumption_protects_board {
  jurisdiction: "us.de.supreme"
  decider: "judge"
  description: "Where the Business Judgment Rule is unrebutted, Delaware courts defer to the board's business decision."
  when: true
  yields: business_judgment_protected
  n_cases: 0
  cite: ["Aronson v. Lewis, 473 A.2d 805, 812 (Del. 1984)"]
}

// --- Default Scenarios ---
scenario "Conflicted Controller Squeeze-Out Without MFW (Entire Fairness)" {
  observe: {
    conflicted_controller = true,
    process_deliberation_quality = 0.45,
    valuation_fairness_score = 0.55
  }
  moves: [challenge_conflicted_transaction]
}

scenario "Conflicted Controller Transaction With Full MFW Dual Cleansing" {
  observe: {
    conflicted_controller = true
  }
  moves: [condition_ab_initio_on_mfw, empower_special_committee, obtain_informed_minority_vote, challenge_conflicted_transaction]
}

scenario "Non-Controller Merger Cleansed Under Corwin" {
  observe: {
    conflicted_controller = false
  }
  moves: [obtain_informed_minority_vote, challenge_conflicted_transaction]
}
