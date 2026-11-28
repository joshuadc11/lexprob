// Florida Hospital Liability, Peer Review, Federal HCQIA Immunity & NPDB Reporting.
domain HospitalLiabilityPeerReview {
  jurisdiction: "us.fl.supreme"
  law_type: "state"
  description: "Florida hospital vicarious liability (respondeat superior, borrowed servant, apparent agency, non-delegable duty), direct corporate negligence, Florida statutory standard of care, peer-review malice carveout, federal HCQIA 4-prong conjunctive immunity, and NPDB reporting."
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
  description: "Negligent clinician is a direct hospital employee acting within the scope of employment."
  cite: ["Restatement (Third) of Agency § 2.04"]
}

fact independent_contractor_under_hospital_control: bool ~ bernoulli(0.25) {
  description: "Independent-contractor clinician operates under the hospital's direct right of control (borrowed servant)."
  cite: ["Buzan v. Mercy Hosp., Inc., 203 So. 2d 11, 13-14 (Fla. 3d DCA 1967)", "Vargas v. Dulzaides, 520 So. 2d 306, 307-08 (Fla. 3d DCA 1988)"]
}

fact hospital_held_out_apparent_agent: bool ~ bernoulli(0.30) {
  description: "Hospital represented an independent-contractor physician as its agent and the patient relied to their detriment."
  cite: ["Roessler v. Novak, 858 So. 2d 1158, 1161-62 (Fla. 2d DCA 2003)"]
}

fact non_delegable_statutory_or_contract_duty: bool ~ bernoulli(0.20) {
  description: "Hospital undertook a non-delegable statutory or contractual duty to provide the clinical service (e.g., anesthesia)."
  cite: ["Wax v. Tenet Health Sys. Hosps., Inc., 955 So. 2d 1, 9-11 (Fla. 4th DCA 2006)"]
}

fact malice_or_intentional_fraud: bool ~ bernoulli(0.15) {
  description: "Peer review participant acted with intentional fraud or malice outside Florida statutory immunity."
  cite: ["Fla. Stat. § 395.0193(5)"]
}

fact departed_prevailing_professional_standard: bool ~ bernoulli(0.65) {
  description: "Clinician breached the prevailing professional standard of care recognized as acceptable and appropriate by reasonably prudent similar providers."
  cite: ["Fla. Stat. § 766.102(1)"]
}

// --- Procedural & Governance States ---
state hcqia_notice_and_hearing_provided: bool = false {
  description: "Hospital afforded adequate notice and fair hearing procedures under 42 U.S.C. § 11112(a)(3), (b)."
}

state npdb_report_filed: bool = false {
  description: "Hospital timely submitted the required adverse clinical privileges report to the NPDB."
}

state hospital_credentialing_audit_failed: bool = false {
  description: "Hospital failed to exercise reasonable care in selecting, credentialing, or retaining competent medical staff."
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
  description: "Hospital fails to vet physician qualifications or monitor clinical competence in breach of its direct corporate duty."
  sets: { hospital_credentialing_audit_failed = true }
  cite: ["Insinga v. LaBella, 543 So. 2d 209, 214 (Fla. 1989)", "Fla. Stat. § 766.110(1)"]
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
  jurisdiction: "us.fl.stat"
  decider: "jury"
  description: "Claimant proved by the greater weight of the evidence that the clinician breached Florida's prevailing professional standard of care."
  weigh: {
    2.4 * departed_prevailing_professional_standard,
    bias: -1.1
  } -> logistic
  n_cases: 0
  cite: ["Fla. Stat. § 766.102(1)"]
}

sublemma corporate_duty_breached {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  description: "Hospital breached its direct Florida corporate duty to select and retain competent physicians on its medical staff."
  weigh: {
    2.4 * hospital_credentialing_audit_failed,
    bias: -1.0
  } -> logistic
  n_cases: 0
  cite: ["Insinga v. LaBella, 543 So. 2d 209, 214 (Fla. 1989)", "Fla. Stat. § 766.110(1)"]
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
  jurisdiction: "model.restatement"
  decider: "jury"
  priority: 60
  description: "Hospital is vicariously liable under respondeat superior for employee negligence within the scope of employment."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and actor_is_hospital_employee and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Restatement (Third) of Agency § 2.04"]
}

rule vicarious_borrowed_servant {
  jurisdiction: "us.fl.dca"
  decider: "jury"
  priority: 55
  description: "Under Florida's borrowed servant doctrine, liability tracks the entity exercising the right of control over the negligent act."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and independent_contractor_under_hospital_control and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Buzan v. Mercy Hosp., Inc., 203 So. 2d 11, 13-14 (Fla. 3d DCA 1967)", "Vargas v. Dulzaides, 520 So. 2d 306, 307-08 (Fla. 3d DCA 1988)"]
}

rule vicarious_apparent_agency {
  jurisdiction: "us.fl.dca"
  decider: "jury"
  priority: 50
  description: "Under Roessler v. Novak, a Florida hospital is vicariously liable for an independent-contractor physician held out as its apparent agent."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and hospital_held_out_apparent_agent and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Roessler v. Novak, 858 So. 2d 1158, 1161-62 (Fla. 2d DCA 2003)"]
}

rule vicarious_non_delegable_duty {
  jurisdiction: "us.fl.dca"
  decider: "jury"
  priority: 45
  description: "Under Wax v. Tenet, a Florida hospital cannot escape liability for negligence in discharging a statutory or contractual non-delegable duty."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and non_delegable_statutory_or_contract_duty and standard_of_care_breached
  yields: hospital_liable_vicarious
  n_cases: 0
  cite: ["Wax v. Tenet Health Sys. Hosps., Inc., 955 So. 2d 1, 9-11 (Fla. 4th DCA 2006)"]
}

rule corporate_negligence_direct_duty {
  jurisdiction: "us.fl.supreme"
  decider: "jury"
  priority: 40
  description: "Under Insinga v. LaBella and Fla. Stat. § 766.110, a Florida hospital owes an independent corporate duty to select and retain competent medical staff."
  when: not is_peer_review_challenge and not is_npdb_reporting_inquiry and corporate_duty_breached
  yields: hospital_liable_corporate_negligence
  n_cases: 0
  cite: ["Insinga v. LaBella, 543 So. 2d 209, 214 (Fla. 1989)", "Fla. Stat. § 766.110(1)"]
}

// --- Scenarios ---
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

scenario "Florida Apparent Agency Radiologist (Roessler)" {
  description: "Hospital furnishes an independent-contractor radiologist to a patient who relies on the hospital for care."
  observe: {
    is_peer_review_challenge = false,
    is_npdb_reporting_inquiry = false,
    actor_is_hospital_employee = false,
    independent_contractor_under_hospital_control = false,
    hospital_held_out_apparent_agent = true,
    non_delegable_statutory_or_contract_duty = false,
    standard_of_care_breached = true
  }
  moves: []
}

scenario "Florida Corporate Negligence Credentialing Failure (Insinga)" {
  description: "Hospital fails to vet staff credentials and grants privileges to an unqualified practitioner."
  observe: {
    is_peer_review_challenge = false,
    is_npdb_reporting_inquiry = false,
    actor_is_hospital_employee = false,
    independent_contractor_under_hospital_control = false,
    hospital_held_out_apparent_agent = false,
    non_delegable_statutory_or_contract_duty = false,
    corporate_duty_breached = true
  }
  moves: [fail_credentialing_oversight]
}
