"""Git-native, zero-infra opinion calibration store (JSONL + SHA-256 deduplication + URL fetch)."""

from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from lexprob.domains.base import CaseRecord


def compute_text_sha256(text: str) -> str:
    """Compute a deterministic lowercase SHA-256 hex digest of normalized UTF-8 opinion text."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _normalize_citation(citation: str) -> str:
    return re.sub(r"\s+", " ", (citation or "").strip().lower())


class _HTMLTextExtractor(HTMLParser):
    """Cleanly strip HTML tags, scripts, and styles into readable plain text."""

    _BLOCK_TAGS = {
        "p",
        "div",
        "br",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "blockquote",
        "section",
        "article",
        "header",
        "footer",
    }
    _SKIP_TAGS = {"script", "style", "noscript", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and t in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and t in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._chunks.append(data)

    def get_text(self) -> str:
        raw = "".join(self._chunks)
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
        cleaned = "\n".join(lines)
        return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _strip_html(html_text: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(html_text)
    parser.close()
    return parser.get_text()


def fetch_opinion_from_url(url: str, timeout: int = 30) -> Tuple[str, str]:
    """Fetch public-domain judicial opinion text from an HTTP/HTTPS URL and return (text, sha256).

    Supports `.txt`, `.md`, `.html` (tags/scripts stripped cleanly), and `.pdf` (via `pypdf`).
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"Unsupported URL scheme {parsed.scheme!r}; expected http or https")

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "lexprob/0.2 (+https://github.com/lexprob)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()
        content_type = ""
        if getattr(resp, "headers", None) is not None:
            content_type = str(resp.headers.get("Content-Type", "")).lower()

    path_low = parsed.path.lower()
    if path_low.endswith(".pdf") or "application/pdf" in content_type or raw_bytes[:5] == b"%PDF-":
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PDF URL fetching requires 'pypdf'. Install with: pip install pypdf"
            ) from exc
        reader = PdfReader(io.BytesIO(raw_bytes))
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages).strip()
    else:
        decoded = raw_bytes.decode("utf-8", errors="replace")
        head_low = decoded[:512].lstrip().lower()
        is_html = (
            path_low.endswith((".html", ".htm"))
            or "text/html" in content_type
            or head_low.startswith(("<!doctype html", "<html"))
        )
        text = _strip_html(decoded) if is_html else decoded.strip()

    return text, compute_text_sha256(text)


def _lookup_meta(mapping: Optional[Dict[str, str]], rec: CaseRecord) -> str:
    if not mapping:
        return ""
    for key in (rec.source_file, rec.case_id, rec.citation):
        if key and key in mapping:
            return str(mapping[key])
    return ""


def _validate_entry(entry: Dict[str, Any], source_desc: str) -> None:
    if not isinstance(entry, dict):
        raise ValueError(f"{source_desc}: calibration record must be a JSON object")
    if not entry.get("case_id") and not entry.get("citation"):
        raise ValueError(f"{source_desc}: calibration record requires 'case_id' or 'citation'")
    if "facts" in entry and not isinstance(entry["facts"], dict):
        raise ValueError(f"{source_desc}: 'facts' must be a JSON object")
    if "moves" in entry and not isinstance(entry["moves"], list):
        raise ValueError(f"{source_desc}: 'moves' must be a JSON list")
    if "sublemmas" in entry and not isinstance(entry["sublemmas"], dict):
        raise ValueError(f"{source_desc}: 'sublemmas' must be a JSON object")
    if not isinstance(entry.get("outcome", ""), str) or not entry.get("outcome", "").strip():
        raise ValueError(f"{source_desc}: 'outcome' must be a non-empty string")


def save_calibration_records(
    calibrations_dir: Path,
    pack: str,
    jurisdiction: str,
    records: List[CaseRecord],
    *,
    source_urls: Optional[Dict[str, str]] = None,
    hashes: Optional[Dict[str, str]] = None,
    extractor: str = "offline",
) -> Tuple[Path, int, int]:
    """Append deduplicated calibration records to `calibrations/<pack>/<jurisdiction>/records.jsonl`.

    Deduplicates against existing records (and within the incoming batch) by `text_sha256`
    or normalized `citation`. Returns `(jsonl_path, added_count, skipped_dupe_count)`.
    """
    pack_key = pack.strip().lower()
    jur_key = jurisdiction.strip().lower()
    if not pack_key or not jur_key:
        raise ValueError("Both 'pack' and 'jurisdiction' must be non-empty strings")

    target_path = Path(calibrations_dir) / pack_key / jur_key / "records.jsonl"
    target_path.parent.mkdir(parents=True, exist_ok=True)

    seen_hashes: Set[str] = set()
    seen_citations: Set[str] = set()

    if target_path.is_file():
        for lineno, raw_line in enumerate(target_path.read_text(encoding="utf-8").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            existing = json.loads(line)
            _validate_entry(existing, f"{target_path}:{lineno}")
            h = str(existing.get("text_sha256", "")).strip().lower()
            if h:
                seen_hashes.add(h)
            c = _normalize_citation(str(existing.get("citation", "")))
            if c:
                seen_citations.add(c)

    added = 0
    skipped = 0
    new_lines: List[str] = []

    for rec in records:
        text_hash = _lookup_meta(hashes, rec).strip().lower()
        source_url = _lookup_meta(source_urls, rec).strip()
        norm_cit = _normalize_citation(rec.citation)

        if (text_hash and text_hash in seen_hashes) or (norm_cit and norm_cit in seen_citations):
            skipped += 1
            continue

        entry = {
            "case_id": rec.case_id,
            "citation": rec.citation,
            "domain": rec.domain or pack_key,
            "jurisdiction": jur_key,
            "source_url": source_url,
            "text_sha256": text_hash,
            "extractor": extractor,
            "facts": dict(rec.facts),
            "moves": list(rec.moves),
            "sublemmas": dict(rec.sublemmas),
            "rule_category": rec.rule_category,
            "outcome": rec.outcome,
            "quote": rec.quote,
        }
        _validate_entry(entry, f"incoming:{rec.case_id}")
        new_lines.append(json.dumps(entry, ensure_ascii=False))
        if text_hash:
            seen_hashes.add(text_hash)
        if norm_cit:
            seen_citations.add(norm_cit)
        added += 1

    if new_lines:
        with target_path.open("a", encoding="utf-8") as fh:
            for ln in new_lines:
                fh.write(ln + "\n")
    elif not target_path.exists():
        target_path.write_text("", encoding="utf-8")

    return target_path, added, skipped


def load_calibrations(
    calibrations_dir: Path,
    pack: str,
    jurisdiction: Optional[str] = None,
) -> List[CaseRecord]:
    """Load, validate, and deduplicate all calibration records under `calibrations/<pack>/`.

    Optionally filters by `jurisdiction` (case-insensitive exact match against either the
    record's `jurisdiction` field or its parent directory name).
    """
    pack_key = pack.strip().lower()
    pack_dir = Path(calibrations_dir) / pack_key
    if not pack_dir.is_dir():
        return []

    jur_filter = jurisdiction.strip().lower() if jurisdiction else None

    files = sorted(
        p for p in pack_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".jsonl", ".json"}
    )

    records: List[CaseRecord] = []
    seen_hashes: Set[str] = set()
    seen_citations: Set[str] = set()

    for path in files:
        inferred_jur = path.parent.name.lower() if path.parent != pack_dir else ""
        if path.suffix.lower() == ".jsonl":
            raw_items: List[Tuple[str, Dict[str, Any]]] = []
            for lineno, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                line = raw_line.strip()
                if not line:
                    continue
                raw_items.append((f"{path}:{lineno}", json.loads(line)))
        else:
            parsed = json.loads(path.read_text(encoding="utf-8"))
            items = parsed if isinstance(parsed, list) else [parsed]
            raw_items = [(f"{path}[{idx}]", item) for idx, item in enumerate(items)]

        for src_desc, entry in raw_items:
            _validate_entry(entry, src_desc)
            rec_jur = str(entry.get("jurisdiction", "") or inferred_jur).strip().lower()
            if jur_filter and rec_jur != jur_filter:
                continue

            text_hash = str(entry.get("text_sha256", "")).strip().lower()
            citation = str(entry.get("citation") or entry.get("case_id", ""))
            norm_cit = _normalize_citation(citation)

            if (text_hash and text_hash in seen_hashes) or (norm_cit and norm_cit in seen_citations):
                continue

            if text_hash:
                seen_hashes.add(text_hash)
            if norm_cit:
                seen_citations.add(norm_cit)

            records.append(
                CaseRecord(
                    case_id=str(entry.get("case_id") or Path(citation).stem),
                    citation=citation,
                    domain=str(entry.get("domain") or pack_key),
                    facts=dict(entry.get("facts", {})),
                    moves=list(entry.get("moves", [])),
                    sublemmas=dict(entry.get("sublemmas", {})),
                    rule_category=str(entry.get("rule_category", "")),
                    outcome=str(entry.get("outcome", "")),
                    quote=str(entry.get("quote", "")),
                    source_file=str(entry.get("source_url") or path.name),
                )
            )

    return records
