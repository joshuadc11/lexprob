// Federal EMTALA Emergency Care Mandates & Persuasive Informed Consent / Emergency Treatment Duties.
domain EMTALATreatmentDuties {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "Federal EMTALA statutory duties for Medicare-participating hospitals with emergency departments (42 U.S.C. § 1395dd, Roberts v. Galen) alongside general informed-consent disclosure and emergency/therapeutic exceptions (Canterbury v. Spence)."
  outcomes: [
    emtala_screening_violation,
    emtala_stabilization_or_transfer_violation,
    informed_consent_liability,
    emergency_exception_privileged,
    treatment_compliant
  ]
  default_outcome: treatment_compliant
}

// --- Exogenous Factual Inputs ---
fact medicare_hospital_with_ed: bool ~ bernoulli(0.85) {
  description: "Facility is a Medicare-participating hospital operating an emergency department."
  cite: ["42 U.S.C. § 1395dd(a)"]
}

fact patient_presented_to_ed: bool ~ bernoulli(0.75) {
  description: "Individual came to the emergency department requesting examination or treatment."
  cite: ["42 U.S.C. § 1395dd(a)"]
}

fact emergency_medical_condition_detected: bool ~ bernoulli(0.55) {
  description: "Hospital determined that the individual has an emergency medical condition or active labor."
  cite: ["42 U.S.C. § 1395dd(b)(1)"]
}

fact patient_incapacitated_emergency: bool ~ bernoulli(0.20) {
  description: "Patient is unconscious or otherwise incapable of consenting and imminent harm outweighs delay to seek consent."
  cite: ["Canterbury v. Spence, 464 F.2d 772, 788-89 (D.C. Cir. 1972)"]
}

fact therapeutic_privilege_applies: bool ~ bernoulli(0.05) {
  description: "Risk disclosure itself poses such a severe psychological threat as to be medically contraindicated."
  cite: ["Canterbury v. Spence, 464 F.2d 772, 789 (D.C. Cir. 1972)"]
}

fact improper_economic_motive: bool ~ bernoulli(0.25) {
  description: "Hospital acted out of financial or uninsured-patient dumping motive (irrelevant to § 1395dd(b) stabilization liability under Roberts)."
  cite: ["Roberts v. Galen of Va., Inc., 525 U.S. 249, 252-53 (1999)"]
}

// --- Clinical & Procedural States ---
state uniform_screening_performed: bool = false {
  description: "Hospital provided an appropriate medical screening examination within the capability of the emergency department."
}

state condition_stabilized_before_transfer: bool = false {
  description: "Hospital provided treatment required to stabilize the emergency medical condition prior to discharge or transfer."
}

state statutory_transfer_certification_signed: bool = false {
  description: "Physician signed a written certification that medical benefits of transfer outweigh risks (or patient requested transfer in writing) and transfer is appropriate."
}

state material_risks_disclosed: bool = false {
  description: "Clinician disclosed material risks, alternatives, and expected benefits to the patient."
}

// --- Clinical Moves ---
move perform_appropriate_screening {
  actor: hospital
  jurisdiction: "us.supreme"
  description: "Provide an appropriate medical screening examination uniform with hospital standards."
  sets: { uniform_screening_performed = true }
  cite: ["42 U.S.C. § 1395dd(a)"]
}

move stabilize_emergency_condition {
  actor: hospital
  jurisdiction: "us.supreme"
  description: "Provide stabilizing treatment within staff and facility capabilities before transfer or discharge."
  sets: { condition_stabilized_before_transfer = true }
  cite: ["42 U.S.C. § 1395dd(b)(1)"]
}

move execute_appropriate_transfer_certification {
  actor: physician
  jurisdiction: "us.supreme"
  description: "Sign written transfer certification and arrange appropriate transfer of an unstabilized patient."
  sets: { statutory_transfer_certification_signed = true }
  cite: ["42 U.S.C. § 1395dd(c)(1)"]
}

move disclose_material_risks {
  actor: physician
  jurisdiction: "model.restatement"
  description: "Disclose risks a reasonable patient would consider material in deciding whether to undergo treatment."
  sets: { material_risks_disclosed = true }
  cite: ["Canterbury v. Spence, 464 F.2d 772, 786-88 (D.C. Cir. 1972)"]
}

// --- Evaluative Sublemmas ---
sublemma risk_material_to_reasonable_patient {
  jurisdiction: "model.restatement"
  decider: "jury"
  description: "An undisclosed risk would have been material to a reasonable person in the patient's position (Canterbury)."
  prob: 0.65
  n_cases: 0
  cite: ["Canterbury v. Spence, 464 F.2d 772, 786-88 (D.C. Cir. 1972)"]
}

sublemma prudent_patient_would_have_declined {
  jurisdiction: "model.restatement"
  decider: "jury"
  description: "Objective causation: a prudent person in the patient's position would have declined the procedure had the material risk been disclosed."
  prob: 0.55
  n_cases: 0
  cite: ["Canterbury v. Spence, 464 F.2d 772, 790-92 (D.C. Cir. 1972)"]
}

// --- Formalistic Doctrinal Gates ---
rule emtala_appropriate_screening_gate {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 100
  description: "A Medicare-participating hospital with an ED violates 42 U.S.C. § 1395dd(a) if it fails to provide an appropriate medical screening examination."
  when: medicare_hospital_with_ed and patient_presented_to_ed and not uniform_screening_performed
  yields: emtala_screening_violation
  n_cases: 0
  cite: ["42 U.S.C. § 1395dd(a)"]
}

rule emtala_stabilization_and_transfer_gate {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 90
  description: "Once an emergency medical condition is detected, transferring or discharging without stabilization or a valid § 1395dd(c) certification violates EMTALA regardless of improper motive (Roberts)."
  quote: "Section 1395dd(b) contains no express or implied improper motive requirement."
  when: medicare_hospital_with_ed and patient_presented_to_ed and uniform_screening_performed and emergency_medical_condition_detected and not condition_stabilized_before_transfer and not statutory_transfer_certification_signed
  yields: emtala_stabilization_or_transfer_violation
  n_cases: 0
  cite: ["42 U.S.C. § 1395dd(b)(1)", "42 U.S.C. § 1395dd(c)(1)", "Roberts v. Galen of Va., Inc., 525 U.S. 249, 252-53 (1999)"]
}

rule informed_consent_emergency_or_therapeutic_privilege {
  jurisdiction: "model.restatement"
  decider: "judge"
  priority: 70
  description: "Failure to obtain informed consent is privileged when the patient is incapacitated in an emergency or narrow therapeutic privilege applies."
  when: not material_risks_disclosed and (patient_incapacitated_emergency or therapeutic_privilege_applies)
  yields: emergency_exception_privileged
  n_cases: 0
  cite: ["Canterbury v. Spence, 464 F.2d 772, 788-90 (D.C. Cir. 1972)"]
}

rule informed_consent_canterbury_breach {
  jurisdiction: "model.restatement"
  decider: "jury"
  priority: 60
  description: "Under Canterbury v. Spence, informed-consent liability requires non-disclosure of a material risk plus objective prudent-patient causation."
  when: not material_risks_disclosed and not patient_incapacitated_emergency and not therapeutic_privilege_applies and risk_material_to_reasonable_patient and prudent_patient_would_have_declined
  yields: informed_consent_liability
  n_cases: 0
  cite: ["Canterbury v. Spence, 464 F.2d 772, 786-92 (D.C. Cir. 1972)"]
}

// --- Scenarios ---
scenario "Unstabilized Transfer Without Improper Motive (Roberts)" {
  description: "Hospital screens an emergency patient and detects an EMC, then transfers the patient unstabilized without certification or any improper economic motive."
  observe: {
    medicare_hospital_with_ed = true,
    patient_presented_to_ed = true,
    emergency_medical_condition_detected = true,
    improper_economic_motive = false
  }
  moves: [perform_appropriate_screening]
}

scenario "Unconscious Trauma Emergency Consent Exception" {
  description: "Hospital screens and stabilizes an unconscious trauma patient without prior informed-consent disclosure."
  observe: {
    medicare_hospital_with_ed = true,
    patient_presented_to_ed = true,
    emergency_medical_condition_detected = true,
    patient_incapacitated_emergency = true
  }
  moves: [perform_appropriate_screening, stabilize_emergency_condition]
}

scenario "Elective Procedure Material Risk Non-Disclosure (Canterbury)" {
  description: "Surgeon fails to disclose a material paralysis risk before an elective laminectomy where a prudent patient would have declined."
  observe: {
    medicare_hospital_with_ed = false,
    patient_presented_to_ed = false,
    patient_incapacitated_emergency = false,
    therapeutic_privilege_applies = false,
    risk_material_to_reasonable_patient = true,
    prudent_patient_would_have_declined = true
  }
  moves: []
}
