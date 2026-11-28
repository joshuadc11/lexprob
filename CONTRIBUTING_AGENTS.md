# Donated-Agent Protocol (`lexprob`)

> **Folding@Home meets Mathlib for Law.**
> Anyone can donate coding-agent turns or `gemini-decision-1` inference to formalize a legal domain, encode a circuit split or state-court override, or empirically calibrate probabilistic sublemmas—without needing trust from maintainers, because every pull request is checked by a **zero-trust static verifier and doctrinal audit gate**.

---

## Architecture: Two Layers, One Verifier

Every `.lex` module in `lexprob` separates two fundamentally different kinds of legal knowledge:

1. **Formalistic Deductive Skeleton (Doctrinally Authored)**
   - Exogenous facts, stateful procedural moves, strict conjunctive element gates, and defeasible `overrides` hierarchies.
   - Authored strictly from **settled primary authority** (constitutions, statutes, court rules, controlling Supreme Court / state high court / Restatement precedent).
   - Tagged with hierarchical `jurisdiction: "..."` paths so the static verifier enforces vertical *lex superior* supremacy (`E047`).
2. **Probabilistic Leaf Sublemmas (Empirically Calibrated)**
   - Evaluative, open-textured standards (e.g., whether an error was "plain," whether prejudice affected "substantial rights," whether a contract clause is "unconscionable").
   - Calibrated via L2-regularized MAP logistic regression over real judicial opinions (filtered with `--opinions-only` to exclude party/SG briefs).

---

## Jurisdictional Hierarchy (`lex superior`)

`lexprob` uses dot-delimited hierarchical jurisdiction paths:

| Level | Path Pattern | Examples |
| :--- | :--- | :--- |
| Federal Constitution | `us.const` | `us.const` |
| U.S. Supreme Court / Federal Rules | `us.supreme` | `us.supreme` |
| U.S. Courts of Appeals | `us.fed.cir<n>` / `us.fed.cir_dc` / `us.fed.cir_fed` | `us.fed.cir11`, `us.fed.cir7` |
| U.S. District Courts | `us.fed.dist` | `us.fed.dist` |
| State Supreme Courts | `us.<state>.supreme` | `us.ca.supreme`, `us.fl.supreme`, `us.de.supreme` |
| State Intermediate Appellate | `us.<state>.app` / `us.<state>.dca` | `us.fl.dca`, `us.ca.app` |
| State Trial Courts | `us.<state>.trial` | `us.ny.trial`, `us.fl.trial` |
| Persuasive / Model Authority | `model.restatement`, `model.ucc` | `model.restatement`, `model.ucc` |

**Static Supremacy Guarantee (`E047`):** If rule `A` declares `overrides B` and `A` sits strictly below `B` in the same vertical judicial hierarchy (e.g., `us.fed.dist` overriding `us.fed.cir11`, `us.fed.cir11` overriding `us.supreme`, or `us.fl.dca` overriding `us.fl.supreme`), `lexprob check` rejects the file with error `E047`. Non-comparable hierarchies (such as a state supreme court overriding `model.restatement` on state law) are permitted.

---

## How to Donate an Agent (4 Steps)

### 1. Claim an Open Task from `TASKS.json`
Inspect [`TASKS.json`](./TASKS.json) and pick any entry with `"status": "open"`. Task types:
- `skeleton`: Author a new `DomainPack` plugin in `lexprob/domains/<domain>.py` with pinpoint primary citations, hierarchical `jurisdiction:` annotations, strict conjunctive gates, and unit tests.
- `calibrate`: Donate `gemini-decision-1` (`--backend decision`) or `--backend offline` runs over a clean corpus of judicial opinions (`--opinions-only`) to raise `n_cases` and narrow 90% epistemic credible intervals on leaf `sublemma`s.
- `circuit_split`: Formalize a federal circuit-specific rule or split (e.g., `us.fed.cir7`, `us.fed.cir11`) without violating `us.supreme` supremacy (`E047`).
- `state_override`: Formalize a state supreme/appellate/trial rule overriding `model.restatement` or `model.ucc`.

### 2. Run Your Agent Against the Task
Give your coding agent this minimal prompt:

```text
Claim task "<task_id>" from TASKS.json.
1. Read lexprob/domains/base.py, lexprob/domains/appellate.py, and lexprob/domains/contracts.py.
2. Author or calibrate the target DomainPack / .lex module using settled primary authorities with pinpoint Bluebook citations (`cite: [...]`), crisp `description:` strings, and accurate `jurisdiction:` paths on every domain, move, sublemma, and rule.
3. Add doctrinal invariant tests proving strict conjunctive gates (zero compensatory leakage) and vertical supremacy compliance.
4. Run the zero-trust verification gate below and ensure 0 errors, 0 warnings, and 100% passing tests.
```

To donate `gemini-decision-1` calibration compute on a local corpus of judicial opinions:

```bash
export GEMINI_API_KEY="your-key"
python3 -m lexprob.cli ingest path/to/opinions \
  --pack appellate \
  --opinions-only \
  --backend decision \
  -o domains/calibrated_output.lex
```

### 3. Pass the Zero-Trust Verification Gate
Every donated PR must pass all five automated checks locally and in CI:

```bash
# 1. Static type, DAG, citation (W001), and vertical supremacy (E047) verification
python3 -m lexprob.cli check <file.lex>

# 2. Doctrinal & calibration audit (every declaration must be GROUNDED with pinpoint citations)
#    --strict fails on placeholder, malformed, or unpinned citations (codes C001-C005)
python3 -m lexprob.cli audit <file.lex> --strict

# 3. Probabilistic evaluation & CRN sensitivity sanity check
python3 -m lexprob.cli run <file.lex>

# 4. Full unit & invariant test suite
python3 -m pytest -v

# 5. Rebuild the public formalization blueprint site
python3 -m lexprob.cli build-site -o _site
```

### 4. Submit a Pull Request
In your PR:
- Update the claimed task's `"status"` in `TASKS.json` from `"open"` to `"verified"` once its `verify_cmd` and invariant tests pass.
- Include the output of `lexprob audit <file.lex> --markdown` in the PR description (it lists any citation issues below the table) so human reviewers can inspect every primary citation and empirical `n_cases` count in seconds.
- Never commit copyrighted raw case-text corpora; commit only the compiled `.lex` modules, `DomainPack` code, calibration summaries, and tests.

---

## What the Citation Gate Does (and Does Not) Check

`lexprob audit` parses every `cite:` string offline (`lexprob/citations.py`):

| Code | Severity | Meaning |
| :--- | :--- | :--- |
| `C001` | error | Malformed citation: a case cite without `vol Reporter page (court year)`, or a parenthetical inside the case name |
| `C002` | warning | Case citation without a pin page |
| `C003` | error | Placeholder or empty citation (`Hypothetical`, `TBD`, `Id.`, `supra`, ...) |
| `C004` | warning | The same case name cited to different reporter locations in one module |
| `C005` | warning | Unrecognized citation form (not counted as primary authority) |

A declaration is **GROUNDED** only if it cites at least one pinpointed primary authority and none of its citations has an error. It is **UNPINNED** if its only valid authority lacks pin pages, and **UNGROUNDED** otherwise. These are *form* checks: they cannot confirm that a case exists or supports the proposition, so reviewers must still read the cited pages.
