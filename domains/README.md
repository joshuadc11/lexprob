# `domains/` — Verified `.lex` Legal Formalizations

This directory holds statically verified (`lexprob check`) and pinpoint-audited (`lexprob audit`) `.lex` legal formalization modules.

For the canonical 12-subject U.S. law taxonomy, zero-conflict directory layout (`domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`), auto-discovered Python packs, and `extends` inheritance rules, see [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md).

## Current Verified Modules

| File | Subject | Jurisdiction | Pack | Status |
| :--- | :--- | :--- | :--- | :--- |
| [`domains/civpro_12b6.lex`](./civpro_12b6.lex) | `civpro` | `us.supreme` | `civpro_12b6` | Verified & Audited |
| [`vess.lex`](./civpro/us_fed_cir9/vess.lex) | `civpro` | `us.fed.cir9` | Standalone case study | Verified & Audited |
| [`domains/torts_fl.lex`](./torts_fl.lex) | `torts` | `us.fl.supreme` | `torts` | Verified & Audited |

> **Adding a new module?** Follow [`DOMAINS_GUIDE.md`](../DOMAINS_GUIDE.md) and [`CONTRIBUTING_AGENTS.md`](../CONTRIBUTING_AGENTS.md), and place new modules under `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex`.


### Replaying the section 17200 count in *Vess*

Run the historical Novartis and APA readings of the first amended complaint. The third scenario changes only how the two Novartis omissions relate to the fraud theory. Each run identifies the independent allegations and the rule that determined the outcome. The particularity and interpretation leaves use uncalibrated priors when a scenario does not fix them.

```sh
model=domains/civpro/us_fed_cir9/vess.lex
python3 -m lexprob.cli run "$model" -s Novartis
python3 -m lexprob.cli run "$model" -s "American Psychiatric Association"
python3 -m lexprob.cli run "$model" -s "Novartis alternative reading"
```

For a procedural comparison, run the national pleading model with the same two events in opposite orders. The trace shows whether a motion was pending when the court attempted to accept outside material. The site and standalone reports also support adding, reordering, and removing individual events.

```sh
model=domains/civpro_12b6.lex
python3 -m lexprob.cli run "$model" -s ordinary_claim -m file_motion_to_dismiss,accept_outside_material
python3 -m lexprob.cli run "$model" -s ordinary_claim -m accept_outside_material,file_motion_to_dismiss
```
