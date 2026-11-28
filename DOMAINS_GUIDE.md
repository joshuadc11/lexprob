# `DOMAINS_GUIDE.md` — Zero-Conflict Domain Taxonomy & Contribution Layout

To allow dozens of independent contributors and donated coding agents to formalize U.S. law in parallel **without git merge conflicts or duplicate modules**, every new domain contribution follows this canonical taxonomy and file-path grammar.

---

## 1. The 13 Canonical U.S. Law Subjects

Use one of these 13 lowercase top-level subject identifiers:

| Subject | Scope |
| :--- | :--- |
| `admin` | Administrative law (APA arbitrary-and-capricious, *Loper Bright*, major questions, exhaustion) |
| `appellate` | Appellate procedure (preservation, waiver, plain error, harmless error, standards of review) |
| `civpro` | Civil procedure (Rule 12(b)(6), Rule 9(b), jurisdiction, summary judgment, injunctions) |
| `constitutional` | Constitutional law (First Amendment, Due Process, Equal Protection, Commerce Clause) |
| `contracts` | Contract law (formation, consideration, fraud/ratification, unconscionability, remedies) |
| `corporate` | Corporate & fiduciary law (business judgment, entire fairness, *MFW*, veil piercing) |
| `criminal` | Substantive criminal law (mens rea, attempt, conspiracy, self-defense, statutory elements) |
| `crimpro` | Criminal procedure (Fourth/Fifth/Sixth Amendments, warrants, exclusionary rule, *Miranda*, *Brady*, *Strickland*) |
| `evidence` | Evidence (Rule 104/401-403/1002, Rule 404-406, Rule 607-613, Rule 701-703 / *Daubert*, hearsay & *Crawford*) |
| `health` | Health law (HIPAA Privacy Rule, Common Rule, hospital liability, HCQIA peer review, informed consent, FDA/EMTALA/FCA) |
| `ip` | Intellectual property (copyright fair use, patent eligibility/obviousness, trademark) |
| `property` | Property & housing law (takings, easements, adverse possession, habitability/eviction) |
| `torts` | Tort law (negligence, comparative fault, products liability, defamation, intentional torts) |

---

## 2. Canonical File-Path Grammar (Zero Shared-File Edits)

Every new doctrine gets its own isolated files so parallel PRs **never collide**:

| Artifact | Canonical Path | Example |
| :--- | :--- | :--- |
| `.lex` module | `domains/<subject>/<jurisdiction_slug>/<doctrine>.lex` | `domains/crimpro/us_supreme/fourth_amendment_warrants.lex` |
| Python pack (optional) | `lexprob/domains/<subject>_<doctrine>.py` | `lexprob/domains/crimpro_fourth_amendment.py` |
| Calibration batch | `calibrations/<subject>/<jurisdiction_slug>/<doctrine>/records.jsonl` | `calibrations/appellate/us_fed_cir11/plain_error/records.jsonl` |
| Unit & invariant tests | `tests/domains/test_<subject>_<jurisdiction_slug>_<doctrine>.py` | `tests/domains/test_crimpro_us_supreme_fourth_amendment.py` |

> **Auto-Discovery:** `lexprob/domains/__init__.py` automatically discovers and registers every concrete `DomainPack` subclass inside `lexprob/domains/*.py` via `pkgutil.iter_modules`. **Do NOT edit `lexprob/domains/__init__.py` or `tests/test_domains.py` when adding a new domain pack.**

---

## 3. Jurisdiction Slug Mapping

Convert dot-delimited `jurisdiction:` paths to lowercase underscore slugs (`path.replace(".", "_")`):

| `.lex` `jurisdiction:` | `jurisdiction_slug` | Meaning |
| :--- | :--- | :--- |
| `"us.const"` | `us_const` | U.S. Constitution |
| `"us.supreme"` | `us_supreme` | U.S. Supreme Court / Federal Rules / Federal Statutes |
| `"us.fed.cir11"` | `us_fed_cir11` | U.S. Court of Appeals for the Eleventh Circuit (similarly `us_fed_cir1`..`us_fed_cir11`, `us_fed_cir_dc`, `us_fed_cir_fed`) |
| `"us.fed.dist"` | `us_fed_dist` | U.S. District Courts |
| `"us.fl.stat"` | `us_fl_stat` | Enacted Florida Statutes (general: `us_<st>_stat`) |
| `"us.fl.supreme"` | `us_fl_supreme` | Florida Supreme Court (general: `us_<st>_supreme`) |
| `"us.fl.dca"` / `"us.ca.app"` | `us_fl_dca` / `us_ca_app` | State intermediate appellate courts |
| `"us.ny.trial"` | `us_ny_trial` | State trial courts |
| `"model.restatement"` | `model_restatement` | ALI Restatements of the Law (persuasive) |
| `"model.ucc"` | `model_ucc` | Uniform Commercial Code (persuasive / model) |

---

## 4. Anti-Duplication & `extends` Inheritance Rules

1. **Check before creating:** Before authoring a new `.lex` file or pack, inspect `domains/<subject>/`, `domains/`, and `TASKS.json` to ensure no equivalent skeleton already exists or is claimed (`claimed_by`).
2. **Use `extends` for circuit splits and state departures:** Never copy-paste a parent skeleton to model a circuit split or state-court override. Declare:
   ```lex
   domain EleventhCircuitAppellate extends "../../appellate/us_supreme/plain_error.lex" {
     jurisdiction: "us.fed.cir11"
     ...
   }
   ```
   The static verifier automatically merges parent + child and enforces vertical *lex superior* supremacy (`E047`).
3. **Honest calibration (`n_cases: 0`):** If a sublemma or rule has not yet been empirically calibrated from real judicial opinions, set `n_cases: 0` (`prior_only`). Never fabricate `n_cases: 1` for uncalibrated priors.
4. **Pinpoint primary authority:** Every `move`, `sublemma`, and `rule` must carry a crisp `description:` and pinpoint Bluebook primary authority in `cite: [...]` so `lexprob audit <file.lex>` exits `0`.
