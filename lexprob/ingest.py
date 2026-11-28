"""Document-to-DSL ingestion pipeline with domain packs, opinion filtering, and pluggable extractors."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple, Union

from lexprob.domains import get_domain_pack
from lexprob.domains.base import CaseRecord, DomainPack, _fit_beta_prior, fit_logistic_weights

SUPPORTED_DOC_EXTENSIONS = {".md", ".txt", ".pdf", ".json"}


class DocumentExtractor(Protocol):
    def extract(self, text: str, source_name: str) -> CaseRecord:
        ...


# ---------------------------------------------------------------------------
# Document Loader (.txt, .md, .pdf, .json)
# ---------------------------------------------------------------------------

def load_document_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PDF ingestion requires 'pypdf'. Install with: pip install pypdf"
            ) from exc
        reader = PdfReader(str(path))
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    return path.read_text(encoding="utf-8", errors="replace")


def _parse_kv_header(text: str) -> Dict[str, str]:
    """Extract optional structured metadata lines like 'Citation: ...' from opinion headers."""
    meta: Dict[str, str] = {}
    for line in text.splitlines()[:25]:
        m = re.match(r"^\s*([A-Za-z_ ]{2,28}):\s*(.+?)\s*$", line)
        if m:
            meta[m.group(1).strip().lower().replace(" ", "_")] = m.group(2).strip()
    return meta


# ---------------------------------------------------------------------------
# Strict Judicial-Opinion Corpus Filter (Excludes Party & SG Briefs)
# ---------------------------------------------------------------------------

_BRIEF_FILENAME_RE = re.compile(
    r"(?:^|[/\\._-])(?:pet|resp|br|mer)(?:[/\\._-]|$)"
    r"|(?:brief|sg_briefs|osg__briefs|__0responses__|__2pet__|__3mer__|amicus)",
    re.IGNORECASE,
)

_NON_OPINION_DOC_RE = re.compile(
    r"(?:^|[/\\])(?:readme|manifest|instrument_[^/\\]*)\.(?:md|txt|csv)$",
    re.IGNORECASE,
)

_BRIEF_HEADER_PATTERNS = [
    re.compile(r"IN\s+THE\s+SUPREME\s+COURT[\s\S]{0,600}BRIEF\s+FOR", re.IGNORECASE),
    re.compile(r"ON\s+PETITION\s+FOR\s+A\s+WRIT\s+OF\s+CERTIORARI", re.IGNORECASE),
    re.compile(r"PETITION\s+FOR\s+A\s+WRIT\s+OF\s+CERTIORARI", re.IGNORECASE),
    re.compile(
        r"(?:^|\n)\s*(?:REPLY\s+|SUPPLEMENTAL\s+|OPENING\s+)?BRIEF\s+FOR\s+(?:THE\s+)?"
        r"(?:UNITED\s+STATES|PETITIONER|RESPONDENT|APPELLANT|APPELLEE|AMICUS)",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*OPINIONS?\s+BELOW\b", re.IGNORECASE | re.MULTILINE),
    re.compile(
        r"^\s*JURISDICTION\b[\s\S]{0,450}(?:petition\s+for\s+a\s+writ\s+of\s+certiorari|"
        r"jurisdiction\s+of\s+this\s+court\s+is\s+invoked)",
        re.IGNORECASE | re.MULTILINE,
    ),
]

_BRIEF_FOOTER_RE = re.compile(
    r"Respectfully\s+submitted[\s\S]{0,600}(?:Solicitor\s+General|Counsel\s+for|"
    r"Attorney(?:s)?\s+for|Department\s+of\s+Justice)",
    re.IGNORECASE,
)


def _filename_looks_like_brief(filename: str) -> bool:
    if not filename:
        return False
    if _NON_OPINION_DOC_RE.search(filename):
        return True
    if _BRIEF_FILENAME_RE.search(filename):
        return True
    return False


def is_judicial_opinion(text: str, filename: str = "") -> bool:
    """Return True if the document is a judicial opinion and False for party/SG briefs.

    Excludes party briefs, Solicitor General filings, certiorari petitions, and
    corpus metadata files based on filename conventions and canonical brief
    headers/footers while preserving federal/state judicial opinions.
    """
    if _filename_looks_like_brief(filename):
        return False

    head = text[:2500]
    for pat in _BRIEF_HEADER_PATTERNS:
        if pat.search(head):
            return False

    tail = text[-2000:] if len(text) > 2000 else text
    if _BRIEF_FOOTER_RE.search(tail):
        return False

    return True


def filter_opinion_files(corpus_dir: Path, opinions_only: bool = False) -> List[Path]:
    """Discover supported corpus files, optionally filtering strictly to judicial opinions."""
    top_level = sorted(
        p
        for p in corpus_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_DOC_EXTENSIONS
    )
    # If the top level only has non-opinion docs (e.g. README.md) alongside subdirs,
    # walk recursively so nested corpora like bench_prose_corpus work seamlessly.
    has_subdirs = any(p.is_dir() for p in corpus_dir.iterdir())
    if has_subdirs and (not top_level or all(_NON_OPINION_DOC_RE.search(p.name) for p in top_level)):
        candidates = sorted(
            p
            for p in corpus_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in SUPPORTED_DOC_EXTENSIONS
        )
    else:
        candidates = top_level

    if not opinions_only:
        return candidates

    kept: List[Path] = []
    for path in candidates:
        rel_name = str(path.relative_to(corpus_dir))
        if _filename_looks_like_brief(rel_name):
            continue
        if path.suffix.lower() == ".json":
            kept.append(path)
            continue
        text = load_document_text(path)
        if is_judicial_opinion(text, rel_name):
            kept.append(path)
    return kept


# ---------------------------------------------------------------------------
# Offline Domain-Pack Extractor (Zero API Keys Required)
# ---------------------------------------------------------------------------

class OfflineDomainExtractor:
    """Deterministic offline extractor delegating to a registered DomainPack."""

    def __init__(self, pack: Union[str, DomainPack] = "appellate"):
        self.pack: DomainPack = get_domain_pack(pack) if isinstance(pack, str) else pack

    def extract(self, text: str, source_name: str) -> CaseRecord:
        return self.pack.extract_offline(text, source_name)


class OfflineAppellateExtractor(OfflineDomainExtractor):
    """Backward-compatible offline extractor for the Appellate Review domain pack."""

    def __init__(self):
        super().__init__(pack="appellate")


# ---------------------------------------------------------------------------
# Pluggable LLM Extractor (Gemini Interactions / OpenAI via stdlib urllib)
# ---------------------------------------------------------------------------

class LLMExtractor:
    """Pluggable LLM extractor supporting Gemini (GEMINI_API_KEY) and OpenAI (OPENAI_API_KEY)."""

    def __init__(
        self,
        provider: str = "auto",
        model: Optional[str] = None,
        pack: Union[str, DomainPack] = "appellate",
    ):
        if provider == "auto":
            if os.environ.get("GEMINI_API_KEY"):
                provider = "gemini"
            elif os.environ.get("OPENAI_API_KEY"):
                provider = "openai"
            else:
                raise RuntimeError(
                    "No LLM API key found. Set GEMINI_API_KEY or OPENAI_API_KEY, or use --backend offline."
                )
        self.provider = provider
        self.model = model or ("gemini-4-hydrogen" if provider == "gemini" else "gpt-4o-mini")
        self.pack: DomainPack = get_domain_pack(pack) if isinstance(pack, str) else pack

    def _build_prompt(self, text: str) -> str:
        qs = self.pack.decision_questions()
        schema_lines = [f"  - {k} ({v.get('type')}): {v.get('instructions', '')}" for k, v in qs.items()]
        return (
            f"You are a legal formalization compiler for the {self.pack.title} domain.\n"
            f"Extract a single JSON object from the legal document below.\n"
            f"Valid outcomes: {self.pack.outcomes}\n"
            f"Fields to extract:\n" + "\n".join(schema_lines) + "\n\n"
            'Return ONLY valid JSON with keys: "citation", "facts", "moves", "sublemmas", '
            '"rule_category", "outcome", "quote".\n\nDOCUMENT:\n' + text[:18000]
        )

    def extract(self, text: str, source_name: str) -> CaseRecord:
        prompt = self._build_prompt(text)
        if self.provider == "gemini":
            raw = self._call_gemini(prompt)
        elif self.provider == "openai":
            raw = self._call_openai(prompt)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.S)
        data = json.loads(cleaned)
        return CaseRecord(
            case_id=Path(source_name).stem,
            citation=str(data.get("citation", source_name)),
            domain=self.pack.name,
            facts=dict(data.get("facts", {})),
            moves=list(data.get("moves", [])),
            sublemmas=dict(data.get("sublemmas", {})),
            rule_category=str(data.get("rule_category", "default")),
            outcome=str(data.get("outcome", self.pack.outcomes[-1])),
            quote=str(data.get("quote", "")),
            source_file=source_name,
        )

    def _call_gemini(self, prompt: str) -> str:
        api_key = os.environ["GEMINI_API_KEY"]
        url = "https://generativelanguage.googleapis.com/v1/interactions"
        payload = json.dumps(
            {
                "model": self.model,
                "input": prompt,
                "store": False,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "output_text" in body and body["output_text"]:
            return body["output_text"]
        for step in reversed(body.get("steps", [])):
            if step.get("type") == "model_output":
                texts = [p.get("text", "") for p in step.get("content", []) if p.get("type") == "text"]
                if texts:
                    return "".join(texts)
        raise RuntimeError(f"Unexpected Interactions API response: {list(body.keys())}")

    def _call_openai(self, prompt: str) -> str:
        api_key = os.environ["OPENAI_API_KEY"]
        url = "https://api.openai.com/v1/chat/completions"
        payload = json.dumps(
            {
                "model": self.model,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# Gemini Decisions API Extractor (Zero Output Tokens, Domain-Pack Generalizable)
# ---------------------------------------------------------------------------

class GeminiDecisionExtractor:
    """Zero-output-token extractor powered by Gemini Decisions API (gemini-decision-1).

    Delegates question construction and answer parsing to any registered DomainPack,
    with head+tail truncation (48,000 chars) and 429/503 exponential backoff.
    """

    def __init__(
        self,
        model: str = "gemini-decision-1",
        pack: Union[str, DomainPack] = "appellate",
    ):
        if not os.environ.get("GEMINI_API_KEY"):
            raise RuntimeError(
                "Gemini Decisions API requires GEMINI_API_KEY in the environment."
            )
        self.model = model
        self.pack: DomainPack = get_domain_pack(pack) if isinstance(pack, str) else pack

    @staticmethod
    def build_questions(pack: Union[str, DomainPack] = "appellate") -> Dict[str, Dict[str, Any]]:
        domain_pack = get_domain_pack(pack) if isinstance(pack, str) else pack
        return domain_pack.decision_questions()

    @staticmethod
    def parse_answers(
        answers: Dict[str, Any],
        source_name: str,
        citation: Optional[str] = None,
        pack: Union[str, DomainPack] = "appellate",
    ) -> CaseRecord:
        domain_pack = get_domain_pack(pack) if isinstance(pack, str) else pack
        return domain_pack.parse_decision_answers(answers, source_name, citation=citation)

    def extract(self, text: str, source_name: str) -> CaseRecord:
        questions = self.pack.decision_questions()
        meta = _parse_kv_header(text)
        citation = meta.get("citation") or meta.get("case")

        # Keep head + tail of very long opinions (procedural posture + holding) within ~12k tokens
        if len(text) > 48000:
            doc_input = text[:32000] + "\n\n[... middle excerpt omitted ...]\n\n" + text[-16000:]
        else:
            doc_input = text

        # Prefer official google-genai SDK (>=3.2) if installed; fallback to v1beta REST endpoint
        try:
            from google import genai  # type: ignore

            client = genai.Client(http_options={"api_version": "v1beta"})
            result = client.decisions.create(
                model=self.model,
                input=doc_input,
                questions=questions,
            )
            return self.pack.parse_decision_answers(result.answers, source_name, citation=citation)
        except ImportError:
            pass

        api_key = os.environ["GEMINI_API_KEY"]
        url = "https://generativelanguage.googleapis.com/v1beta/decisions"
        payload = json.dumps(
            {"model": self.model, "input": doc_input, "questions": questions}
        ).encode("utf-8")

        max_attempts = 6
        for attempt in range(max_attempts):
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                time.sleep(0.4)
                return self.pack.parse_decision_answers(
                    body.get("answers", {}), source_name, citation=citation
                )
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503, 504) and attempt < max_attempts - 1:
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    wait_s = float(retry_after) if retry_after else min(30.0, 2.0 * (2 ** attempt))
                    time.sleep(wait_s)
                    continue
                raise
        raise RuntimeError(f"Failed to evaluate {source_name} after {max_attempts} attempts")


# ---------------------------------------------------------------------------
# Corpus Ingestion & .lex Compilation
# ---------------------------------------------------------------------------

def compile_records_to_lex(
    records: List[CaseRecord],
    domain_name: Optional[str] = None,
    pack: Union[str, DomainPack] = "appellate",
) -> str:
    """Delegate empirical calibration & .lex emission to the selected DomainPack."""
    domain_pack = get_domain_pack(pack) if isinstance(pack, str) else pack
    return domain_pack.compile_lex(records, domain_name=domain_name)


def ingest_corpus(
    corpus_dir: Path,
    backend: str = "offline",
    domain_name: Optional[str] = None,
    pack: str = "appellate",
    opinions_only: bool = False,
) -> Tuple[List[CaseRecord], str]:
    """Ingest legal documents in `corpus_dir` using `pack` and compile a calibrated .lex program."""
    domain_pack = get_domain_pack(pack)

    extractor: DocumentExtractor
    if backend == "offline":
        extractor = OfflineDomainExtractor(pack=domain_pack)
    elif backend == "decision":
        extractor = GeminiDecisionExtractor(pack=domain_pack)
    elif backend == "auto":
        if os.environ.get("GEMINI_API_KEY"):
            extractor = GeminiDecisionExtractor(pack=domain_pack)
        else:
            extractor = LLMExtractor(provider="auto", pack=domain_pack)
    elif backend in ("gemini", "openai"):
        extractor = LLMExtractor(provider=backend, pack=domain_pack)
    else:
        raise ValueError(f"Unknown backend: {backend}")

    files = filter_opinion_files(corpus_dir, opinions_only=opinions_only)
    if not files:
        qualifier = "judicial opinion " if opinions_only else ""
        raise ValueError(
            f"No supported {qualifier}documents (.md, .txt, .pdf, .json) found in {corpus_dir}"
        )

    records: List[CaseRecord] = []
    for path in files:
        if path.suffix.lower() == ".json":
            raw = json.loads(path.read_text(encoding="utf-8"))
            items = raw if isinstance(raw, list) else [raw]
            for idx, item in enumerate(items):
                records.append(
                    CaseRecord(
                        case_id=item.get("case_id", f"{path.stem}_{idx}"),
                        citation=item.get("citation", path.stem),
                        domain=item.get("domain", domain_pack.name),
                        facts=item.get("facts", {}),
                        moves=item.get("moves", []),
                        sublemmas=item.get("sublemmas", {}),
                        rule_category=item.get("rule_category", "default"),
                        outcome=item.get("outcome", domain_pack.outcomes[-1]),
                        quote=item.get("quote", ""),
                        source_file=path.name,
                    )
                )
        else:
            text = load_document_text(path)
            records.append(extractor.extract(text, path.name))

    lex_source = domain_pack.compile_lex(records, domain_name=domain_name)
    return records, lex_source


__all__ = [
    "CaseRecord",
    "DocumentExtractor",
    "OfflineDomainExtractor",
    "OfflineAppellateExtractor",
    "LLMExtractor",
    "GeminiDecisionExtractor",
    "fit_logistic_weights",
    "_fit_beta_prior",
    "load_document_text",
    "is_judicial_opinion",
    "filter_opinion_files",
    "compile_records_to_lex",
    "ingest_corpus",
]
