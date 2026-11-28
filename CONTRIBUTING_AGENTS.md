# The LexProb Project — Automated Verification & Open Contribution Protocol

**The LexProb Project** supports distributed doctrinal formalization and empirical calibration by human legal scholars and automated coding agents alike. Because every pull request is checked by a **zero-trust static verifier, pinpoint citation auditor, and invariant test suite**, external contributors may submit new doctrinal modules, jurisdictional overrides, or opinion calibrations without prior maintainer approval.

---

## Architecture: Two Layers, One Verifier

Every `.lex` module in `lexprob` separates two distinct forms of legal knowledge:

1. **Formalistic Deductive Skeleton (Doctrinally Authored)**
   - Exogenous facts, stateful procedural moves, strict conjunctive element gates, temporal effective dates, and defeasible `overrides` hierarchies.
   - Authored strictly from **settled primary authority** (constitutions, statutes, court rules, controlling Supreme Court / state high court / Restatement precedent).
   - Tagged with hierarchical `jurisdiction: "..."` paths so the static verifier enforces vertical *lex superior* supremacy (`E047`).
2. **Probabilistic Leaf Sublemmas (Empirically Calibrated)**
   - Evaluative, open-textured standards (e.g., whether an error was "plain," whether prejudice affected "substantial rights," whether a contract clause is "unconscionable").
   - Uncalibrated leaves explicitly declare `n_cases: 0` (`prior_only`). Calibrated leaves use L2-regularized MAP logistic regression over judicial opinions (filtered with `--opinions-only` to exclude party briefs) and are validated via held-out cross-validation (`lexprob eval-calibration`).

---

## Jurisdictional Hierarchy (`lex superior`)

`lexprob` uses dot-delimited hierarchical jurisdiction paths:

| Level | Path Pattern | Examples |
| :--- | :--- | :--- |
| Federal Constitution | `us.const` | `us.const` |
| U.S. Supreme Court / Federal Rules | `us.supreme` | `us.supreme` |
| U.S. Courts of Appeals | `us.fed.cir<n>` / `us.fed.cir_dc` / `us.fed.cir_fed` | `us.fed.cir11`, `us.fed.cir7` |
| U.S. District Courts | `us.fed.dist` | `us.fed.dist` |
| Enacted State Statutes | `us.<state>.stat` | `us.fl.stat`, `us.ca.stat` |
| State Supreme Courts | `us.<state>.supreme` | `us.ca.supreme`, `us.fl.supreme`, `us.de.supreme` |
| State Intermediate Appellate | `us.<state>.app` / `us.<state>.dca` | `us.fl.dca`, `us.ca.app` |
| State Trial Courts | `us.<state>.trial` | `us.ny.trial`, `us.fl.trial` |
| Persuasive / Model Authority | `model.restatement`, `model.ucc` | `model.restatement`, `model.ucc` |

**Static Supremacy Guarantee (`E047`):** If rule `A` declares `overrides B` and `A` sits strictly below `B` in the same vertical judicial hierarchy (e.g., `us.fed.dist` overriding `us.fed.cir11`, `us.fed.cir11` overriding `us.supreme`, or `us.fl.dca` overriding `us.fl.supreme`), `lexprob check` rejects the file with error `E047`. Under *Erie*, state supreme courts and enacted state statutes govern state-law questions (`law_type: "state"`), and courts may always override persuasive model rules (`model.restatement`, `model.ucc`).

---

## Contribution Workflow (4 Steps)

### 1. Select an Open Task from `TASKS.json`
Inspect [`TASKS.json`](./TASKS.json) and [`DOMAINS_GUIDE.md`](./DOMAINS_GUIDE.md), and select any entry with `"status": "open"`. Task types:
- `skeleton`: Author a `.lex` module under `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex` (and optional auto-discovered `DomainPack` in `lexprob/domains/`) with pinpoint primary citations, hierarchical `jurisdiction:` annotations, strict conjunctive gates, and unit tests in `tests/domains/`.
- `calibrate`: Submit deduplicated opinion calibrations via `lexprob submit-opinion` / `lexprob recalibrate` or `--backend decision` over a clean corpus of judicial opinions (`--opinions-only`) to raise `n_cases` and narrow 90% epistemic credible intervals.
- `circuit_split`: Extend a parent skeleton via `extends` to formalize a federal circuit-specific rule without violating `us.supreme` supremacy (`E047`).
- `state_override`: Formalize a state statutory or judicial rule overriding `model.restatement` or `model.ucc`.

### 2. Author or Calibrate the Module
Provide your coding agent with this structured prompt:

```text
Claim task "<task_id>" from TASKS.json.
1. Read DOMAINS_GUIDE.md and an existing verified module in domains/.
2. Author or calibrate the target .lex module under domains/<subject>/<jurisdiction_slug>/<doctrine>.lex using independently verified primary authorities with pinpoint Bluebook citations (`cite: [...]`), crisp `description:` strings, `decider:` tags, honest `n_cases: 0` for uncalibrated leaves, and accurate `jurisdiction:` paths.
3. Add doctrinal invariant tests in tests/domains/ proving strict conjunctive gates (zero compensatory leakage) and vertical supremacy compliance.
4. Run the automated verification gate below and ensure 0 errors, 0 warnings, exit 0 on `lexprob audit`, and 100% passing tests.
```

To run `gemini-decision-1` calibration on a local corpus of judicial opinions:

```bash
export GEMINI_API_KEY="your-key"
python3 -m lexprob.cli ingest path/to/opinions/ \
  --pack appellate \
  --opinions-only \
  --backend decision \
  -o domains/calibrated_output.lex
```

### 3. Pass the Automated Verification Gate
Every pull request must pass all five automated checks locally and in CI:

```bash
# 1. Static type, DAG, temporal, citation (W001), collision (W004), and vertical supremacy (E047) check
python3 -m lexprob.cli check <file.lex>

# 2. Strict pinpoint primary-authority & calibration audit (must exit 0)
python3 -m lexprob.cli audit <file.lex>

# 3. Probabilistic evaluation & CRN sensitivity verification
python3 -m lexprob.cli run <file.lex>

# 4. Full unit & doctrinal invariant test suite
python3 -m pytest -v

# 5. Rebuild the public formalization registry site
python3 -m lexprob.cli build-site -o _site
```

### 4. Open a Pull Request
In your pull request:
- Update the task's `"status"` in `TASKS.json` from `"open"` to `"verified"` once its `verify_cmd` and invariant tests pass.
- Include the output of `lexprob audit <file.lex> --markdown` in the PR description for rapid human review of every primary citation and empirical `n_cases` count.
- Never commit raw copyrighted case-text corpora; commit only `.lex` modules, `DomainPack` code, deduplicated JSONL calibration summaries, and tests.
