"""AST node definitions for the .lex probabilistic legal DSL."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class Span:
    line: int
    col: int

    def __str__(self) -> str:
        return f"line {self.line}, col {self.col}"


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------

class Expr:
    span: Span


@dataclass(frozen=True)
class LiteralExpr(Expr):
    value: Any  # bool, int, float, str
    span: Span


@dataclass(frozen=True)
class IdentExpr(Expr):
    name: str
    span: Span


@dataclass(frozen=True)
class UnaryExpr(Expr):
    op: str  # "not", "-"
    operand: Expr
    span: Span


@dataclass(frozen=True)
class BinaryExpr(Expr):
    op: str  # "and", "or", "==", "!=", "<", "<=", ">", ">=", "+", "-", "*", "/"
    left: Expr
    right: Expr
    span: Span


# ---------------------------------------------------------------------------
# Distributions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Distribution:
    kind: str  # "bernoulli", "beta", "normal", "uniform", "categorical", "const"
    params: Tuple[Any, ...]  # numeric params or tuple of (label, prob) pairs for categorical
    span: Span


# ---------------------------------------------------------------------------
# Top-level Declarations
# ---------------------------------------------------------------------------

def _infer_law_type_from_jurisdiction(jurisdiction: str) -> str:
    norm = jurisdiction.strip().lower()
    parts = [p for p in norm.split(".") if p]
    if len(parts) >= 3 and parts[0] == "us" and len(parts[1]) == 2 and parts[1].isalpha():
        return "state"
    return "federal"


@dataclass
class DomainDecl:
    name: str
    outcomes: List[str]
    default_outcome: Optional[str] = None
    description: str = ""
    jurisdiction: str = ""
    extends: Optional[str] = None
    law_type: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))

    def __post_init__(self) -> None:
        if not self.law_type:
            self.law_type = _infer_law_type_from_jurisdiction(self.jurisdiction)


@dataclass
class FactDecl:
    name: str
    var_type: str  # "bool", "float", "enum"
    prior: Distribution
    description: str = ""
    cites: List[str] = field(default_factory=list)
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class StateDecl:
    name: str
    var_type: str  # "bool", "float", "enum"
    initial: Any
    description: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class MoveDecl:
    name: str
    actor: str = "party"
    description: str = ""
    precondition: Optional[Expr] = None
    sets: Dict[str, Expr] = field(default_factory=dict)
    cites: List[str] = field(default_factory=list)
    jurisdiction: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class WeighTerm:
    weight: float
    expr: Expr
    span: Span


@dataclass
class WeighSpec:
    terms: List[WeighTerm]
    bias: float = 0.0
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class SublemmaDecl:
    name: str
    description: str = ""
    prob: Optional[float] = None
    weigh: Optional[WeighSpec] = None
    expr: Optional[Expr] = None
    n_cases: int = 10
    cites: List[str] = field(default_factory=list)
    ungrounded: bool = False
    jurisdiction: str = ""
    decider: str = ""
    quote: str = ""
    source_url: str = ""
    effective_from: str = ""
    effective_until: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class RuleDecl:
    name: str
    when: Expr
    overrides: List[str] = field(default_factory=list)
    priority: int = 0
    sets: Dict[str, Expr] = field(default_factory=dict)
    yields: Optional[str] = None
    else_yields: Optional[str] = None
    prob: Optional[float] = None  # direct probability for yields (when not using weigh)
    weigh: Optional[WeighSpec] = None
    n_cases: int = 10  # epistemic sample size for uncertainty estimation
    description: str = ""
    cites: List[str] = field(default_factory=list)
    ungrounded: bool = False
    jurisdiction: str = ""
    decider: str = ""
    quote: str = ""
    source_url: str = ""
    effective_from: str = ""
    effective_until: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class Observation:
    name: str
    value: Optional[Any] = None  # exact value (if deterministic observation)
    distribution: Optional[Distribution] = None  # uncertain observation
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class ScenarioDecl:
    name: str
    observations: List[Observation] = field(default_factory=list)
    moves: List[str] = field(default_factory=list)
    description: str = ""
    as_of: str = ""
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class CorrelateDecl:
    left: str
    right: str
    rho: float
    cites: List[str] = field(default_factory=list)
    span: Span = field(default_factory=lambda: Span(1, 1))


@dataclass
class Program:
    domain: Optional[DomainDecl] = None
    facts: List[FactDecl] = field(default_factory=list)
    states: List[StateDecl] = field(default_factory=list)
    moves: List[MoveDecl] = field(default_factory=list)
    rules: List[RuleDecl] = field(default_factory=list)
    scenarios: List[ScenarioDecl] = field(default_factory=list)
    sublemmas: List[SublemmaDecl] = field(default_factory=list)
    correlations: List[CorrelateDecl] = field(default_factory=list)

    def fact_map(self) -> Dict[str, FactDecl]:
        return {f.name: f for f in self.facts}

    def state_map(self) -> Dict[str, StateDecl]:
        return {s.name: s for s in self.states}

    def move_map(self) -> Dict[str, MoveDecl]:
        return {m.name: m for m in self.moves}

    def sublemma_map(self) -> Dict[str, SublemmaDecl]:
        return {sl.name: sl for sl in self.sublemmas}

    def rule_map(self) -> Dict[str, RuleDecl]:
        return {r.name: r for r in self.rules}

    def scenario_map(self) -> Dict[str, ScenarioDecl]:
        return {s.name: s for s in self.scenarios}
