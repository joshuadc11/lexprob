"""Base abstractions, shared data structures, and Bayesian calibration math for lexprob domain packs."""

from __future__ import annotations

import math
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class CaseRecord:
    """Structured case record extracted from a legal opinion for a specific domain pack."""

    case_id: str
    citation: str
    facts: Dict[str, Any] = field(default_factory=dict)
    moves: List[str] = field(default_factory=list)
    rule_category: str = ""
    outcome: str = ""
    domain: str = "appellate"
    sublemmas: Dict[str, bool] = field(default_factory=dict)
    prong_status: Dict[str, str] = field(default_factory=dict)  # "decided" | "left_open" | "not_reached"
    quote: str = ""
    source_file: str = ""


# ---------------------------------------------------------------------------
# Pure-Python Bayesian / MAP Calibration Helpers
# ---------------------------------------------------------------------------

def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def fit_logistic_weights(
    samples: List[Tuple[List[float], int]],
    prior_weights: List[float],
    prior_bias: float,
    l2_strength: float = 0.6,
    steps: int = 400,
    lr: float = 0.15,
) -> Tuple[List[float], float]:
    """MAP estimation of logistic regression weights with Gaussian prior centered at doctrinal prior.

    When `samples` is small, regularization pulls weights smoothly toward the doctrinal prior;
    as the corpus grows, empirical data dominates.
    """
    d = len(prior_weights)
    w = list(prior_weights)
    b = prior_bias
    if not samples:
        return [round(v, 3) for v in w], round(b, 3)

    for _ in range(steps):
        grad_w = [l2_strength * (w[j] - prior_weights[j]) for j in range(d)]
        grad_b = l2_strength * (b - prior_bias)
        for x, y in samples:
            z = b + sum(w[j] * x[j] for j in range(d))
            p = _sigmoid(z)
            diff = p - y
            for j in range(d):
                grad_w[j] += diff * x[j]
            grad_b += diff
        scale = lr / (len(samples) + 1.0)
        for j in range(d):
            w[j] -= scale * grad_w[j]
        b -= scale * grad_b

    return [round(v, 3) for v in w], round(b, 3)


def _fit_beta_prior(values: List[float], default_a: float = 2.0, default_b: float = 2.0) -> Tuple[float, float]:
    """Method-of-moments Beta(a, b) prior estimator clamped to numerically stable bounds."""
    if len(values) < 2:
        return default_a, default_b
    mean = sum(values) / len(values)
    mean = max(0.08, min(0.92, mean))
    var = sum((v - mean) ** 2 for v in values) / len(values)
    var = max(0.015, min(mean * (1.0 - mean) - 0.005, var))
    common = (mean * (1.0 - mean) / var) - 1.0
    a = max(1.0, min(12.0, mean * common))
    b = max(1.0, min(12.0, (1.0 - mean) * common))
    return round(a, 2), round(b, 2)


# ---------------------------------------------------------------------------
# Shared Text & Decisions API Parsing Helpers
# ---------------------------------------------------------------------------

def extract_quoted_line(text: str) -> str:
    """Extract a short verbatim quote or holding sentence from an opinion."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("> "):
            return stripped[2:].strip().strip('"')
    m = re.search(r'"([^"]{30,240})"', text)
    if m:
        return m.group(1)
    m = re.search(r"(?:Holding|Disposition|Held)[:\s]+([^\n.]{20,220}\.)", text, re.I)
    if m:
        return m.group(1).strip()
    return "Extracted from corpus opinion."


def parse_kv_header(text: str) -> Dict[str, str]:
    """Extract optional structured metadata lines like 'Citation: ...' from opinion headers."""
    meta: Dict[str, str] = {}
    for line in text.splitlines()[:25]:
        m = re.match(r"^\s*([A-Za-z_ ]{2,32}):\s*(.+?)\s*$", line)
        if m:
            meta[m.group(1).strip().lower().replace(" ", "_")] = m.group(2).strip()
    return meta


def score_from_patterns(
    text_low: str,
    meta: Dict[str, str],
    meta_key: str,
    high_pat: str,
    low_pat: str,
    default: float = 0.5,
) -> float:
    """Score a continuous [0, 1] factor from explicit metadata or qualitative text patterns."""
    if meta_key in meta:
        try:
            return max(0.0, min(1.0, float(meta[meta_key])))
        except ValueError:
            pass
    hi = bool(re.search(high_pat, text_low))
    lo = bool(re.search(low_pat, text_low))
    if hi and not lo:
        return 0.85
    if lo and not hi:
        return 0.20
    return default


def ans_get(obj: Any, attr: str, default: Any = None) -> Any:
    """Read an attribute from either a raw JSON dict or a google-genai SDK answer object."""
    if isinstance(obj, dict):
        return obj.get(attr, default)
    return getattr(obj, attr, default)


def ans_noul_bool(answers: Dict[str, Any], key: str, default: bool = False) -> bool:
    if key not in answers:
        return default
    ans = answers.get(key, {})
    prob = ans_get(ans, "noul", None)
    if prob is None:
        prob = ans_get(ans, "probability", 0.5)
    return float(prob) >= 0.5


def ans_score_norm(answers: Dict[str, Any], key: str, max_idx: float = 4.0, default: float = 0.5) -> float:
    if key not in answers:
        return round(default, 3)
    ans = answers.get(key, {})
    val = ans_get(ans, "score", None)
    if val is None:
        val = ans_get(ans, "expected_score", default * max_idx)
    try:
        num = float(val)
    except (TypeError, ValueError):
        num = default * max_idx
    return round(max(0.0, min(1.0, num / max_idx)), 3)


def ans_choice(answers: Dict[str, Any], key: str, default: str) -> str:
    ans = answers.get(key, {})
    val = ans_get(ans, "choice", None)
    return str(val) if val else default


# ---------------------------------------------------------------------------
# DomainPack Abstract Base Class
# ---------------------------------------------------------------------------

class DomainPack(ABC):
    """Plugin interface for formalizing and calibrating a legal domain into a .lex program."""

    name: str
    title: str
    description: str
    outcomes: List[str]
    default_domain_name: str = "LegalDomain"

    @abstractmethod
    def decision_questions(self) -> Dict[str, Dict[str, Any]]:
        """Return official Gemini Decisions API v1beta `questions` dict (`noul`, `score`, `choice`)."""

    @abstractmethod
    def parse_decision_answers(
        self,
        answers: Dict[str, Any],
        source_name: str,
        citation: Optional[str] = None,
    ) -> CaseRecord:
        """Convert Gemini Decisions API answers dict into a domain CaseRecord."""

    @abstractmethod
    def extract_offline(self, text: str, source_name: str) -> CaseRecord:
        """Deterministically extract a CaseRecord from opinion text without external APIs."""

    @abstractmethod
    def compile_lex(
        self,
        records: List[CaseRecord],
        domain_name: Optional[str] = None,
    ) -> str:
        """Fit empirical priors/weights from records and emit a statically verifiable .lex program."""

    def llm_extraction_prompt(self) -> str:
        """Optional JSON extraction prompt for generative LLM backends."""
        outcomes_str = ", ".join(self.outcomes)
        return (
            f"You are a legal formalization compiler for {self.title} ({self.name}). "
            "Extract a single JSON object from the legal document below with keys: "
            f"citation, facts (dict), moves (list), sublemmas (dict of bool), "
            f"rule_category (str), outcome (one of: {outcomes_str}), quote (str).\n\nDOCUMENT:\n"
        )
