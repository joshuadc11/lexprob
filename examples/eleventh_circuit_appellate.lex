// Eleventh Circuit Appellate Review module extending the federal appellate base skeleton.
// Demonstrates jurisdictional inheritance (`extends`) and circuit-specific procedural doctrine
// subject to static vertical supremacy verification (E047).

domain EleventhCircuitAppellate extends "compiled_appellate.lex" {
  jurisdiction: "us.fed.cir11"
  description: "Eleventh Circuit appellate review extending federal preservation, waiver, plain-error, and harmless-error doctrine with circuit-specific briefing and abandonment rules."
  outcomes: [reversed_remanded, affirmed_harmless, affirmed_forfeited, affirmed_waived, dismissed_jurisdiction]
  default_outcome: affirmed_harmless
}

// --- Eleventh Circuit Procedural State ---
state perfunctory_briefing: bool = false

// --- Eleventh Circuit Procedural Moves ---
move abandon_by_perfunctory_mention {
  actor: appellant
  jurisdiction: "us.fed.cir11"
  description: "Appellant makes only passing, conclusory reference to an issue in the opening brief without supporting legal authority or argument, abandoning the claim in the Eleventh Circuit."
  sets: { perfunctory_briefing = true, waived = true }
  cite: ["Sapuppo v. Allstate Floridian Ins. Co., 739 F.3d 678, 681 (11th Cir. 2014)", "Access Now, Inc. v. Southwest Airlines Co., 385 F.3d 1324, 1330 (11th Cir. 2004)"]
}

// --- Eleventh Circuit Doctrinal Rules ---
rule eleventh_circuit_perfunctory_abandonment {
  jurisdiction: "us.fed.cir11"
  description: "An issue raised only in a perfunctory manner without supporting arguments and authority is deemed abandoned and affirmed as waived in the Eleventh Circuit."
  when: perfunctory_briefing and not error_is_jurisdictional
  yields: affirmed_waived
  n_cases: 2
  cite: ["Sapuppo v. Allstate Floridian Ins. Co., 739 F.3d 678, 681 (11th Cir. 2014)", "Access Now, Inc. v. Southwest Airlines Co., 385 F.3d 1324, 1330 (11th Cir. 2004)"]
}

// --- Eleventh Circuit Scenario ---
scenario "Eleventh Circuit Perfunctory Abandonment (Sapuppo)" {
  observe: {
    error_occurred = true,
    error_is_constitutional = false,
    error_is_structural = false,
    error_is_jurisdictional = false
  }
  moves: [timely_objection, raise_in_opening_brief, abandon_by_perfunctory_mention]
}
