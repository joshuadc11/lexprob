# `domains/` — Verified `.lex` Legal Formalizations

This directory holds statically verified (`lexprob check`) and pinpoint-audited (`lexprob audit`) `.lex` legal formalization modules.

For the canonical 13-subject U.S. law taxonomy, zero-conflict directory layout (`domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`), auto-discovered Python packs, and `extends` inheritance rules, see [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md).

## Current Verified Modules

| File | Subject | Jurisdiction | Law Type | Status |
| :--- | :--- | :--- | :--- | :--- |
| [`domains/admin/us_supreme/apa_review.lex`](./admin/us_supreme/apa_review.lex) | `admin` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/civpro/us_fed_cir9/vess.lex`](./civpro/us_fed_cir9/vess.lex) | `civpro` | `us.fed.cir9` | `federal` | Verified & Audited |
| [`domains/civpro_12b6.lex`](./civpro_12b6.lex) | `civpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/corporate/us_de_supreme/fiduciary_duties.lex`](./corporate/us_de_supreme/fiduciary_duties.lex) | `corporate` | `us.de.supreme` | `state` | Verified & Audited |
| [`domains/crimpro/us_supreme/counsel_and_iac.lex`](./crimpro/us_supreme/counsel_and_iac.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/crimpro/us_supreme/fourth_amendment_warrants.lex`](./crimpro/us_supreme/fourth_amendment_warrants.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/crimpro/us_supreme/miranda_and_interrogations.lex`](./crimpro/us_supreme/miranda_and_interrogations.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/crimpro/us_supreme/pretrial_brady_speedy_trial.lex`](./crimpro/us_supreme/pretrial_brady_speedy_trial.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/crimpro/us_supreme/resolution_pleas_juries_double_jeopardy.lex`](./crimpro/us_supreme/resolution_pleas_juries_double_jeopardy.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/crimpro/us_supreme/terry_stops_and_seizures.lex`](./crimpro/us_supreme/terry_stops_and_seizures.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/hearsay.lex`](./evidence/us_supreme/hearsay.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/impeachment_and_opinions.lex`](./evidence/us_supreme/impeachment_and_opinions.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/privileges_and_policy_exclusions.lex`](./evidence/us_supreme/privileges_and_policy_exclusions.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/propensity_character_habit.lex`](./evidence/us_supreme/propensity_character_habit.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/sorter_relevance_best_evidence.lex`](./evidence/us_supreme/sorter_relevance_best_evidence.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/health/us_fl_supreme/hospital_liability_peer_review.lex`](./health/us_fl_supreme/hospital_liability_peer_review.lex) | `health` | `us.fl.supreme` | `state` | Verified & Audited |
| [`domains/health/us_supreme/emtala_and_treatment_duties.lex`](./health/us_supreme/emtala_and_treatment_duties.lex) | `health` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/health/us_supreme/fraud_and_abuse_fca_aks_stark.lex`](./health/us_supreme/fraud_and_abuse_fca_aks_stark.lex) | `health` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/health/us_supreme/hipaa_common_rule.lex`](./health/us_supreme/hipaa_common_rule.lex) | `health` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/torts_fl.lex`](./torts_fl.lex) | `torts` | `us.fl.supreme` | `state` | Verified & Audited |

> **Adding a new module?** Follow [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md) and [`CONTRIBUTING_AGENTS.md`](../CONTRIBUTING_AGENTS.md), and place new modules under `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`.
