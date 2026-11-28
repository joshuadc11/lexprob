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

4. **Jurisdictional Hierarchy (`lex superior` — Static Check `E047`)**
   - Hierarchical paths:
     - Federal: `us.const` > `us.supreme` > `us.fed.cir*` > `us.fed.dist`
     - State: `us.const` > `us.supreme` > `us.<state>.supreme` > `us.<state>.app` (or `us.<state>.dca`) > `us.<state>.trial`
     - Persuasive model codes: `model.restatement`, `model.ucc` (may be overridden by any court)
   - `lexprob check` enforces `E047`: a lower-court rule **cannot** `overrides` a binding higher-court rule within the same vertical hierarchy.

5. **Corpus Calibration with `gemini-decision-1` (Opinions Only)**
   - Exclude party and Solicitor General briefs with `--opinions-only`:
     ```bash
     export GEMINI_API_KEY="your-key"
     python3 -m lexprob.cli ingest /path/to/opinions -o out/calibrated.lex \
       --pack appellate --opinions-only --backend decision
     ```

6. **Run the Zero-Trust Verification Gate**
   ```bash
   python3 -m lexprob.cli check <your_file.lex>
   python3 -m lexprob.cli audit <your_file.lex> --strict
   python3 -m pytest -v
   ```
   - Ensure **0 errors**, **0 E047 violations**, and **0 ungrounded declarations**.

7. **Open a Pull Request**
   - Update the task status in `TASKS.json` (when fully verified), include the output of `python3 -m lexprob.cli audit <your_file.lex> --markdown` in the PR description, and submit!
