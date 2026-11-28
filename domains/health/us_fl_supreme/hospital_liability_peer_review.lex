// Health Law Unit 2: Hospital Liability, Peer Review, HCQIA Immunity, NPDB & Standard of Care.
domain HospitalLiabilityPeerReview {
  jurisdiction: "us.fl.supreme"
  law_type: "state"
  description: "Hospital vicarious and corporate negligence liability, medical standard of care, federal HCQIA 4-prong conjunctive peer-review immunity, Florida peer-review malice carveout, and NPDB mandatory reporting."
  outcomes: [
    hospital_liable_vicarious,
    hospital_liable_corporate_negligence,
    peer_review_immune_hcqia,
    peer_review_liable_no_immunity,
    npdb_report_required,
    no_liability
  ]
  default_outcome: no_liability
}

// --- Exogenous Factual Inputs ---
fact is_peer_review_challenge: bool ~ bernoulli(0.35) {
  description: "Action is a physician's damages suit challenging a professional review action."
  cite: ["42 U.S.C. § 11111(a)(1)"]
}

fact is_npdb_reporting_inquiry: bool ~ bernoulli(0.20) {
  description: "Proceeding evaluates whether a hospital must report an adverse clinical privileges action to the NPDB."
  cite: ["42 U.S.C. § 11133(a)(1)"]
}

fact adverse_privileges_over_30_days: bool ~ bernoulli(0.60) {
  description: "Professional review action adversely affects clinical privileges for a period longer than 30 days."
  cite: ["42 U.S.C. § 11133(a)(1)(A)"]
}

fact actor_is_hospital_employee: bool ~ bernoulli(0.30) {
  description: "Negligent clinician is a direct W-2 employee acting within the scope of employment."
  cite: ["Restatement (Third) of Agency § 2.04"]
}

fact independent_contractor_under_hospital_control: bool ~ bernoulli(0.25) {
  description: "Independent-contractor physician or nurse works under the direct operational control of an employed hospital clinician (borrowed servant)."
  cite: ["Restatement (Second) of Agency § 227"]
}

fact hospital_held_out_apparent_agent: bool ~ bernoulli(0.30) {
  description: "Hospital held out the independent-contractor physician (e.g., ER doctor) as its apparent or ostensible agent."
  cite: ["Restatement (Second) of Torts § 429"]
}

fact joint_enterprise_community_of_interest: bool ~ bernoulli(0.15) {
  description: "Hospital and physician group share an express agreement, common purpose, community of pecuniary interest, and equal right of control."
  cite: ["St. Joseph Hosp. v. Wolff, 94 S.W.3d 513, 525-30 (Tex. 2002)"]
}

fact malice_or_intentional_fraud: bool ~ bernoulli(0.15) {
  description: "Peer review participant acted with intentional fraud or malice outside statutory good-faith protection."
  cite: ["Fla. Stat. § 395.0193(5)"]
}

fact physician_negligent: bool ~ bernoulli(0.65) {
  description: "Treating clinician departed from the prevailing professional standard of care."
  cite: ["Helling v. Carey, 519 P.2d 981, 983 (Wash. 1974)"]
}

fact customary_practice_unreasonable: bool ~ bernoulli(0.20) {
  description: "Prevailing medical custom itself failed to require a simple, inexpensive, dispositive precaution."
  cite: ["Helling v. Carey, 519 P.2d 981, 983 (Wash. 1974)"]
}

// --- Procedural & Governance States ---
state hcqia_notice_and_hearing_provided: bool = false {
  description: "Hospital afforded adequate notice and fair hearing procedures under 42 U.S.C. § 11112(a)(3), (b)."
}

state npdb_report_filed: bool = false {
  description: "Hospital timely submitted the required adverse clinical privileges report to the NPDB."
}

state hospital_credentialing_audit_failed: bool = false {
  description: "Hospital breached its non-delegable corporate duty to monitor physician competence and credentialing."
}

// --- Procedural Moves ---
move provide_hcqia_notice_and_hearing {
  actor: hospital
  jurisdiction: "us.supreme"
  description: "Provide written notice and a fair hearing opportunity satisfying HCQIA safe-harbor procedures."
  sets: { hcqia_notice_and_hearing_provided = true }
  cite: ["42 U.S.C. § 11112(a)(3)", "42 U.S.C. § 11112(b)"]
}

move file_npdb_adverse_action_report {
  actor: hospital
  jurisdiction: "us.supreme"
  description: "Report an adverse clinical privileges action exceeding 30 days to the National Practitioner Data Bank."
  sets: { npdb_report_filed = true }
  cite: ["42 U.S.C. § 11133(a)(1)"]
}

move fail_credentialing_oversight {
  actor: hospital
  jurisdiction: "us.fl.supreme"
  description: "Hospital fails to review physician qualifications or oversee clinical quality in breach of its direct corporate duty."
  sets: { hospital_credentialing_audit_failed = true }
  cite: ["Darling v. Charleston Cmty. Mem'l Hosp., 211 N.E.2d 253, 257 (Ill. 1965)", "Thompson v. Nason Hosp., 591 A.2d 703, 707 (Pa. 1991)"]
}

// --- Evaluative Sublemmas ---
sublemma furthering_quality_care {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "HCQIA Prong 1: Action taken in the reasonable belief that it was in the furtherance of quality health care."
  prob: 0.82
  n_cases: 0
  cite: ["42 U.S.C. § 11112(a)(1)"]
}

sublemma reasonable_fact_effort {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "HCQIA Prong 2: Action taken after a reasonable effort to obtain the facts of the matter."
  prob: 0.78
  n_cases: 0
  cite: ["42 U.S.C. § 11112(a)(2)"]
}

sublemma adequate_notice_and_hearing {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "HCQIA Prong 3: Action taken after adequate notice and hearing procedures are afforded to the physician."
  expr: hcqia_notice_and_hearing_provided
  cite: ["42 U.S.C. § 11112(a)(3)"]
}

sublemma reasonable_belief_warranted {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "HCQIA Prong 4: Action taken in the reasonable belief that the action was warranted by the facts known."
  prob: 0.76
  n_cases: 0
  cite: ["42 U.S.C. § 11112(a)(4)"]
}

sublemma standard_of_care_breached {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  description: "Clinician breached the applicable standard of care, including where prevailing custom itself is unreasonable under Helling."
  weigh: {
    2.2 * physician_negligent,
    1.6 * customary_practice_unreasonable,
    bias: -1.2
  } -> logistic
  n_cases: 0
  cite: ["Helling v. Carey, 519 P.2d 981, 983 (Wash. 1974)"]
}

sublemma corporate_duty_breached {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  description: "Hospital breached its direct non-delegable corporate duty to select, retain, and oversee competent medical staff."
  weigh: {
    2.4 * hospital_credentialing_audit_failed,
    bias: -1.0
  } -> logistic
  n_cases: 0
  cite: ["Darling v. Charleston Cmty. Mem'l Hosp., 211 N.E.2d 253, 257 (Ill. 1965)", "Thompson v. Nason Hosp., 591 A.2d 703, 707 (Pa. 1991)"]
}

// --- Formalistic Doctrinal Rules ---
rule npdb_mandatory_reporting_gate {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 100
  description: "Hospitals must report professional review actions adversely affecting clinical privileges for more than 30 days to the NPDB."
  when: is_npdb_reporting_inquiry and adverse_privileges_over_30_days and not npdb_report_filed
  yields: npdb_report_required
  n_cases: 0
  cite: ["42 U.S.C. § 11133(a)(1)", "42 U.S.C. § 11135(a)"]
}

rule fl_peer_review_malice_carveout {
  jurisdiction: "us.fl.stat"
  decider: "judge"
  priority: 90
  description: "Florida statutory peer-review immunity does not shield intentional fraud or malice."
  when: is_peer_review_challenge and malice_or_intentional_fraud
  yields: peer_review_liable_no_immunity
  n_cases: 0
  cite: ["Fla. Stat. § 395.0193(5)"]
}

rule hcqia_four_prong_immunity {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 85
  description: "HCQIA grants damages immunity only if ALL FOUR objective reasonableness prongs of 42 U.S.C. § 11112(a) are satisfied."
  when: is_peer_review_challenge and not malice_or_intentional_fraud and furthering_quality_care and reasonable_fact_effort and adequate_notice_and_hearing and reasonable_belief_warranted
  yields: peer_review_immune_hcqia
  n_cases: 0
  cite: ["42 U.S.C. § 11111(a)(1)", "42 U.S.C. § 11112(a)"]
}

rule hcqia_immunity_stripped_fallback {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 80
  description: "Rebutting ANY single prong of 42 U.S.C. § 11112(a) strips federal HCQIA damages immunity."
  when: is_peer_review_challenge and not malice_or_intentional_fraud
  yields: peer_review_liable_no_immunity
  n_cases: 0
  cite: ["42 U.S.C. § 11111(a)(1)", "42 U.S.C. § 11112(a)"]
}

rule vicarious_respondeat_superior {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 60
  description: "Hospital is vicariously liable under respondeat superior for employee negligence within the scope of employment."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and actor_is_hospital_employee and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Restatement (Third) of Agency § 2.04"]
}

rule vicarious_borrowed_servant {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 55
  description: "Under the borrowed servant doctrine, a hospital is vicariously liable when an independent contractor operates under an employed clinician's control."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and independent_contractor_under_hospital_control and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Restatement (Second) of Agency § 227"]
}

rule vicarious_apparent_agency {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 50
  description: "Hospital is vicariously liable for an independent-contractor physician held out to the patient as its apparent or ostensible agent."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and hospital_held_out_apparent_agent and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Restatement (Second) of Torts § 429"]
}

rule vicarious_joint_enterprise {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 45
  description: "Joint enterprise liability requires a community of pecuniary interest and equal right of control."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and joint_enterprise_community_of_interest and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["St. Joseph Hosp. v. Wolff, 94 S.W.3d 513, 525-30 (Tex. 2002)"]
}

rule corporate_negligence_direct_duty {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 40
  description: "Hospital owes a direct, non-delegable corporate duty to uphold clinical standards and oversee medical staff competence."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and corporate_duty_breached
  yields: hospital_liable_corporate_negligence
  n_cases: 0
  cite: ["Darling v. Charleston Cmty. Mem'l Hosp., 211 N.E.2d 253, 257 (Ill. 1965)", "Thompson v. Nason Hosp., 591 A.2d 703, 707 (Pa. 1991)"]
}

// --- Exam Scenarios ---
scenario "HCQIA Peer Review With Full 4-Prong Compliance" {
  description: "Hospital revokes privileges after full notice, hearing, and good-faith quality review."
  observe: {
    is_peer_review_challenge = true,
    is_npdb_reporting_inquiry = false,
    malice_or_intentional_fraud = false,
    furthering_quality_care = true,
    reasonable_fact_effort = true,
    reasonable_belief_warranted = true
  }
  moves: [provide_hcqia_notice_and_hearing]
}

scenario "Borrowed Servant Operating Room Control" {
  description: "An independent-contractor nurse works under the direct control of a hospital-employed surgeon who breaches the standard of care."
  observe: {
    is_peer_review_challenge = false,
    is_npdb_reporting_inquiry = false,
    actor_is_hospital_employee = false,
    independent_contractor_under_hospital_control = true,
    hospital_held_out_apparent_agent = false,
    joint_enterprise_community_of_interest = false,
    standard_of_care_breached = true
  }
  moves: []
}

scenario "Corporate Negligence Credentialing Failure" {
  description: "Hospital fails to monitor an independent-contractor physician's competence despite repeated red flags."
  observe: {
    is_peer_review_challenge = false,
    is_npdb_reporting_inquiry = false,
    actor_is_hospital_employee = false,
    independent_contractor_under_hospital_control = false,
    hospital_held_out_apparent_agent = false,
    joint_enterprise_community_of_interest = false,
    corporate_duty_breached = true
  }
  moves: [fail_credentialing_oversight]
}
