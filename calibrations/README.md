# `calibrations/` — Git-Native Opinion Calibration Store

This directory stores **append-only, deduplicated JSONL calibration batches** extracted from public-domain judicial opinions (never raw copyrighted case text). Anyone—or any donated coding agent—can submit new opinion calibrations via pull request without any external database or server infrastructure.

## Directory Layout

```text
calibrations/
  <pack>/
    <jurisdiction>/
      records.jsonl
```

Example: `calibrations/appellate/us.fed.cir11/records.jsonl`

## JSONL Record Schema

Each line in `records.jsonl` is one UTF-8 JSON object (`ensure_ascii=False`) with the following fields:

| Field | Type | Description |
| :--- | :--- | :--- |
| `case_id` | `string` | Unique identifier for the opinion (e.g., docket/file stem). |
| `citation` | `string` | Case citation or opinion title (used for provenance & deduplication). |
| `domain` | `string` | Domain pack name (e.g., `"appellate"`, `"contracts"`). |
| `jurisdiction` | `string` | Hierarchical `lex superior` jurisdiction path (e.g., `"us.fed.cir11"`). |
| `source_url` | `string` | Optional public URL where the opinion was fetched (empty string if local). |
| `text_sha256` | `string` | Lowercase SHA-256 hex digest of normalized UTF-8 opinion text (dedup key). |
| `extractor` | `string` | Extractor backend used (`"offline"`, `"decision"`, `"gemini"`, `"openai"`). |
| `facts` | `object` | Extracted exogenous fact values (`bool` / `float` in `[0, 1]`). |
| `moves` | `array<string>` | Ordered procedural/transactional moves observed in the opinion. |
| `sublemmas` | `object` | Extracted boolean ground truth for evaluative leaf sublemmas. |
| `rule_category` | `string` | Primary doctrinal regime governing the disposition. |
| `outcome` | `string` | Canonical outcome label from the domain pack's `outcomes` list. |
| `quote` | `string` | Short verbatim holding excerpt supporting the extraction. |

## Deduplication & Recalibration

- **Deduplication**: `save_calibration_records()` and `load_calibrations()` deduplicate records by `text_sha256` (when non-empty) or normalized `citation`.
- **Submitting an opinion**:
  ```bash
  python3 -m lexprob.cli submit-opinion --file path/to/opinion.txt --pack appellate --jurisdiction us.fed.cir11
  # or from a public URL:
  python3 -m lexprob.cli submit-opinion --url https://example.gov/opinion.html --pack appellate --jurisdiction us.fed.cir11
  ```
- **Recalibrating a `.lex` module**:
  ```bash
  python3 -m lexprob.cli recalibrate --pack appellate --jurisdiction us.fed.cir11 -o examples/cir11_calibrated_appellate.lex
  ```
