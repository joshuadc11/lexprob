"""Static verifier (the 'Lean' layer) for .lex programs.

Checks:
1. Domain & outcome declarations (non-empty outcomes, valid default_outcome).
2. Duplicate symbol declarations across facts, states, moves, rules, scenarios.
3. Distribution & type soundness (e.g., bernoulli(p) with 0<=p<=1 for bool, beta(a>0,b>0) for float).
4. Expression identifier resolution & basic type safety.
5. Move state-mutation targets (must target declared states, not immutable facts).
6. Rule override cycle detection (topological soundness) & undefined override targets.
7. Unranked rule collision warnings (multiple yielding rules with same priority & no override relation).
8. Outcome reachability analysis (warns if declared outcomes are never yielded by any rule or default).
9. Citation audit (warns if a rule has no `cite` and is not explicitly marked `ungrounded: true`).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from lexprob.ast_nodes import (
    BinaryExpr,
    Distribution,
    Expr,
    IdentExpr,
    LiteralExpr,
    Program,
    Span,
    UnaryExpr,
)


@dataclass(frozen=True)
class Diagnostic:
    severity: str  # "error" or "warning"
    code: str
    message: str
    span: Span

    def __str__(self) -> str:
        return f"[{self.severity.upper()} {self.code}] {self.span}: {self.message}"


@dataclass
class VerificationResult:
    diagnostics: List[Diagnostic] = field(default_factory=list)

    @property
    def errors(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "warning"]

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _collect_idents(expr: Expr) -> List[Tuple[str, Span]]:
    if isinstance(expr, IdentExpr):
        return [(expr.name, expr.span)]
    if isinstance(expr, UnaryExpr):
        return _collect_idents(expr.operand)
    if isinstance(expr, BinaryExpr):
        return _collect_idents(expr.left) + _collect_idents(expr.right)
    return []


def _infer_expr_type(expr: Expr, env: Dict[str, str], diags: List[Diagnostic]) -> Optional[str]:
    if isinstance(expr, LiteralExpr):
        if isinstance(expr.value, bool):
            return "bool"
        if isinstance(expr.value, (int, float)):
            return "float"
        if isinstance(expr.value, str):
            return "enum"
        return None
    if isinstance(expr, IdentExpr):
        if expr.name not in env:
            diags.append(
                Diagnostic("error", "E010", f"Undefined identifier '{expr.name}'", expr.span)
            )
            return None
        return env[expr.name]
    if isinstance(expr, UnaryExpr):
        t = _infer_expr_type(expr.operand, env, diags)
        if expr.op == "not":
            if t is not None and t != "bool":
                diags.append(
                    Diagnostic("error", "E011", f"'not' expects bool, got {t}", expr.span)
                )
            return "bool"
        if expr.op == "-":
            if t is not None and t != "float":
                diags.append(
                    Diagnostic("error", "E011", f"Unary '-' expects float, got {t}", expr.span)
                )
            return "float"
    if isinstance(expr, BinaryExpr):
        lt = _infer_expr_type(expr.left, env, diags)
        rt = _infer_expr_type(expr.right, env, diags)
        if expr.op in ("and", "or"):
            if lt is not None and lt != "bool":
                diags.append(
                    Diagnostic("error", "E012", f"'{expr.op}' left operand must be bool, got {lt}", expr.span)
                )
            if rt is not None and rt != "bool":
                diags.append(
                    Diagnostic("error", "E012", f"'{expr.op}' right operand must be bool, got {rt}", expr.span)
                )
            return "bool"
        if expr.op in ("==", "!="):
            if lt is not None and rt is not None and lt != rt:
                diags.append(
                    Diagnostic("error", "E013", f"Cannot compare {lt} and {rt} with '{expr.op}'", expr.span)
                )
            return "bool"
        if expr.op in ("<", "<=", ">", ">="):
            if lt is not None and lt != "float":
                diags.append(
                    Diagnostic("error", "E014", f"'{expr.op}' expects float, got {lt}", expr.span)
                )
            if rt is not None and rt != "float":
                diags.append(
                    Diagnostic("error", "E014", f"'{expr.op}' expects float, got {rt}", expr.span)
                )
            return "bool"
        if expr.op in ("+", "-", "*", "/"):
            if lt is not None and lt not in ("float", "bool"):
                diags.append(
                    Diagnostic("error", "E015", f"Arithmetic '{expr.op}' expects numeric/bool, got {lt}", expr.span)
                )
            if rt is not None and rt not in ("float", "bool"):
                diags.append(
                    Diagnostic("error", "E015", f"Arithmetic '{expr.op}' expects numeric/bool, got {rt}", expr.span)
                )
            return "float"
    return None


def _check_distribution(dist: Distribution, expected_type: str, diags: List[Diagnostic]) -> None:
    k = dist.kind
    p = dist.params
    if k == "bernoulli":
        if expected_type != "bool":
            diags.append(Diagnostic("error", "E020", f"bernoulli() requires type bool, not {expected_type}", dist.span))
        if len(p) != 1 or not (0.0 <= p[0] <= 1.0):
            diags.append(Diagnostic("error", "E021", "bernoulli(p) requires 1 parameter with 0 <= p <= 1", dist.span))
    elif k == "beta":
        if expected_type != "float":
            diags.append(Diagnostic("error", "E020", f"beta() requires type float, not {expected_type}", dist.span))
        if len(p) != 2 or p[0] <= 0 or p[1] <= 0:
            diags.append(Diagnostic("error", "E021", "beta(a, b) requires 2 parameters with a > 0, b > 0", dist.span))
    elif k == "normal":
        if expected_type != "float":
            diags.append(Diagnostic("error", "E020", f"normal() requires type float, not {expected_type}", dist.span))
        if len(p) != 2 or p[1] <= 0:
            diags.append(Diagnostic("error", "E021", "normal(mu, sigma) requires sigma > 0", dist.span))
    elif k == "uniform":
        if expected_type != "float":
            diags.append(Diagnostic("error", "E020", f"uniform() requires type float, not {expected_type}", dist.span))
        if len(p) != 2 or p[0] >= p[1]:
            diags.append(Diagnostic("error", "E021", "uniform(low, high) requires low < high", dist.span))
    elif k == "categorical":
        if expected_type != "enum":
            diags.append(Diagnostic("error", "E020", f"categorical() requires type enum, not {expected_type}", dist.span))
        if not p:
            diags.append(Diagnostic("error", "E021", "categorical() requires at least one category", dist.span))
        else:
            total = sum(prob for _, prob in p)
            if any(prob < 0 for _, prob in p) or abs(total - 1.0) > 1e-3:
                diags.append(
                    Diagnostic("error", "E022", f"categorical() probabilities must be >= 0 and sum to 1 (got {total:.4f})", dist.span)
                )
    elif k == "const":
        if len(p) != 1:
            diags.append(Diagnostic("error", "E021", "const(v) requires exactly 1 value", dist.span))
    else:
        diags.append(Diagnostic("error", "E023", f"Unknown distribution '{k}'", dist.span))


def _parse_jurisdiction_level(path: str) -> Optional[Tuple[str, int]]:
    """Map a hierarchical jurisdiction path to (branch, rank) for vertical supremacy checks."""
    norm = path.strip().lower()
    if not norm:
        return None
    parts = [p for p in norm.split(".") if p]
    if len(parts) < 2 or parts[0] != "us":
        return None
    if parts[1] == "const":
        return ("universal_const", 100)
    if parts[1] == "supreme":
        return ("us.supreme", 90)
    if parts[1] == "fed":
        if len(parts) < 3:
            return None
        court = parts[2]
        if court in ("stat", "statute", "usc"):
            return ("us.fed", 70)
        if court.startswith("cir") or court in ("app", "appeals", "appellate"):
            return ("us.fed", 50)
        if court in ("dist", "district", "trial", "bankr"):
            return ("us.fed", 30)
        return None
    # State hierarchy: us.<state>.const | stat | supreme | app/dca | trial
    if len(parts) >= 3:
        state = parts[1]
        court = parts[2]
        if court == "const":
            return (f"us.{state}", 80)
        if court in ("stat", "statute"):
            return (f"us.{state}", 70)
        if court == "supreme":
            return (f"us.{state}", 50)
        if court in ("app", "dca", "appeals", "appellate"):
            return (f"us.{state}", 30)
        if court in ("trial", "superior", "circuit", "county", "district"):
            return (f"us.{state}", 10)
    return None


def _is_strictly_lower_jurisdiction(lower: str, higher: str, law_type: str = "federal") -> bool:
    """Return True iff `lower` is strictly below `higher` in the same vertical judicial hierarchy."""
    lo = _parse_jurisdiction_level(lower)
    hi = _parse_jurisdiction_level(higher)
    if lo is None or hi is None:
        return False
    branch_lo, rank_lo = lo
    branch_hi, rank_hi = hi
    if branch_lo == branch_hi:
        return rank_lo < rank_hi
    if branch_hi == "universal_const":
        return True
    if branch_hi == "us.supreme":
        if branch_lo == "us.fed":
            return True
        if branch_lo.startswith("us."):
            return law_type.strip().lower() != "state"
    return False


def _extract_conjuncts(expr: Expr) -> List[Expr]:
    if isinstance(expr, BinaryExpr) and expr.op == "and":
        return _extract_conjuncts(expr.left) + _extract_conjuncts(expr.right)
    return [expr]


def _are_syntactically_contradictory(e1: Expr, e2: Expr) -> bool:
    """Return True if e1 and e2 contain directly contradictory top-level conjuncts."""
    def _atoms(expr: Expr):
        pos: Set[str] = set()
        neg: Set[str] = set()
        eqs: Dict[str, Set[object]] = {}
        neqs: Dict[str, Set[object]] = {}
        has_false = False
        for c in _extract_conjuncts(expr):
            if isinstance(c, LiteralExpr) and c.value is False:
                has_false = True
            elif isinstance(c, IdentExpr):
                pos.add(c.name)
            elif isinstance(c, UnaryExpr) and c.op == "not" and isinstance(c.operand, IdentExpr):
                neg.add(c.operand.name)
            elif isinstance(c, BinaryExpr) and c.op in ("==", "!="):
                if isinstance(c.left, IdentExpr) and isinstance(c.right, LiteralExpr):
                    target = eqs if c.op == "==" else neqs
                    target.setdefault(c.left.name, set()).add(c.right.value)
                elif isinstance(c.right, IdentExpr) and isinstance(c.left, LiteralExpr):
                    target = eqs if c.op == "==" else neqs
                    target.setdefault(c.right.name, set()).add(c.left.value)
        return pos, neg, eqs, neqs, has_false

    pos1, neg1, eqs1, neqs1, f1 = _atoms(e1)
    pos2, neg2, eqs2, neqs2, f2 = _atoms(e2)
    if f1 or f2:
        return True
    if (pos1 & neg2) or (pos2 & neg1):
        return True
    for name, vals1 in eqs1.items():
        if name in eqs2 and vals1.isdisjoint(eqs2[name]):
            return True
        if name in neqs2 and vals1 <= neqs2[name]:
            return True
    for name, vals2 in eqs2.items():
        if name in neqs1 and vals2 <= neqs1[name]:
            return True
    return False


def _is_valid_iso_date(value: str) -> bool:
    if len(value) != 10 or value[4] != "-" or value[7] != "-":
        return False
    try:
        datetime.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _check_effective_dates(
    kind: str, name: str, effective_from: str, effective_until: str, span: Span, diags: List[Diagnostic]
) -> None:
    from_ok = True
    until_ok = True
    if effective_from and not _is_valid_iso_date(effective_from):
        from_ok = False
        diags.append(
            Diagnostic("error", "E064", f"{kind} '{name}' has invalid effective_from date '{effective_from}' (expected YYYY-MM-DD)", span)
        )
    if effective_until and not _is_valid_iso_date(effective_until):
        until_ok = False
        diags.append(
            Diagnostic("error", "E064", f"{kind} '{name}' has invalid effective_until date '{effective_until}' (expected YYYY-MM-DD)", span)
        )
    if effective_from and effective_until and from_ok and until_ok and effective_from > effective_until:
        diags.append(
            Diagnostic(
                "error",
                "E064",
                f"{kind} '{name}' effective_from '{effective_from}' is after effective_until '{effective_until}'",
                span,
            )
        )


def verify_program(program: Program) -> VerificationResult:
    diags: List[Diagnostic] = []

    # 1. Domain validation
    outcomes: Set[str] = set()
    if program.domain is None:
        diags.append(Diagnostic("error", "E001", "Missing required 'domain' declaration", Span(1, 1)))
    else:
        if not program.domain.outcomes:
            diags.append(Diagnostic("error", "E002", "Domain must declare at least one outcome", program.domain.span))
        seen_out: Set[str] = set()
        for out in program.domain.outcomes:
            if out in seen_out:
                diags.append(Diagnostic("error", "E003", f"Duplicate outcome '{out}'", program.domain.span))
            seen_out.add(out)
        outcomes = seen_out
        if program.domain.default_outcome and program.domain.default_outcome not in outcomes:
            diags.append(
                Diagnostic(
                    "error",
                    "E004",
                    f"default_outcome '{program.domain.default_outcome}' is not in declared outcomes",
                    program.domain.span,
                )
            )

    # 2. Symbol table & duplicate checks
    env: Dict[str, str] = {}
    fact_names: Set[str] = set()
    state_names: Set[str] = set()

    for f in program.facts:
        if f.name in env:
            diags.append(Diagnostic("error", "E005", f"Duplicate declaration '{f.name}'", f.span))
        env[f.name] = f.var_type
        fact_names.add(f.name)
        _check_distribution(f.prior, f.var_type, diags)

    for s in program.states:
        if s.name in env:
            diags.append(Diagnostic("error", "E005", f"Duplicate declaration '{s.name}'", s.span))
        env[s.name] = s.var_type
        state_names.add(s.name)
        # Initial type check
        if s.var_type == "bool" and not isinstance(s.initial, bool):
            diags.append(Diagnostic("error", "E006", f"State '{s.name}' expects bool initial value", s.span))
        elif s.var_type == "float" and (isinstance(s.initial, bool) or not isinstance(s.initial, (int, float))):
            diags.append(Diagnostic("error", "E006", f"State '{s.name}' expects float initial value", s.span))
        elif s.var_type == "enum" and not isinstance(s.initial, str):
            diags.append(Diagnostic("error", "E006", f"State '{s.name}' expects string enum initial value", s.span))

    move_names: Set[str] = set()
    sublemma_names_set: Set[str] = {sl.name for sl in program.sublemmas}
    for m in program.moves:
        if m.name in move_names:
            diags.append(Diagnostic("error", "E005", f"Duplicate move '{m.name}'", m.span))
        move_names.add(m.name)
        if m.precondition is not None:
            pt = _infer_expr_type(m.precondition, env, diags)
            if pt is not None and pt != "bool":
                diags.append(Diagnostic("error", "E016", f"Move '{m.name}' precondition must be bool", m.span))
        for target, expr in m.sets.items():
            if target in fact_names:
                diags.append(
                    Diagnostic("error", "E030", f"Move '{m.name}' cannot mutate exogenous fact '{target}'; declare it as 'state'", m.span)
                )
            elif target in sublemma_names_set:
                diags.append(
                    Diagnostic("error", "E030", f"Move '{m.name}' cannot mutate sublemma '{target}'; declare it as 'state'", m.span)
                )
            elif target not in state_names:
                diags.append(Diagnostic("error", "E031", f"Move '{m.name}' sets undeclared state '{target}'", m.span))
            et = _infer_expr_type(expr, env, diags)
            if target in env and et is not None and et != env[target]:
                diags.append(
                    Diagnostic("error", "E032", f"Move '{m.name}' assigns {et} to state '{target}' ({env[target]})", m.span)
                )

    # 2b. Sublemma validation (declaration order: can reference facts, states, and earlier sublemmas)
    for sl in program.sublemmas:
        if sl.name in env:
            diags.append(Diagnostic("error", "E005", f"Duplicate declaration '{sl.name}'", sl.span))

        mode_count = sum(x is not None for x in (sl.prob, sl.weigh, sl.expr))
        if mode_count != 1:
            diags.append(
                Diagnostic(
                    "error",
                    "E060",
                    f"Sublemma '{sl.name}' must specify exactly one of 'prob', 'weigh', or 'expr'",
                    sl.span,
                )
            )

        if sl.prob is not None and not (0.0 <= sl.prob <= 1.0):
            diags.append(Diagnostic("error", "E042", f"Sublemma '{sl.name}' prob must be in [0, 1]", sl.span))

        if sl.n_cases < 0:
            diags.append(Diagnostic("error", "E043", f"Sublemma '{sl.name}' n_cases must be >= 0", sl.span))

        _check_effective_dates("Sublemma", sl.name, sl.effective_from, sl.effective_until, sl.span, diags)

        if sl.weigh is not None:
            for term in sl.weigh.terms:
                tt = _infer_expr_type(term.expr, env, diags)
                if tt is not None and tt not in ("float", "bool"):
                    diags.append(
                        Diagnostic("error", "E044", f"Weigh term in sublemma '{sl.name}' must be float or bool, got {tt}", term.span)
                    )

        if sl.expr is not None:
            et = _infer_expr_type(sl.expr, env, diags)
            if et is not None and et != "bool":
                diags.append(
                    Diagnostic("error", "E061", f"Sublemma '{sl.name}' 'expr' must be bool, got {et}", sl.span)
                )

        if not sl.cites and not sl.ungrounded:
            diags.append(
                Diagnostic(
                    "warning",
                    "W001",
                    f"Sublemma '{sl.name}' has no legal citation (add 'cite: ...' or mark 'ungrounded: true')",
                    sl.span,
                )
            )

        env[sl.name] = "bool"

    # 2c. Correlation validation
    for corr in program.correlations:
        if corr.left not in sublemma_names_set:
            diags.append(
                Diagnostic("error", "E062", f"Correlate references undeclared sublemma '{corr.left}'", corr.span)
            )
        if corr.right not in sublemma_names_set:
            diags.append(
                Diagnostic("error", "E062", f"Correlate references undeclared sublemma '{corr.right}'", corr.span)
            )
        if corr.left == corr.right:
            diags.append(
                Diagnostic("error", "E062", f"Cannot correlate sublemma '{corr.left}' with itself", corr.span)
            )
        if not (-0.99 <= corr.rho <= 0.99):
            diags.append(
                Diagnostic("error", "E063", f"Correlation rho must be in [-0.99, 0.99], got {corr.rho}", corr.span)
            )

    # 3. Rule checks
    rule_map = {}
    for r in program.rules:
        if r.name in rule_map:
            diags.append(Diagnostic("error", "E005", f"Duplicate rule '{r.name}'", r.span))
        rule_map[r.name] = r

    yielded_outcomes: Set[str] = set()
    if program.domain and program.domain.default_outcome:
        yielded_outcomes.add(program.domain.default_outcome)

    for r in program.rules:
        wt = _infer_expr_type(r.when, env, diags)
        if wt is not None and wt != "bool":
            diags.append(Diagnostic("error", "E040", f"Rule '{r.name}' 'when' condition must be bool", r.span))

        for target, expr in r.sets.items():
            if target in fact_names:
                diags.append(
                    Diagnostic("error", "E030", f"Rule '{r.name}' cannot mutate exogenous fact '{target}'", r.span)
                )
            elif target in sublemma_names_set:
                diags.append(
                    Diagnostic("error", "E030", f"Rule '{r.name}' cannot mutate sublemma '{target}'", r.span)
                )
            elif target not in state_names:
                diags.append(Diagnostic("error", "E031", f"Rule '{r.name}' sets undeclared state '{target}'", r.span))
            et = _infer_expr_type(expr, env, diags)
            if target in env and et is not None and et != env[target]:
                diags.append(
                    Diagnostic("error", "E032", f"Rule '{r.name}' assigns {et} to state '{target}' ({env[target]})", r.span)
                )

        if r.yields is not None:
            if outcomes and r.yields not in outcomes:
                diags.append(Diagnostic("error", "E041", f"Rule '{r.name}' yields undeclared outcome '{r.yields}'", r.span))
            else:
                yielded_outcomes.add(r.yields)

        if r.else_yields is not None:
            if outcomes and r.else_yields not in outcomes:
                diags.append(
                    Diagnostic("error", "E041", f"Rule '{r.name}' else-yields undeclared outcome '{r.else_yields}'", r.span)
                )
            else:
                yielded_outcomes.add(r.else_yields)

        if r.prob is not None and not (0.0 <= r.prob <= 1.0):
            diags.append(Diagnostic("error", "E042", f"Rule '{r.name}' prob must be in [0, 1]", r.span))

        if r.n_cases < 0:
            diags.append(Diagnostic("error", "E043", f"Rule '{r.name}' n_cases must be >= 0", r.span))

        _check_effective_dates("Rule", r.name, r.effective_from, r.effective_until, r.span, diags)

        if r.weigh is not None:
            for term in r.weigh.terms:
                tt = _infer_expr_type(term.expr, env, diags)
                if tt is not None and tt not in ("float", "bool"):
                    diags.append(
                        Diagnostic("error", "E044", f"Weigh term in rule '{r.name}' must be float or bool, got {tt}", term.span)
                    )

        domain_jur = program.domain.jurisdiction if program.domain else ""
        domain_law_type = program.domain.law_type if program.domain else "federal"
        r_jur = r.jurisdiction or domain_jur
        for ov in r.overrides:
            if ov not in rule_map:
                diags.append(Diagnostic("error", "E045", f"Rule '{r.name}' overrides undefined rule '{ov}'", r.span))
            else:
                ov_jur = rule_map[ov].jurisdiction or domain_jur
                if _is_strictly_lower_jurisdiction(r_jur, ov_jur, law_type=domain_law_type):
                    diags.append(
                        Diagnostic(
                            "error",
                            "E047",
                            f"Lower-court rule '{r.name}' ({r_jur}) cannot override binding higher-court authority '{ov}' ({ov_jur})",
                            r.span,
                        )
                    )

        # Citation audit
        if not r.cites and not r.ungrounded:
            diags.append(
                Diagnostic(
                    "warning",
                    "W001",
                    f"Rule '{r.name}' has no legal citation (add 'cite: ...' or mark 'ungrounded: true')",
                    r.span,
                )
            )

    # 4. Override cycle detection (DFS 3-color)
    color: Dict[str, int] = {name: 0 for name in rule_map}  # 0=unvisited, 1=visiting, 2=done

    def dfs(u: str, path: List[str]) -> None:
        color[u] = 1
        for v in rule_map[u].overrides:
            if v not in rule_map:
                continue
            if color[v] == 1:
                cycle = " -> ".join(path[path.index(v):] + [v])
                diags.append(
                    Diagnostic("error", "E046", f"Circular rule override detected: {cycle}", rule_map[u].span)
                )
            elif color[v] == 0:
                dfs(v, path + [v])
        color[u] = 2

    for name in rule_map:
        if color[name] == 0:
            dfs(name, [name])

    # 4b. Unranked rule-collision warnings (W004)
    overrides_reach: Dict[str, Set[str]] = {}
    for name in rule_map:
        visited: Set[str] = set()
        stack = [ov for ov in rule_map[name].overrides if ov in rule_map]
        while stack:
            cur = stack.pop()
            if cur not in visited:
                visited.add(cur)
                stack.extend(ov for ov in rule_map[cur].overrides if ov in rule_map and ov not in visited)
        overrides_reach[name] = visited

    yielding_rules = [r for r in program.rules if r.yields is not None]
    for i in range(len(yielding_rules)):
        r1 = yielding_rules[i]
        for j in range(i + 1, len(yielding_rules)):
            r2 = yielding_rules[j]
            if r1.priority != r2.priority:
                continue
            if r2.name in overrides_reach.get(r1.name, set()) or r1.name in overrides_reach.get(r2.name, set()):
                continue
            if _are_syntactically_contradictory(r1.when, r2.when):
                continue
            diags.append(
                Diagnostic(
                    "warning",
                    "W004",
                    f"Unranked rule collision: rules '{r1.name}' and '{r2.name}' share priority {r1.priority} with no overrides relation",
                    r2.span,
                )
            )

    # 5. Outcome reachability check
    for out in sorted(outcomes):
        if out not in yielded_outcomes:
            diags.append(
                Diagnostic(
                    "warning",
                    "W002",
                    f"Declared outcome '{out}' is unreachable (not yielded by any rule or default_outcome)",
                    program.domain.span if program.domain else Span(1, 1),
                )
            )

    # 6. Scenario validation
    seen_scenarios: Set[str] = set()
    for sc in program.scenarios:
        if sc.name in seen_scenarios:
            diags.append(Diagnostic("warning", "W003", f"Duplicate scenario name '{sc.name}'", sc.span))
        seen_scenarios.add(sc.name)
        if sc.as_of and not _is_valid_iso_date(sc.as_of):
            diags.append(
                Diagnostic("error", "E064", f"Scenario '{sc.name}' has invalid as_of date '{sc.as_of}' (expected YYYY-MM-DD)", sc.span)
            )
        for obs in sc.observations:
            if obs.name not in env:
                diags.append(Diagnostic("error", "E050", f"Scenario '{sc.name}' observes undeclared '{obs.name}'", obs.span))
            elif obs.distribution is not None:
                _check_distribution(obs.distribution, env[obs.name], diags)
            elif obs.value is not None:
                expected_t = env[obs.name]
                if expected_t == "bool" and not isinstance(obs.value, bool):
                    diags.append(Diagnostic("error", "E052", f"Scenario '{sc.name}' observation for '{obs.name}' expects bool", obs.span))
                elif expected_t == "float" and (isinstance(obs.value, bool) or not isinstance(obs.value, (int, float))):
                    diags.append(Diagnostic("error", "E052", f"Scenario '{sc.name}' observation for '{obs.name}' expects float", obs.span))
                elif expected_t == "enum" and not isinstance(obs.value, str):
                    diags.append(Diagnostic("error", "E052", f"Scenario '{sc.name}' observation for '{obs.name}' expects enum string", obs.span))
        for mv in sc.moves:
            if mv not in move_names:
                diags.append(Diagnostic("error", "E051", f"Scenario '{sc.name}' references undefined move '{mv}'", sc.span))

    return VerificationResult(diagnostics=diags)
