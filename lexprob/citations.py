"""Offline citation-form checks for the doctrinal audit gate (canonical validator).

Validates primary legal authorities without network access (optionally enriching with
`eyecite` when installed, with a strict offline Bluebook validator always available):

* case citations must have a reporter cite, a court/year parenthetical, and a pin page;
* statutes, regulations, rules, constitutions, Restatements, the U.C.C., and session laws
  must name a section, article, amendment, or rule number;
* placeholders (``Hypothetical``, ``TBD``, ``Id.``, ...) and parentheticals jammed into a
  case name are rejected.

Issue codes
-----------
C001 (error)    malformed citation (unparseable case cite, parenthetical inside a case name)
C002 (warning)  case citation without a pin page
C003 (error)    placeholder or empty citation
C004 (warning)  same case name cited to different reporter locations in one module
C005 (warning)  unrecognized citation form (not counted as primary authority)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set, Tuple

GROUNDED = "GROUNDED"
UNPINNED = "UNPINNED"
UNGROUNDED = "UNGROUNDED"


@dataclass(frozen=True)
class CiteIssue:
    severity: str  # "error" | "warning"
    code: str
    cite: str
    message: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "cite": self.cite,
            "message": self.message,
        }

    def __str__(self) -> str:
        return f"[{self.severity.upper()} {self.code}] {self.message}: {self.cite!r}"


@dataclass
class CiteCheck:
    cite: str
    kind: str  # case | constitution | statute | regulation | rule | restatement | ucc | session_law | placeholder | unknown
    pinned: bool = False
    case_name: str = ""
    location: Optional[Tuple[str, str, str]] = None  # (volume, reporter, first page)
    issues: List[CiteIssue] = field(default_factory=list)

    @property
    def counts_as_authority(self) -> bool:
        return self.kind not in {"placeholder", "unknown"} and not any(
            i.severity == "error" for i in self.issues
        )


_PLACEHOLDER_RE = re.compile(
    r"^\s*(?:hypothetical|tbd|todo|placeholder|citation needed|cite needed|none|n/?a|id\.?|ibid\.?"
    r"|supra\b.*|x+|\?+|\.\.\.|lorem ipsum.*)\s*$",
    re.IGNORECASE,
)

# vol reporter first-page[, pin | at pin] (court year)
_CASE_LOC_RE = re.compile(
    r",\s*(?P<vol>\d{1,4})\s+(?P<reporter>[A-Za-z][A-Za-z0-9.&'\s]*?)\s+(?P<page>\d{1,5})"
    r"(?:(?:,\s*|\s+at\s+)(?P<pin>(?:n\.\s*\d+|\d{1,5}(?:\s*(?:-|–|&|,)\s*\d{1,5})*)(?:\s*(?:&\s*)?nn?\.\s*\d+(?:[-–]\d+)?)?))?"
    r"\s*\((?P<court>[^()]*?)(?P<year>1[6-9]\d\d|20\d\d)\)"
)
_CASE_AT_ONLY_RE = re.compile(
    r",\s*(?P<vol>\d{1,4})\s+(?P<reporter>[A-Za-z][A-Za-z0-9.&'\s]*?)\s+at\s+(?P<pin>\d{1,5}(?:[-–]\d{1,5})?)"
    r"(?:\s*\((?P<court>[^()]*?)(?P<year>1[6-9]\d\d|20\d\d)\))?"
)
_CASE_NAME_RE = re.compile(
    r"\sv\.\s|^In re\s|^Ex parte\s|^State ex rel\.|^Matter of\s", re.IGNORECASE
)

_SECTION_NUM = r"(?:§§?\s*\d|tit\.\s*\d+.*§§?\s*\d)"
_FORM_RULES: List[Tuple[str, re.Pattern]] = [
    ("constitution", re.compile(r"\bConst\.\s*(?:art\.|amend\.|pmbl\.)", re.IGNORECASE)),
    ("regulation", re.compile(r"\bC\.F\.R\.\s*" + _SECTION_NUM)),
    ("statute", re.compile(r"\bU\.S\.C\.(?:A\.)?\s*" + _SECTION_NUM)),
    ("ucc", re.compile(r"\bU\.C\.C\.\s*" + _SECTION_NUM)),
    ("restatement", re.compile(r"^Restatement\b.*" + _SECTION_NUM)),
    ("session_law", re.compile(r"\bch\.\s*\d{2,4}-\d+,\s*" + _SECTION_NUM, re.IGNORECASE)),
    ("rule", re.compile(r"\b(?:R\.|Rule)\s*(?:[A-Z][A-Za-z]*\.\s*)*\d")),
    (
        "statute",
        re.compile(r"(?:Stat\.|Code|Laws|Ann\.|Penal Code|Model Penal Code).*" + _SECTION_NUM),
    ),
]


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", name.lower()).strip()


def _try_eyecite_case(text: str) -> Optional[CiteCheck]:
    """Optional eyecite enrichment when eyecite is installed in the environment."""
    try:
        from eyecite import get_citations  # type: ignore
        from eyecite.models import FullCaseCitation  # type: ignore
    except ImportError:
        return None
    found = [c for c in get_citations(text) if isinstance(c, FullCaseCitation)]
    if not found:
        return None
    c = found[0]
    pin = getattr(c.metadata, "pin_cite", None)
    vol = str(getattr(c.groups, "get", lambda k, d="": d)("volume", "")) if hasattr(c, "groups") else ""
    rep = str(getattr(c.groups, "get", lambda k, d="": d)("reporter", "")) if hasattr(c, "groups") else ""
    page = str(getattr(c.groups, "get", lambda k, d="": d)("page", "")) if hasattr(c, "groups") else ""
    chk = CiteCheck(
        cite=text,
        kind="case",
        pinned=bool(pin),
        case_name=text.split(",")[0].strip(),
        location=(vol, rep, page) if (vol and rep and page) else None,
    )
    if not chk.pinned:
        chk.issues.append(CiteIssue("warning", "C002", text, "case citation has no pin page"))
    return chk


def check_citation(cite: str) -> CiteCheck:
    """Classify one citation string and attach any form issues."""
    raw = cite or ""
    text = raw.strip()
    if not text or _PLACEHOLDER_RE.match(text):
        return CiteCheck(
            raw,
            "placeholder",
            issues=[CiteIssue("error", "C003", raw, "placeholder or empty citation")],
        )

    if _CASE_NAME_RE.search(text) and not text.startswith(("Restatement", "U.S. Const")):
        m = _CASE_LOC_RE.search(text)
        if m is not None:
            name = text[: m.start()].strip()
            chk = CiteCheck(
                raw,
                "case",
                pinned=bool(m.group("pin")),
                case_name=name,
                location=(
                    m.group("vol"),
                    re.sub(r"\s+", " ", m.group("reporter").strip()),
                    m.group("page"),
                ),
            )
            if "(" in name or ")" in name:
                chk.issues.append(CiteIssue("error", "C001", raw, "parenthetical inside the case name"))
            if not chk.pinned:
                chk.issues.append(CiteIssue("warning", "C002", raw, "case citation has no pin page"))
            return chk

        m_at = _CASE_AT_ONLY_RE.search(text)
        if m_at is not None:
            name = text[: m_at.start()].strip()
            chk = CiteCheck(
                raw,
                "case",
                pinned=True,
                case_name=name,
                location=(
                    m_at.group("vol"),
                    re.sub(r"\s+", " ", m_at.group("reporter").strip()),
                    m_at.group("pin"),
                ),
            )
            if "(" in name or ")" in name:
                chk.issues.append(CiteIssue("error", "C001", raw, "parenthetical inside the case name"))
            return chk

        eye = _try_eyecite_case(text)
        if eye is not None:
            return eye

        return CiteCheck(
            raw,
            "case",
            issues=[
                CiteIssue(
                    "error",
                    "C001",
                    raw,
                    "case citation lacks a 'vol Reporter page (court year)' location",
                )
            ],
        )

    for kind, pat in _FORM_RULES:
        if pat.search(text):
            return CiteCheck(raw, kind, pinned=True)

    return CiteCheck(
        raw,
        "unknown",
        issues=[CiteIssue("warning", "C005", raw, "unrecognized citation form")],
    )


def is_valid_primary_citation(cite: str) -> bool:
    """Return True if `cite` is a valid pinpointed primary legal authority."""
    chk = check_citation(cite)
    return chk.counts_as_authority and chk.pinned


def assess_declaration(
    cites: Iterable[str], ungrounded_flag: bool = False
) -> Tuple[str, List[CiteCheck]]:
    """Return (status, checks) for one declaration's cite list.

    GROUNDED   at least one pinpointed primary authority and no error-level issue
    UNPINNED   valid authority exists but none of it is pinpointed
    UNGROUNDED no valid authority (missing, placeholder, malformed, or `ungrounded: true`)
    """
    checks = [check_citation(c) for c in cites]
    has_placeholder = any(i.code == "C003" for c in checks for i in c.issues)
    valid = [c for c in checks if c.counts_as_authority]
    if ungrounded_flag or not valid or has_placeholder:
        return UNGROUNDED, checks
    if not any(c.pinned for c in valid):
        return UNPINNED, checks
    return GROUNDED, checks


def consistency_issues(checks: Iterable[CiteCheck]) -> List[CiteIssue]:
    """Flag the same case name cited to different reporter locations within one module."""
    by_name: Dict[str, Set[Tuple[str, str, str]]] = {}
    example: Dict[Tuple[str, Tuple[str, str, str]], str] = {}
    for c in checks:
        if c.kind != "case" or c.location is None or not c.case_name:
            continue
        key = _normalize_name(c.case_name.split("(")[0])
        by_name.setdefault(key, set()).add(c.location)
        example.setdefault((key, c.location), c.cite)
    issues: List[CiteIssue] = []
    for key, locs in sorted(by_name.items()):
        if len(locs) > 1:
            variants = sorted(example[(key, loc)] for loc in locs)
            for v in variants:
                issues.append(
                    CiteIssue(
                        "warning",
                        "C004",
                        v,
                        f"same case cited to {len(locs)} different reporter locations in this module",
                    )
                )
    return issues
