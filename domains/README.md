# `domains/` — Verified `.lex` Legal Formalizations

This directory holds statically verified (`lexprob check`) and pinpoint-audited (`lexprob audit`) `.lex` legal formalization modules.

For the canonical 12-subject U.S. law taxonomy, zero-conflict directory layout (`domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`), auto-discovered Python packs, and `extends` inheritance rules, see [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md).

## Current Verified Modules

| File | Subject | Jurisdiction | Law Type | Status |
| :--- | :--- | :--- | :--- | :--- |
| [`domains/admin/us_supreme/apa_review.lex`](./admin/us_supreme/apa_review.lex) | `admin` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/civpro/us_fed_cir9/vess.lex`](./civpro/us_fed_cir9/vess.lex) | `civpro` | `us.fed.cir9` | `federal` | Verified & Audited |
| [`domains/civpro_12b6.lex`](./civpro_12b6.lex) | `civpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/corporate/us_de_supreme/fiduciary_duties.lex`](./corporate/us_de_supreme/fiduciary_duties.lex) | `corporate` | `us.de.supreme` | `state` | Verified & Audited |
| [`domains/crimpro/us_supreme/fourth_amendment_warrants.lex`](./crimpro/us_supreme/fourth_amendment_warrants.lex) | `crimpro` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/evidence/us_supreme/hearsay.lex`](./evidence/us_supreme/hearsay.lex) | `evidence` | `us.supreme` | `federal` | Verified & Audited |
| [`domains/torts_fl.lex`](./torts_fl.lex) | `torts` | `us.fl.supreme` | `state` | Verified & Audited |

> **Adding a new module?** Follow [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md) and [`CONTRIBUTING_AGENTS.md`](../CONTRIBUTING_AGENTS.md), and place new modules under `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`.
