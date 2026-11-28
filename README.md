# The LexProb Project — Open Formalization & Probabilistic Verification of Law

**The LexProb Project** is an open formal-methods research initiative and static verification compiler for legal doctrine under uncertainty. It provides a domain-specific language (`.lex`), a static verifier enforcing jurisdictional supremacy and pinpoint authority grounding, a Monte Carlo probabilistic inference engine, and a public formalization registry.

---

## Architecture: Formal Deductive Skeletons & Probabilistic Sublemmas

Rather than collapsing legal doctrine into opaque statistical regressions or forcing open-textured legal standards into brittle deductive rules, `lexprob` separates legal reasoning into two explicit layers:

1. **Formalistic Deductive Skeleton (`state`, `move`, `rule`, `overrides`, `extends`)**
   - Exact Boolean conjunctions (e.g., all four *Olano* plain-error prongs, *offer ∧ acceptance ∧ consideration* in contract formation, or strict *Brady* / *Strickland* / *Daubert* gates) with zero compensatory leakage.
   - Ordered stateful procedural and transactional moves with deterministic precondition tracing.
   - Defeasible `overrides` hierarchies and cross-file jurisdictional inheritance (`extends`) checked statically against vertical *lex superior* supremacy (`E047`).
   - Temporal effective-date bounds (`effective_from`, `effective_until`, `as_of`) for statutory and rule amendments.
2. **Probabilistic Leaf Sublemmas (`sublemma`), Correlations (`correlate`) & Exogenous Facts (`fact`)**
   - Open-textured evaluative leaf predicates calibrated from judicial opinions via L2-regularized MAP logistic regression or Beta priors, with honest `n_cases: 0` (`prior_only`) disclosure when uncalibrated.
   - Gaussian-copula leaf correlations (`correlate { a, b, rho: 0.60, cite: [...] }`) preserving exact marginals while modeling joint dependence across doctrinal prongs.
   - Common Random Numbers (CRN) counterfactual sensitivity analysis and competing-reading premise attribution (`compare-readings`).

---

## Verified Registry Coverage

The registry currently ships **4 built-in domain packs** (`lexprob domains`) and **20 statically verified, pinpoint-audited `.lex` modules** spanning **13 canonical U.S. law subjects** (see [`DOMAINS_GUIDE.md`](./DOMAINS_GUIDE.md) and [`domains/README.md`](./domains/README.md)):

- **Built-in Domain Packs:** `appellate` (Federal Appellate Review), `civpro_12b6` (Federal Pleading Sufficiency, Rules 8 & 9(b)), `contracts` (Contract Formation, Fraud/Ratification & Unconscionability), `torts` (Florida Negligence & Modified Comparative Fault).
- **Standalone Verified `.lex` Modules:** Administrative Law (`apa_review`), Civil Procedure (`civpro_12b6`, `vess`), Corporate & Fiduciary Law (`fiduciary_duties`), Criminal Procedure (`fourth_amendment_warrants`, `terry_stops_and_seizures`, `miranda_and_interrogations`, `counsel_and_iac`, `pretrial_brady_speedy_trial`, `resolution_pleas_juries_double_jeopardy`), Federal Evidence (`sorter_relevance_best_evidence`, `propensity_character_habit`, `impeachment_and_opinions`, `hearsay`, `privileges_and_policy_exclusions`), Health Law (`hipaa_common_rule`, `hospital_liability_peer_review`, `fraud_and_abuse_fca_aks_stark`, `emtala_and_treatment_duties`), and Torts (`torts_fl`).

---

## Governance, Methodology & Epistemic Standards

Every contribution merged into the registry must satisfy six machine-checked standards:

1. **Two-Layer Separation:** Formal rules, moves, and overrides are authored strictly from primary legal authority; empirical case corpora calibrate only evaluative leaf sublemmas.
2. **Vertical *Lex Superior* Supremacy (`E047`):** Lower-court rules may not override binding higher-court rules within the same judicial hierarchy; state supreme courts and enacted state statutes govern state-law questions under *Erie*.
3. **Pinpoint Primary-Authority Audit (`lexprob audit`):** Every `move`, `sublemma`, and `rule` must cite verifiable pinpoint primary authority (rejecting placeholders and unpinned case citations with non-zero exit code).
4. **Honest Calibration & Held-Out Validation (`lexprob eval-calibration`):** Uncalibrated leaves explicitly declare `n_cases: 0` (`prior_only`). Calibrated models are evaluated via held-out k-fold cross-validation (Brier score, Brier Skill Score, Expected Calibration Error) and never graded on training data.
5. **Priest–Klein Selection-Bias Disclosure:** Published judicial opinions represent a non-random sample of litigated disputes (Priest & Klein, 13 J. Legal Stud. 1 (1984)); calibrated probabilities reflect litigated-case dispositions, not unconditional population base rates.
6. **Adversarial Challenge Rounds (`lexprob challenge`):** Any declaration may be formally challenged for contrary authority, missed exceptions, defective pinpoints, or empirical bias; open challenges are surfaced as `CONTESTED` in `lexprob audit` and on the public registry site.

---

## Quickstart

```bash
# 1. List registered domain packs
python3 -m lexprob.cli domains

# 2. Ingest a corpus of judicial opinions into a calibrated .lex program
python3 -m lexprob.cli ingest examples/appellate_corpus -o examples/compiled_appellate.lex --pack appellate

# 3. Statically verify types, override DAG, temporal bounds, and lex superior supremacy (E047)
python3 -m lexprob.cli check examples/compiled_appellate.lex

# 4. Run the strict pinpoint primary-authority & calibration audit
python3 -m lexprob.cli audit examples/compiled_appellate.lex
python3 -m lexprob.cli audit examples/compiled_appellate.lex --markdown

# 5. Evaluate outcome probabilities, sublemma pass rates, event trace, and CRN sensitivity
python3 -m lexprob.cli run examples/compiled_appellate.lex -s "Unpreserved Error Under Plain-Error Review (Olano)"

# 6. Generate a standalone interactive HTML verification report
python3 -m lexprob.cli report examples/compiled_appellate.lex -o examples/appellate_report.html \
  -s "Unpreserved Error Under Plain-Error Review (Olano)"

# 7. Build the static public formalization registry website
python3 -m lexprob.cli build-site -o _site
```

## Corpus Filtering & Gemini Decisions API Extraction

When ingesting mixed directories that contain both judicial opinions and party or amicus briefs, pass `--opinions-only` to exclude briefs and certiorari petitions. For automated extraction over arbitrary opinion corpora, use `--backend decision` (powered by `gemini-decision-1`):

```bash
export GEMINI_API_KEY="your-key"
python3 -m lexprob.cli ingest path/to/opinions/ -o out/calibrated.lex \
  --pack appellate --opinions-only --backend decision
```

## Git-Native Opinion Calibration, Diffs, Readings & Challenges

```bash
# Submit an individual opinion (local file or public URL) to the deduplicated JSONL calibration store
python3 -m lexprob.cli submit-opinion --file path/to/opinion.txt \
  --pack appellate --jurisdiction us.fed.cir11 --backend offline --opinions-only

# Recompile calibrated Bayesian weights from stored JSONL records
python3 -m lexprob.cli recalibrate --pack appellate --jurisdiction us.fed.cir11 \
  -o examples/cir11_calibrated_appellate.lex

# Evaluate held-out k-fold Brier score, BSS, and ECE
python3 -m lexprob.cli eval-calibration --pack appellate

# Auto-generate an official gemini-decision-1 JSON question schema directly from any .lex file
python3 -m lexprob.cli emit-questions domains/civpro_12b6.lex

# Compare two jurisdictions structurally and probabilistically (CRN)
python3 -m lexprob.cli diff examples/compiled_appellate.lex examples/eleventh_circuit_appellate.lex \
  -s "Eleventh Circuit Perfunctory Abandonment (Sapuppo)"

# Compare two competing legal readings with CRN premise attribution
python3 -m lexprob.cli compare-readings domains/civpro_12b6.lex \
  --reading-a requires_particularity=false --reading-b requires_particularity=true \
  -m file_motion_to_dismiss

# Record an adversarial doctrinal or empirical challenge (surfaced in audit & registry site)
python3 -m lexprob.cli challenge domains/civpro_12b6.lex \
  --target rule_9b_deficiency --kind contrary_authority \
  --cite "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1103-05 (9th Cir. 2003)" \
  --summary "Ninth Circuit applies Rule 9(b) to non-fraud claims grounded in fraud."
```

## Contributing & Running Tests

See [`CONTRIBUTING_AGENTS.md`](./CONTRIBUTING_AGENTS.md) and [`DOMAINS_GUIDE.md`](./DOMAINS_GUIDE.md) for the open formalization protocol and zero-conflict directory taxonomy.

```bash
python3 -m pytest -v
```

Licensed under the [MIT License](./LICENSE).
