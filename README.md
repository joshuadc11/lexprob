# LexProb — Probabilistic Legal Verification Language

`lexprob` is a domain-specific language, static verifier, probabilistic inference engine, and domain-generalizable document-ingestion compiler for legal reasoning under uncertainty.

## Two-Layer Architecture: Formal Skeleton + Probabilistic Sublemmas

Rather than either collapsing legal doctrine into an opaque black-box regression or forcing open-textured standards into brittle deductive proofs, `lexprob` separates legal reasoning into two clean layers:

1. **Formalistic Deductive Skeleton (`state`, `move`, `rule`, `overrides`)**
   - Exact Boolean conjunctions (e.g., all four *Olano* plain-error prongs, or *offer ∧ acceptance ∧ consideration* in contract formation) with zero compensatory leakage.
   - Ordered stateful procedural/transactional moves (`timely_objection`, `affirmatively_consent`, `ratify_after_discovery`).
   - Defeasible `overrides` hierarchies (e.g., jurisdictional dismissal > waiver > structural error > harmless/plain error).
2. **Probabilistic Sublemmas (`sublemma`), Correlations (`correlate`) & Exogenous Facts (`fact`)**
   - Open-textured evaluative leaf predicates (`error_is_plain`, `affects_substantial_rights`, `impugns_fairness_integrity`, `valid_consideration`) calibrated from real case corpora via MAP logistic regression or Beta priors with explicit `n_cases` epistemic credible intervals and verbatim citations.
   - Gaussian-copula leaf correlations (`correlate { sublemma_a, sublemma_b, rho: 0.60, cite: [...] }`) preserving exact marginals while modeling joint dependence across prongs.
   - Jurisdictional inheritance (`domain EleventhCircuitAppellate extends "compiled_appellate.lex" { jurisdiction: "us.fed.cir11" }`) with static vertical supremacy (`E047` *lex superior*) verification across merged parent and child modules.
   - Common Random Numbers (CRN) counterfactual sensitivity analysis over facts, sublemmas, and moves.

## Registered Domain Packs

List all registered legal domain packs:

```bash
python3 -m lexprob.cli domains
```

Built-in packs:
- **`appellate`** — Federal Appellate Review (preservation, waiver, strict four-prong *Olano* plain error, *Chapman*/*Kotteakos* harmless error, structural & jurisdictional exceptions).
- **`contracts`** — Contract Formation & Unconscionability (strict conjunctive formation skeleton over offer/acceptance/consideration, fraud & ratification overrides, and procedural/substantive unconscionability balancing).
- **`torts`** — Florida Negligence & Comparative Fault (strict conjunctive duty/breach/causation/damages gate, *McCain* zone-of-risk duty overriding Restatement (Third) § 7, and Fla. Stat. § 768.81 modified comparative fault after ch. 2023-15, including the greater-than-50-percent bar and medical-negligence carve-out).

## Quickstart

```bash
# 1. Ingest a corpus of appellate opinions into a calibrated .lex program
python3 -m lexprob.cli ingest examples/appellate_corpus -o examples/compiled_appellate.lex --pack appellate

# 2. Statically verify the .lex program (types, override cycles, sublemmas, reachability, citations)
python3 -m lexprob.cli check examples/compiled_appellate.lex

# 3. Print a Doctrinal & Calibration Audit Table (every move, sublemma, and rule with pinpoint citations & n_cases)
python3 -m lexprob.cli audit examples/compiled_appellate.lex
python3 -m lexprob.cli audit examples/compiled_appellate.lex --markdown

# 4. Run probabilistic inference, sublemma pass rates, trajectory, and CRN sensitivity
python3 -m lexprob.cli run examples/compiled_appellate.lex -s "Unpreserved Error Under Plain-Error Review (Olano)"

# 5. Generate a standalone interactive HTML report (with sublemma pass rates & live What-If sandbox)
python3 -m lexprob.cli report examples/compiled_appellate.lex -o examples/appellate_report.html \
  -s "Unpreserved Error Under Plain-Error Review (Olano)"

# 6. Build a complete static public formalization website (Lean Blueprints style, ready for GitHub Pages)
python3 -m lexprob.cli build-site -o _site
```

## Filtering Mixed Corpora to Judicial Opinions Only

When ingesting mixed directories that contain both judicial opinions and Solicitor General / party briefs (such as `data/scotus_appellate_slice` or `data/drive_corpus/bench_prose_corpus`), pass `--opinions-only` to automatically exclude party briefs and certiorari petitions:

```bash
python3 -m lexprob.cli ingest data/scotus_appellate_slice -o out/scotus_appellate.lex \
  --pack appellate --opinions-only
```

## Using Another Domain Pack (`--pack contracts`)

```bash
python3 -m lexprob.cli ingest /path/to/contract_cases -o out/contracts.lex --pack contracts
python3 -m lexprob.cli check out/contracts.lex
python3 -m lexprob.cli run out/contracts.lex
```

## Zero-Output-Token Extraction with Gemini Decisions API (`--backend decision`)

For arbitrary real-world legal opinions and PDFs, use `--backend decision` (powered by `gemini-decision-1` via `POST https://generativelanguage.googleapis.com/v1beta/decisions`) to score every domain-pack fact, move, sublemma, and disposition in a single forward pass:

```bash
export GEMINI_API_KEY="your-key"
python3 -m lexprob.cli ingest data/scotus_appellate_slice -o out/scotus_decision.lex \
  --pack appellate --opinions-only --backend decision
```

## Git-Native Opinion Calibration (`submit-opinion` & `recalibrate`)

External agents and contributors can submit deduplicated, SHA-256-hashed opinion calibration records (from a local file or public URL) to `calibrations/<pack>/<jurisdiction>/records.jsonl` and recompile Bayesian weights via PR:

```bash
# Submit an opinion from a local file or public URL
python3 -m lexprob.cli submit-opinion --file path/to/opinion.txt \
  --pack appellate --jurisdiction us.fed.cir11 --backend offline --opinions-only

# Recalibrate a verified .lex program from stored JSONL records
python3 -m lexprob.cli recalibrate --pack appellate --jurisdiction us.fed.cir11 \
  -o examples/cir11_calibrated_appellate.lex
```

## Circuit-Split & Forum-Shopping Diff (`lexprob diff`)

Compare two jurisdictional `.lex` modules structurally and probabilistically using Common Random Numbers:

```bash
python3 -m lexprob.cli diff examples/compiled_appellate.lex examples/eleventh_circuit_appellate.lex \
  -s "Eleventh Circuit Perfunctory Abandonment (Sapuppo)"
```

## Held-Out Calibration Eval, Native Question Generation, Competing Readings & Challenges

```bash
# Held-out k-fold Brier score / BSS / ECE calibration evaluation
python3 -m lexprob.cli eval-calibration --pack appellate

# Auto-generate official gemini-decision-1 JSON schema from any .lex file
python3 -m lexprob.cli emit-questions domains/civpro_12b6.lex

# Compare two competing legal readings with CRN premise attribution
python3 -m lexprob.cli compare-readings domains/civpro_12b6.lex \
  --reading-a requires_particularity=false --reading-b requires_particularity=true \
  -m file_motion_to_dismiss

# Record an adversarial doctrinal or empirical challenge (surfaced in lexprob audit & site)
python3 -m lexprob.cli challenge domains/civpro_12b6.lex \
  --target rule_9b_deficiency --kind contrary_authority \
  --cite "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1103-05 (9th Cir. 2003)" \
  --summary "9th Cir applies Rule 9(b) to claims grounded in fraud."
```

## Running Tests

```bash
python3 -m pytest -v
```
