// Formalization of Federal Administrative Law Judicial Review (APA § 706(2)(A), Loper Bright, Major Questions, State Farm).
// Doctrinally authored skeleton (U.S. Const. art. III, 5 U.S.C. §§ 704, 706(2)(A), controlling SCOTUS precedent);
// evaluative leaf sublemmas carry honest n_cases: 0 (prior_only) until empirically calibrated.

domain AdministrativeAPAReview {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "APA § 706(2)(A) judicial review: Article III standing & § 704 finality gates, Major Questions Doctrine (West Virginia v. EPA), independent statutory interpretation post-Loper Bright, and State Farm arbitrary-and-capricious reasoned decisionmaking."
  outcomes: [agency_action_upheld, vacated_major_questions, vacated_contrary_to_statute, vacated_arbitrary_capricious, dismissed_nonjusticiable]
  default_outcome: agency_action_upheld
}

// --- Exogenous Facts (Doctrinal Priors) ---
fact article_iii_standing: bool ~ bernoulli(0.85)
fact final_agency_action: bool ~ bernoulli(0.85)
fact economic_political_significance: float ~ beta(2.5, 2.5)
fact statutory_novelty: float ~ beta(2.5, 2.5)
fact statutory_text_clarity: float ~ beta(3.0, 2.5)
fact statutory_structure_fit: float ~ beta(3.0, 2.5)
fact record_explanation_quality: float ~ beta(3.0, 2.5)
fact ignored_important_aspect: float ~ beta(2.0, 3.0)

// --- Procedural State ---
state remedies_exhausted: bool = false
state apa_petition_filed: bool = false
state major_questions_raised: bool = false
state arbitrary_capricious_raised: bool = false

// --- Litigation & Administrative Moves ---
move exhaust_administrative_remedies {
  actor: petitioner
  jurisdiction: "us.supreme"
  description: "Challenger raises objections during agency rulemaking or exhausts required administrative remedies."
  sets: { remedies_exhausted = true }
  cite: ["5 U.S.C. § 704", "Darby v. Cisneros, 509 U.S. 137, 146-47 (1993)"]
}

move petition_for_apa_review {
  actor: petitioner
  jurisdiction: "us.supreme"
  description: "Aggrieved party petitions for judicial review of final agency action under the Administrative Procedure Act."
  sets: { apa_petition_filed = true }
  cite: ["5 U.S.C. § 702", "5 U.S.C. § 706(2)(A)"]
}

move invoke_major_questions_doctrine {
  actor: petitioner
  jurisdiction: "us.supreme"
  description: "Petitioner asserts that the agency claims extraordinary authority of vast economic and political significance without clear congressional authorization."
  sets: { major_questions_raised = true }
  cite: ["West Virginia v. EPA, 597 U.S. 697, 721-23 (2022)"]
}

move challenge_arbitrary_capricious {
  actor: petitioner
  jurisdiction: "us.supreme"
  description: "Petitioner challenges the agency action as arbitrary, capricious, or an abuse of discretion under State Farm."
  sets: { arbitrary_capricious_raised = true }
  cite: ["5 U.S.C. § 706(2)(A)", "Motor Vehicle Mfrs. Ass'n v. State Farm Mut. Auto. Ins. Co., 463 U.S. 29, 43 (1983)"]
}

// --- Evaluative Leaf Sublemmas ---
sublemma major_question_triggered {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Whether the agency asserts transformative authority of vast economic and political significance based on a novel or ancillary statutory provision."
  weigh: {
    2.6 * economic_political_significance,
    2.0 * statutory_novelty,
    bias: -2.4
  } -> logistic
  n_cases: 0
  cite: ["West Virginia v. EPA, 597 U.S. 697, 721-23 (2022)", "Biden v. Nebraska, 600 U.S. 477, 501-06 (2023)"]
}

sublemma clear_congressional_authorization {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Whether Congress spoke clearly in statutory text to authorize the asserted major regulatory power."
  weigh: {
    4.0 * statutory_text_clarity,
    bias: -2.4
  } -> logistic
  n_cases: 0
  cite: ["West Virginia v. EPA, 597 U.S. 697, 723 (2022)"]
}

sublemma best_reading_supports_agency {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Post-Loper Bright independent judicial judgment: whether the single best reading of the statute authorizes the agency's action (no Chevron deference)."
  weigh: {
    2.4 * statutory_text_clarity,
    2.2 * statutory_structure_fit,
    bias: -2.2
  } -> logistic
  n_cases: 0
  cite: ["5 U.S.C. § 706", "Loper Bright Enterprises v. Raimondo, 603 U.S. 369, 412 (2024)"]
}

sublemma state_farm_reasoned_explanation {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "State Farm hard-look review: whether the agency examined the relevant data, articulated a satisfactory explanation, and did not overlook an important aspect of the problem."
  weigh: {
    3.4 * record_explanation_quality,
    -2.8 * ignored_important_aspect,
    bias: -0.7
  } -> logistic
  n_cases: 0
  cite: ["5 U.S.C. § 706(2)(A)", "Motor Vehicle Mfrs. Ass'n v. State Farm Mut. Auto. Ins. Co., 463 U.S. 29, 43 (1983)"]
}

// --- Formalistic Deductive Skeleton (Strict Override Hierarchy) ---
rule standing_and_finality_gate overrides major_questions_vacatur, loper_bright_statutory_vacatur, state_farm_arbitrary_vacatur, agency_action_affirmed {
  jurisdiction: "us.const"
  decider: "panel"
  description: "Without Article III standing, final agency action under § 704, and an APA petition, the court lacks authority to review the merits and must dismiss."
  when: (not article_iii_standing) or (not final_agency_action) or (not apa_petition_filed)
  yields: dismissed_nonjusticiable
  n_cases: 0
  cite: ["U.S. Const. art. III, § 2", "5 U.S.C. § 704", "Lujan v. Defenders of Wildlife, 504 U.S. 555, 560-61 (1992)", "Bennett v. Spear, 520 U.S. 154, 177-78 (1997)"]
}

rule major_questions_vacatur overrides loper_bright_statutory_vacatur, state_farm_arbitrary_vacatur, agency_action_affirmed {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "An agency rule implicating a major question of vast economic and political significance must be vacated unless backed by clear congressional authorization."
  when: major_questions_raised and major_question_triggered and (not clear_congressional_authorization)
  yields: vacated_major_questions
  n_cases: 0
  cite: ["West Virginia v. EPA, 597 U.S. 697, 721-23 (2022)", "5 U.S.C. § 706(2)(C)"]
}

rule loper_bright_statutory_vacatur overrides state_farm_arbitrary_vacatur, agency_action_affirmed {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Courts must exercise independent judgment under APA § 706 and set aside agency action that exceeds the best reading of the statute."
  when: not best_reading_supports_agency
  yields: vacated_contrary_to_statute
  n_cases: 0
  cite: ["5 U.S.C. § 706(2)(A)", "5 U.S.C. § 706(2)(C)", "Loper Bright Enterprises v. Raimondo, 603 U.S. 369, 412 (2024)"]
}

rule state_farm_arbitrary_vacatur overrides agency_action_affirmed {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Even when statutorily authorized, agency action lacking a reasoned explanation or ignoring an important aspect of the problem must be set aside as arbitrary and capricious."
  when: arbitrary_capricious_raised and (not state_farm_reasoned_explanation)
  yields: vacated_arbitrary_capricious
  n_cases: 0
  cite: ["5 U.S.C. § 706(2)(A)", "Motor Vehicle Mfrs. Ass'n v. State Farm Mut. Auto. Ins. Co., 463 U.S. 29, 43 (1983)"]
}

rule agency_action_affirmed {
  jurisdiction: "us.supreme"
  decider: "panel"
  description: "Final agency action within the best reading of the statute and supported by reasoned decisionmaking is upheld."
  when: true
  yields: agency_action_upheld
  n_cases: 0
  cite: ["5 U.S.C. § 706(2)(A)"]
}

// --- Default Scenarios ---
scenario "Major Questions Challenge Without Clear Congressional Authorization" {
  observe: {
    article_iii_standing = true,
    final_agency_action = true,
    major_question_triggered = true,
    clear_congressional_authorization = false
  }
  moves: [exhaust_administrative_remedies, petition_for_apa_review, invoke_major_questions_doctrine]
}

scenario "Post-Loper Bright Statutory & State Farm Hard-Look Review" {
  observe: {
    article_iii_standing = true,
    final_agency_action = true,
    statutory_text_clarity = 0.75,
    statutory_structure_fit = 0.75,
    record_explanation_quality = 0.80,
    ignored_important_aspect = 0.15
  }
  moves: [exhaust_administrative_remedies, petition_for_apa_review, challenge_arbitrary_capricious]
}
