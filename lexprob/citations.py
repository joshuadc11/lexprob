"""Offline citation-form checks for the doctrinal audit gate.

`audit` used to treat any non-empty `cite:` list as GROUNDED, so `cite: ["Hypothetical"]`
passed. This module parses each citation string and classifies it without network access:

* case citations must have a reporter cite, a court/year parenthetical, and a pin page;
* statutes, regulations, rules, constitutions, Restatements, the U.C.C., and session laws
  must name a section, article, amendment, or rule number;
* placeholders (``Hypothetical``, ``TBD``, ``Id.``, ...) and parentheticals jammed into a
  case name are rejected.

These are form checks only. They cannot tell whether a citation exists or supports the
proposition; that still needs resolution against a case-law database and human review.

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
        return {"severity": self.severity, "code": self.code, "cite": self.cite, "message": self.message}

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
        return self.kind not in {"placeholder", "unknown"} and not any(i.severity == "error" for i in self.issues)


_PLACEHOLDER_RE = re.compile(
    r"^\s*(?:hypothetical|tbd|todo|placeholder|citation needed|cite needed|none|n/?a|id\.?|ibid\.?"
    r"|supra\b.*|x+|\?+|\.\.\.|lorem ipsum.*)\s*$",
    re.IGNORECASE,
)

# vol reporter first-page[, pin] (court year) — the reporter is matched lazily so
# "593 So. 2d 500" splits as vol=593, reporter="So. 2d", page=500.
_CASE_LOC_RE = re.compile(
    r",\s*(?P<vol>\d{1,4})\s+(?P<reporter>[A-Za-z][A-Za-z0-9.&'\s]*?)\s+(?P<page>\d{1,5})"
    r"(?:,\s*(?P<pin>(?:n\.\s*\d+|\d{1,5}(?:\s*(?:-|–|&|,)\s*\d{1,5})*)(?:\s*(?:&\s*)?nn?\.\s*\d+(?:-\d+)?)?))?"
    r"\s*\((?P<court>[^()]*?)(?P<year>1[6-9]\d\d|20\d\d)\)"
)
_CASE_NAME_RE = re.compile(r"\sv\.\s|^In re\s|^Ex parte\s|^State ex rel\.", re.IGNORECASE)

_SECTION_NUM = r"§§?\s*\d"
_FORM_RULES: List[Tuple[str, re.Pattern]] = [
    ("constitution", re.compile(r"\bConst\.\s*(?:art\.|amend\.|pmbl\.)", re.IGNORECASE)),
    ("regulation", re.compile(r"\bC\.F\.R\.\s*" + _SECTION_NUM)),
    ("statute", re.compile(r"\bU\.S\.C\.(?:A\.)?\s*" + _SECTION_NUM)),
    ("ucc", re.compile(r"\bU\.C\.C\.\s*" + _SECTION_NUM)),
    ("restatement", re.compile(r"^Restatement\b.*" + _SECTION_NUM)),
    ("session_law", re.compile(r"\bch\.\s*\d{2,4}-\d+,\s*" + _SECTION_NUM, re.IGNORECASE)),
    ("rule", re.compile(r"\bR\.\s(?:[A-Z][A-Za-z]*\.\s)*\d")),
    ("statute", re.compile(r"(?:Stat\.|Code|Laws|Ann\.|Penal Code|Model Penal Code).*" + _SECTION_NUM)),
]


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", name.lower()).strip()


def check_citation(cite: str) -> CiteCheck:
    """Classify one citation string and attach any form issues."""
    raw = cite or ""
    text = raw.strip()
    if not text or _PLACEHOLDER_RE.match(text):
        return CiteCheck(raw, "placeholder", issues=[CiteIssue("error", "C003", raw, "placeholder or empty citation")])

    if _CASE_NAME_RE.search(text) and not text.startswith(("Restatement", "U.S. Const")):
        m = _CASE_LOC_RE.search(text)
        if m is None:
            return CiteCheck(
                raw,
                "case",
                issues=[CiteIssue("error", "C001", raw, "case citation lacks a 'vol Reporter page (court year)' location")],
            )
        name = text[: m.start()].strip()
        chk = CiteCheck(
            raw,
            "case",
            pinned=bool(m.group("pin")),
            case_name=name,
            location=(m.group("vol"), re.sub(r"\s+", " ", m.group("reporter").strip()), m.group("page")),
        )
        if "(" in name or ")" in name:
            chk.issues.append(CiteIssue("error", "C001", raw, "parenthetical inside the case name"))
        if not chk.pinned:
            chk.issues.append(CiteIssue("warning", "C002", raw, "case citation has no pin page"))
        return chk

    for kind, pat in _FORM_RULES:
        if pat.search(text):
            return CiteCheck(raw, kind, pinned=True)

    return CiteCheck(raw, "unknown", issues=[CiteIssue("warning", "C005", raw, "unrecognized citation form")])


def assess_declaration(cites: Iterable[str], ungrounded_flag: bool = False) -> Tuple[str, List[CiteCheck]]:
    """Return (status, checks) for one declaration's cite list.

    GROUNDED   at least one pinpointed primary authority and no error-level issue
    UNPINNED   valid authority exists but none of it is pinpointed
    UNGROUNDED no valid authority (missing, placeholder, malformed, or `ungrounded: true`)
    """
    checks = [check_citation(c) for c in cites]
    has_error = any(i.severity == "error" for c in checks for i in c.issues)
    valid = [c for c in checks if c.counts_as_authority]
    if ungrounded_flag or not valid:
        return UNGROUNDED, checks
    if has_error:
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
        # Compare on the name before any stray parenthetical so a garbled variant still collides.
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
