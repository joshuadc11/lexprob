"""Adversarial challenge rounds storage (challenges/<domain_slug>.jsonl)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

VALID_CHALLENGE_KINDS = {
    "contrary_authority",
    "missed_exception",
    "bad_pinpoint",
    "empirical_bias",
}
VALID_CHALLENGE_STATUSES = {
    "open",
    "resolved_upheld",
    "resolved_dismissed",
}


@dataclass
class Challenge:
    challenge_id: str
    target_file: str
    target_symbol: str
    kind: str
    cite: str
    summary: str
    challenger: str = "anonymous"
    status: str = "open"
    created_at: str = ""

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


def _slugify(name: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-")
    while "--" in out:
        out = out.replace("--", "-")
    return out or "domain"


def _make_challenge_id(target_file: str, target_symbol: str, kind: str, cite: str, summary: str) -> str:
    payload = f"{target_file}|{target_symbol}|{kind}|{cite}|{summary}".encode("utf-8")
    return "ch-" + hashlib.sha256(payload).hexdigest()[:10]


def record_challenge(
    challenges_dir: Path,
    domain_slug: str,
    *,
    target_file: str,
    target_symbol: str,
    kind: str,
    cite: str,
    summary: str,
    challenger: str = "anonymous",
) -> Challenge:
    """Append a new open adversarial challenge to `challenges/<domain_slug>.jsonl`."""
    if kind not in VALID_CHALLENGE_KINDS:
        raise ValueError(f"Invalid challenge kind {kind!r}; expected one of {sorted(VALID_CHALLENGE_KINDS)}")
    slug = _slugify(domain_slug)
    challenges_dir.mkdir(parents=True, exist_ok=True)
    path = challenges_dir / f"{slug}.jsonl"
    ch = Challenge(
        challenge_id=_make_challenge_id(target_file, target_symbol, kind, cite, summary),
        target_file=target_file,
        target_symbol=target_symbol,
        kind=kind,
        cite=cite,
        summary=summary,
        challenger=challenger or "anonymous",
        status="open",
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ch.to_dict(), ensure_ascii=False) + "\n")
    return ch


def load_challenges(
    challenges_dir: Path,
    domain_slug: Optional[str] = None,
    status: Optional[str] = None,
) -> List[Challenge]:
    """Load challenges from `challenges/<domain_slug>.jsonl` (or all `.jsonl` files)."""
    if not challenges_dir.exists():
        return []
    files = (
        [challenges_dir / f"{_slugify(domain_slug)}.jsonl"]
        if domain_slug
        else sorted(challenges_dir.glob("*.jsonl"))
    )
    out: List[Challenge] = []
    for path in files:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            ch = Challenge(
                challenge_id=str(data.get("challenge_id", "")),
                target_file=str(data.get("target_file", "")),
                target_symbol=str(data.get("target_symbol", "")),
                kind=str(data.get("kind", "contrary_authority")),
                cite=str(data.get("cite", "")),
                summary=str(data.get("summary", "")),
                challenger=str(data.get("challenger", "anonymous")),
                status=str(data.get("status", "open")),
                created_at=str(data.get("created_at", "")),
            )
            if status is None or ch.status == status:
                out.append(ch)
    return out


def resolve_challenge(
    challenges_dir: Path,
    domain_slug: str,
    challenge_id: str,
    resolution: str,
) -> Challenge:
    """Update a challenge's status to `resolved_upheld` or `resolved_dismissed`."""
    if resolution not in {"resolved_upheld", "resolved_dismissed"}:
        raise ValueError(f"Invalid resolution {resolution!r}")
    path = challenges_dir / f"{_slugify(domain_slug)}.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"No challenge file at {path}")
    items = load_challenges(challenges_dir, domain_slug=domain_slug)
    updated: Optional[Challenge] = None
    for ch in items:
        if ch.challenge_id == challenge_id:
            ch.status = resolution
            updated = ch
    if updated is None:
        raise KeyError(f"Challenge {challenge_id!r} not found in {path}")
    with path.open("w", encoding="utf-8") as fh:
        for ch in items:
            fh.write(json.dumps(ch.to_dict(), ensure_ascii=False) + "\n")
    return updated
