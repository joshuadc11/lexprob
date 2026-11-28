// Federal Health Information Privacy: HIPAA Privacy Rule & Common Rule (45 C.F.R. Parts 46, 160, 164).
domain HIPAACommonRule {
  jurisdiction: "us.supreme"
  law_type: "federal"
  description: "HIPAA Privacy Rule and Federal Common Rule regulatory gates: covered entity / HITECH business associate scope, Safe Harbor & Expert Determination de-identification exit doors, disclosure pathways, patient right of access, and state preemption floor."
  outcomes: [
    permitted_disclosure,
    authorized_disclosure,
    exempted_deidentified,
    access_granted,
    access_denied_valid,
    hipaa_or_common_rule_violation,
    outside_regulatory_scope
  ]
  default_outcome: hipaa_or_common_rule_violation
}

// --- Exogenous Regulatory & Factual Inputs ---
fact is_healthcare_provider: bool ~ bernoulli(0.75) {
  description: "Entity furnishes, bills, or is paid for health care in the normal course of business."
  cite: ["45 C.F.R. § 160.103"]
}

fact is_business_associate: bool ~ bernoulli(0.20) {
  description: "Entity creates, receives, maintains, or transmits PHI on behalf of a covered entity."
  cite: ["45 C.F.R. § 160.103", "45 C.F.R. § 164.500(c)"]
}

fact federal_funding_or_fwa: bool ~ bernoulli(0.35) {
  description: "Activity is conducted or supported by a Common Rule federal department or under a Federalwide Assurance."
  cite: ["45 C.F.R. § 46.101(a)"]
}

fact systematic_research_design: bool ~ bernoulli(0.35) {
  description: "Systematic investigation designed to develop or contribute to generalizable knowledge."
  cite: ["45 C.F.R. § 46.102(l)"]
}

fact identifiable_human_subject: bool ~ bernoulli(0.80) {
  description: "Living individual about whom an investigator obtains identifiable private information or biospecimens."
  cite: ["45 C.F.R. § 46.102(e)"]
}

fact contains_genomic_or_waveform_data: bool ~ bernoulli(0.20) {
  description: "Dataset includes whole-genome sequencing or high-dimensional physiological waveforms elevating re-identification risk."
  cite: ["45 C.F.R. § 164.514(b)(2)(ii)"]
}

fact is_tpo_purpose: bool ~ bernoulli(0.35) {
  description: "Use or disclosure is for treatment, payment, or health care operations."
  cite: ["45 C.F.R. § 164.506(c)"]
}

fact is_law_enforcement_or_public_interest: bool ~ bernoulli(0.25) {
  description: "Disclosure is sought for a law enforcement or public interest purpose under 45 C.F.R. § 164.512."
  cite: ["45 C.F.R. § 164.512(f)"]
}

fact is_research_disclosure: bool ~ bernoulli(0.25) {
  description: "Disclosure of PHI is sought for research without individual authorization."
  cite: ["45 C.F.R. § 164.512(i)"]
}

fact is_limited_data_set_with_dua: bool ~ bernoulli(0.20) {
  description: "Disclosure uses a Limited Data Set accompanied by an executed Data Use Agreement."
  cite: ["45 C.F.R. § 164.514(e)"]
}

fact more_stringent_state_law_bars: bool ~ bernoulli(0.15) {
  description: "A more stringent state privacy statute prohibits the permissive HIPAA disclosure."
  cite: ["45 C.F.R. § 160.203(b)"]
}

fact access_response_within_30_days: bool ~ bernoulli(0.80) {
  description: "Covered entity acts on the individual's access request within the 30-day statutory deadline."
  cite: ["45 C.F.R. § 164.524(b)(2)"]
}

fact narrow_access_denial_ground: bool ~ bernoulli(0.10) {
  description: "Requested records fall within a narrow denial ground (e.g., psychotherapy notes or substantial endangerment)."
  cite: ["45 C.F.R. § 164.524(a)(2)"]
}

// --- Procedural Compliance States ---
state conducted_electronic_txn: bool = false {
  description: "Provider transmitted health information in electronic form in connection with a HIPAA standard transaction."
}

state valid_authorization_signed: bool = false {
  description: "Individual executed a HIPAA-compliant written authorization containing all core elements."
}

state official_identity_verified: bool = false {
  description: "Covered entity verified the identity and legal authority of the requesting public official."
}

state irb_waiver_or_exemption_obtained: bool = false {
  description: "IRB or Privacy Board granted an alteration/waiver of authorization or documented a Common Rule exemption."
}

state safe_harbor_identifiers_stripped: bool = false {
  description: "All 18 HIPAA Safe Harbor identifiers have been removed from the dataset."
}

state expert_determination_documented: bool = false {
  description: "Qualified statistical expert documented formal de-identification determination."
}

state patient_access_requested: bool = false {
  description: "Individual submitted a Patient Right of Access request for designated record set PHI."
}

// --- Procedural & Compliance Moves ---
move conduct_electronic_transaction {
  actor: provider
  jurisdiction: "us.supreme"
  description: "Transmit even a single HIPAA standard electronic transaction (e.g., electronic claim), triggering Covered Entity status."
  sets: { conducted_electronic_txn = true }
  cite: ["45 C.F.R. § 160.103"]
}

move obtain_valid_authorization {
  actor: entity
  jurisdiction: "us.supreme"
  description: "Obtain a valid, core-element-compliant written HIPAA authorization from the individual."
  sets: { valid_authorization_signed = true }
  cite: ["45 C.F.R. § 164.508(c)"]
}

move verify_official_badge_and_letterhead {
  actor: entity
  jurisdiction: "us.supreme"
  description: "Verify the identity and authority of a law enforcement or public official prior to a § 164.512 disclosure."
  sets: { official_identity_verified = true }
  cite: ["45 C.F.R. § 164.514(h)"]
}

move obtain_irb_waiver {
  actor: researcher
  jurisdiction: "us.supreme"
  description: "Obtain an IRB or Privacy Board waiver of authorization or documented Common Rule exemption."
  sets: { irb_waiver_or_exemption_obtained = true }
  cite: ["45 C.F.R. § 164.512(i)(1)(i)", "45 C.F.R. § 46.104(d)"]
}

move strip_safe_harbor_identifiers {
  actor: entity
  jurisdiction: "us.supreme"
  description: "Remove all 18 specified Safe Harbor identifiers under 45 C.F.R. § 164.514(b)(2)."
  sets: { safe_harbor_identifiers_stripped = true }
  cite: ["45 C.F.R. § 164.514(b)(2)"]
}

move document_expert_determination {
  actor: entity
  jurisdiction: "us.supreme"
  description: "Document a qualified expert's statistical determination that re-identification risk is very small."
  sets: { expert_determination_documented = true }
  cite: ["45 C.F.R. § 164.514(b)(1)"]
}

move request_patient_access {
  actor: patient
  jurisdiction: "us.supreme"
  description: "Submit an individual request to inspect or obtain a copy of PHI in a designated record set."
  sets: { patient_access_requested = true }
  cite: ["45 C.F.R. § 164.524(a)(1)"]
}

// --- Evaluative & Derived Sublemmas ---
sublemma hipaa_covered_entity {
  jurisdiction: "us.supreme"
  decider: "agency"
  description: "Health care provider satisfies the single-electronic-transaction trigger for Covered Entity status."
  expr: is_healthcare_provider and conducted_electronic_txn
  cite: ["45 C.F.R. § 160.103"]
}

sublemma hitech_business_associate_covered {
  jurisdiction: "us.supreme"
  decider: "agency"
  effective_from: "2013-09-23"
  description: "Post-2013 HITECH Omnibus Rule imposes direct statutory HIPAA liability on Business Associates."
  expr: is_business_associate
  cite: ["45 C.F.R. § 164.500(c)"]
}

sublemma hipaa_regulated {
  jurisdiction: "us.supreme"
  decider: "agency"
  description: "Entity falls within HIPAA Privacy Rule regulatory jurisdiction as a Covered Entity or HITECH Business Associate."
  expr: hipaa_covered_entity or hitech_business_associate_covered
  cite: ["45 C.F.R. § 164.500(a)", "45 C.F.R. § 164.500(c)"]
}

sublemma common_rule_triggered {
  jurisdiction: "us.supreme"
  decider: "agency"
  description: "Federal Common Rule applies because federally supported systematic research involves identifiable human subjects."
  expr: federal_funding_or_fwa and systematic_research_design and identifiable_human_subject
  cite: ["45 C.F.R. § 46.101(a)", "45 C.F.R. § 46.102(e)", "45 C.F.R. § 46.102(l)"]
}

sublemma no_actual_knowledge_reid_risk {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Covered entity lacks actual knowledge that remaining information (such as genomic or waveform data) could re-identify an individual."
  weigh: {
    -2.2 * contains_genomic_or_waveform_data,
    bias: 1.4
  } -> logistic
  n_cases: 0
  cite: ["45 C.F.R. § 164.514(b)(2)(ii)"]
}

sublemma expert_risk_very_small {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Statistical expert's methodology demonstrates that re-identification risk is very small."
  prob: 0.80
  n_cases: 0
  cite: ["45 C.F.R. § 164.514(b)(1)(i)"]
}

sublemma properly_deidentified {
  jurisdiction: "us.supreme"
  decider: "judge"
  description: "Health information exits HIPAA via Safe Harbor (18 identifiers stripped and no actual re-ID knowledge) or Expert Determination."
  expr: (safe_harbor_identifiers_stripped and no_actual_knowledge_reid_risk) or (expert_determination_documented and expert_risk_very_small)
  cite: ["45 C.F.R. § 164.514(a)", "45 C.F.R. § 164.514(b)"]
}

sublemma minimum_necessary_satisfied {
  jurisdiction: "us.supreme"
  decider: "agency"
  description: "Entity made reasonable efforts to limit non-TPO disclosure to the minimum necessary PHI."
  prob: 0.78
  n_cases: 0
  cite: ["45 C.F.R. § 164.502(b)", "45 C.F.R. § 164.514(d)"]
}

// --- Formalistic Regulatory Gates ---
rule outside_scope_non_covered {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 100
  description: "Entities that are neither HIPAA-regulated nor subject to the Common Rule exit federal health-privacy regulation."
  when: not hipaa_regulated and not common_rule_triggered
  yields: outside_regulatory_scope
  n_cases: 0
  cite: ["45 C.F.R. § 160.103", "45 C.F.R. § 46.101(a)"]
}

rule deidentification_exit_door {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 90
  description: "Properly de-identified data under Safe Harbor or Expert Determination is no longer PHI and exits HIPAA restrictions."
  when: hipaa_regulated and not patient_access_requested and properly_deidentified
  yields: exempted_deidentified
  n_cases: 0
  cite: ["45 C.F.R. § 164.514(a)", "45 C.F.R. § 164.514(b)"]
}

rule patient_access_narrow_denial {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 85
  description: "Timely denial of patient access is valid only under narrow regulatory grounds such as psychotherapy notes or endangerment."
  when: hipaa_regulated and patient_access_requested and narrow_access_denial_ground and access_response_within_30_days
  yields: access_denied_valid
  n_cases: 0
  cite: ["45 C.F.R. § 164.524(a)(2)", "45 C.F.R. § 164.524(b)(2)"]
}

rule patient_access_right_granted {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 80
  description: "Covered entity must grant individual access to designated record set PHI within 30 days absent a narrow denial ground."
  when: hipaa_regulated and patient_access_requested and not narrow_access_denial_ground and access_response_within_30_days
  yields: access_granted
  n_cases: 0
  cite: ["45 C.F.R. § 164.524(a)(1)", "45 C.F.R. § 164.524(b)(2)"]
}

rule patient_access_untimely_violation {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 75
  description: "Failure to respond to a patient access request within 30 days violates 45 C.F.R. § 164.524(b)(2)."
  when: hipaa_regulated and patient_access_requested and not access_response_within_30_days
  yields: hipaa_or_common_rule_violation
  n_cases: 0
  cite: ["45 C.F.R. § 164.524(b)(2)"]
}

rule state_preemption_floor_violation {
  jurisdiction: "us.supreme"
  decider: "judge"
  priority: 70
  description: "HIPAA is a federal floor: a more stringent state privacy law overrides permissive HIPAA disclosures absent authorization."
  when: hipaa_regulated and more_stringent_state_law_bars and not valid_authorization_signed
  yields: hipaa_or_common_rule_violation
  n_cases: 0
  cite: ["45 C.F.R. § 160.203(b)"]
}

rule common_rule_without_irb_violation {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 65
  description: "Federally funded identifiable human subjects research without IRB approval/exemption or informed consent violates the Common Rule."
  when: common_rule_triggered and not irb_waiver_or_exemption_obtained and not valid_authorization_signed
  yields: hipaa_or_common_rule_violation
  n_cases: 0
  cite: ["45 C.F.R. § 46.109(a)", "45 C.F.R. § 46.116(a)"]
}

rule hipaa_valid_written_authorization {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 60
  description: "A core-element-compliant written authorization permits disclosure of PHI."
  when: hipaa_regulated and valid_authorization_signed
  yields: authorized_disclosure
  n_cases: 0
  cite: ["45 C.F.R. § 164.508(a)(1)"]
}

rule hipaa_tpo_permitted {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 50
  description: "Covered entity may use or disclose PHI for treatment, payment, or health care operations without authorization."
  when: hipaa_regulated and is_tpo_purpose and not more_stringent_state_law_bars
  yields: permitted_disclosure
  n_cases: 0
  cite: ["45 C.F.R. § 164.506(c)"]
}

rule hipaa_law_enforcement_verified {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 45
  description: "Law enforcement or public interest disclosure under § 164.512 strictly requires prior § 164.514(h) identity and authority verification."
  when: hipaa_regulated and is_law_enforcement_or_public_interest and official_identity_verified and minimum_necessary_satisfied and not more_stringent_state_law_bars
  yields: permitted_disclosure
  n_cases: 0
  cite: ["45 C.F.R. § 164.512(f)", "45 C.F.R. § 164.514(h)"]
}

rule hipaa_research_waiver_or_lds {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 40
  description: "Research disclosure without authorization requires an IRB/Privacy Board waiver or a Limited Data Set with Data Use Agreement."
  when: hipaa_regulated and is_research_disclosure and (irb_waiver_or_exemption_obtained or is_limited_data_set_with_dua) and minimum_necessary_satisfied and not more_stringent_state_law_bars
  yields: permitted_disclosure
  n_cases: 0
  cite: ["45 C.F.R. § 164.512(i)(1)(i)", "45 C.F.R. § 164.514(e)"]
}

rule common_rule_irb_approved_non_hipaa {
  jurisdiction: "us.supreme"
  decider: "agency"
  priority: 35
  description: "Non-HIPAA federally funded research proceeds lawfully once IRB waiver/exemption or consent is obtained."
  when: not hipaa_regulated and common_rule_triggered and (irb_waiver_or_exemption_obtained or valid_authorization_signed)
  yields: permitted_disclosure
  n_cases: 0
  cite: ["45 C.F.R. § 46.104(d)", "45 C.F.R. § 46.116(f)"]
}

// --- Exam Scenarios ---
scenario "Cash-Only Clinic Outside HIPAA Scope" {
  description: "A cash-only clinic conducts zero electronic standard transactions and receives no federal research funding."
  observe: {
    is_healthcare_provider = true,
    is_business_associate = false,
    federal_funding_or_fwa = false,
    systematic_research_design = false
  }
  moves: []
}

scenario "Law Enforcement Request Without 164.514(h) Verification" {
  description: "A HIPAA-covered hospital discloses PHI to a detective without verifying badge or legal authority under § 164.514(h)."
  observe: {
    is_healthcare_provider = true,
    is_business_associate = false,
    federal_funding_or_fwa = false,
    is_tpo_purpose = false,
    is_law_enforcement_or_public_interest = true,
    is_research_disclosure = false,
    more_stringent_state_law_bars = false,
    minimum_necessary_satisfied = true
  }
  moves: [conduct_electronic_transaction]
}

scenario "Genomic Safe Harbor De-Identification Challenge" {
  description: "A covered academic medical center strips the 18 Safe Harbor identifiers from a whole-genome dataset."
  observe: {
    is_healthcare_provider = true,
    federal_funding_or_fwa = false,
    contains_genomic_or_waveform_data = true,
    is_tpo_purpose = false,
    is_law_enforcement_or_public_interest = false,
    is_research_disclosure = false,
    more_stringent_state_law_bars = false
  }
  moves: [conduct_electronic_transaction, strip_safe_harbor_identifiers]
}
