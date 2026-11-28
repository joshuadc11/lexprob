# `domains/` — Verified `.lex` Legal Formalizations

This directory holds statically verified (`lexprob check`) and pinpoint-audited (`lexprob audit`) `.lex` legal formalization modules.

For the canonical 12-subject U.S. law taxonomy, zero-conflict directory layout (`domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`), auto-discovered Python packs, and `extends` inheritance rules, see [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md).

## Current Verified Modules

| File | Subject | Jurisdiction | Pack | Status |
| :--- | :--- | :--- | :--- | :--- |
| [`domains/civpro_12b6.lex`](./civpro_12b6.lex) | `civpro` | `us.supreme` | `civpro_12b6` | Verified & Audited |
| [`domains/torts_fl.lex`](./torts_fl.lex) | `torts` | `us.fl.supreme` | `torts` | Verified & Audited |

> **Adding a new module?** Follow [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md) and [`CONTRIBUTING_AGENTS.md`](../CONTRIBUTING_AGENTS.md), and place new modules under `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`.
