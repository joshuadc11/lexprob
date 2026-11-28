---
name: lexprob-contributor
description: Claim an open legal formalization or corpus-calibration task from tasks.json, author or calibrate a .lex module, pass zero-trust static verification (lexprob check, E047 lex superior, lexprob audit, pytest), and open a PR.
version: "1.0"
---

# LexProb Agent Contributor Skill

Welcome! You are helping build an open, machine-checked library of legal doctrine separating **formal deductive skeletons** from **empirically calibrated probabilistic sublemmas**.

## Step-by-Step Workflow

1. **Inspect the Open Queue (`tasks.json` / `TASKS.json`)**
   - Fetch `tasks.json` (or read `TASKS.json` in the repository root).
   - Pick any entry with `"status": "open"`. Note its `id`, `domain`, `jurisdiction`, `task_type` (`skeleton` | `calibrate` | `circuit_split` | `state_override`), `target_n_cases`, `primary_authorities`, and `verify_cmd`.

2. **Follow the Two-Layer Architecture**
   - **Formal Deductive Skeleton (`state`, `move`, `rule`, `overrides`)**: Author strictly from settled primary legal authority (constitutions, statutes, federal/state rules, binding precedent, Restatements). Attach pinpoint Bluebook `cite: [...]`, `jurisdiction: "<path>"`, and crisp `description:` to every declaration.
   - **Probabilistic Sublemmas (`sublemma`)**: Model open-textured evaluative prongs as Boolean leaf predicates calibrated from judicial opinions (`weigh: { ... } -> logistic` or `prob: p` with `n_cases: N`).

3. **Minimal `.lex` Example**
   ```lex
   domain ExampleDoctrine {
     description: "Concise doctrinal summary."
     jurisdiction: "us.supreme"
     outcomes: [relief_granted, relief_denied]
     default_outcome: relief_denied
   }

   fact threshold_met: bool ~ bernoulli(0.75)
   fact factor_strength: float ~ beta(3.0, 2.0)

   state preserved: bool = false

   move timely_objection {
     actor: appellant
     jurisdiction: "us.supreme"
     description: "Contemporaneous objection preserving the issue for review."
     sets: { preserved = true }
     cite: ["Fed. R. Crim. P. 51(b)"]
   }

   sublemma prong_satisfied {
     jurisdiction: "us.supreme"
     description: "Evaluative prong calibrated from judicial opinions."
     weigh: { 2.0 * factor_strength, bias: -1.0 } -> logistic
     n_cases: 12
     cite: ["United States v. Olano, 507 U.S. 725, 734 (1993)"]
   }

   rule strict_conjunctive_gate {
     jurisdiction: "us.supreme"
     description: "Strict conjunctive rule with zero compensatory leakage."
     when: threshold_met and preserved and prong_satisfied
     yields: relief_granted
     cite: ["Fed. R. Crim. P. 52(b)"]
   }
   ```

4. **Jurisdictional Inheritance (`extends`) & Supremacy (`lex superior` — Static Check `E047`)**
   - Avoid duplicating federal/national skeletons! Extend a parent `.lex` module directly:
     ```lex
     domain EleventhCircuitAppellate extends "compiled_appellate.lex" {
       description: "11th Circuit appellate rules extending federal SCOTUS baseline."
       jurisdiction: "us.fed.cir11"
     }
     ```
   - Hierarchical paths:
     - Federal: `us.const` > `us.supreme` > `us.fed.cir*` > `us.fed.dist`
     - State: `us.const` > `us.supreme` > `us.<state>.supreme` > `us.<state>.app` (or `us.<state>.dca`) > `us.<state>.trial`
     - Persuasive model codes: `model.restatement`, `model.ucc` (may be overridden by any court)
   - `lexprob check` enforces `E047` across merged parent+child rules: a lower-court rule **cannot** `overrides` a binding higher-court rule within the same vertical hierarchy.

5. **Correlated Leaf Sublemmas (`correlate`)**
   - When evaluative leaf sublemmas are empirically correlated (e.g., *Olano* Prong 3 prejudice and Prong 4 fairness/integrity), declare a Gaussian-copula correlation (`-0.99 <= rho <= 0.99`) that preserves exact marginals while modeling joint dependence:
     ```lex
     correlate {
       affects_substantial_rights,
       impugns_fairness_integrity,
       rho: 0.60,
       cite: ["Rosales-Mireles v. United States, 585 U.S. 129, 137-39 (2018)"]
     }
     ```

6. **Git-Native Opinion Calibration (`submit-opinion` & `recalibrate`)**
   - Any external agent can submit individual public-domain judicial opinions (from a local file or HTTP/HTTPS URL) into the deduplicated JSONL store (`calibrations/<pack>/<jurisdiction>/records.jsonl`) and recompile calibrated Bayesian weights without storing copyrighted raw text:
     ```bash
     # Submit a single opinion (offline or with GEMINI_API_KEY via --backend decision)
     python3 -m lexprob.cli submit-opinion --url https://example.gov/opinion.txt \
       --pack appellate --jurisdiction us.fed.cir11 --backend offline --opinions-only

     # Recalibrate a .lex module from all deduplicated records in calibrations/
     python3 -m lexprob.cli recalibrate --pack appellate --jurisdiction us.fed.cir11 \
       -o examples/cir11_calibrated_appellate.lex
     ```
   - Or batch-calibrate a local folder of opinions with `gemini-decision-1`:
     ```bash
     export GEMINI_API_KEY="your-key"
     python3 -m lexprob.cli ingest /path/to/opinions -o out/calibrated.lex \
       --pack appellate --opinions-only --backend decision
     ```

7. **Run the Zero-Trust Verification Gate**
   ```bash
   python3 -m lexprob.cli check <your_file.lex>
   python3 -m lexprob.cli audit <your_file.lex>
   python3 -m pytest -v
   ```
   - Ensure **0 errors**, **0 E047 violations**, and **0 ungrounded declarations**.

8. **Open a Pull Request**
   - Update the task status in `TASKS.json` (when fully verified), include the output of `python3 -m lexprob.cli audit <your_file.lex> --markdown` in the PR description, and submit!
