"""Static verifier (the 'Lean' layer) for .lex programs.

Checks:
1. Domain & outcome declarations (non-empty outcomes, valid default_outcome).
2. Duplicate symbol declarations across facts, states, moves, rules, scenarios.
3. Distribution & type soundness (e.g., bernoulli(p) with 0<=p<=1 for bool, beta(a>0,b>0) for float).
4. Expression identifier resolution & basic type safety.
5. Move state-mutation targets (must target declared states, not immutable facts).
6. Rule override cycle detection (topological soundness) & undefined override targets.
7. Unranked rule collision warnings (W004: two yielding rules with equal priority, different outcomes,
   no override path either way, and conditions that can hold together).
8. Outcome reachability analysis (warns if declared outcomes are never yielded by any rule or default).
9. Citation audit (warns if a rule has no `cite` and is not explicitly marked `ungrounded: true`).
"""

from __future__ import annotations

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
        return ("universal", 100)
    if parts[1] == "supreme":
        return ("universal", 90)
    if parts[1] == "fed":
        if len(parts) < 3:
            return None
        court = parts[2]
        if court.startswith("cir") or court in ("app", "appeals", "appellate"):
            return ("us.fed", 50)
        if court in ("dist", "district", "trial", "bankr"):
            return ("us.fed", 30)
        return None
    # State court hierarchy: us.<state>.supreme | app/dca | trial
    if len(parts) >= 3:
        state = parts[1]
        court = parts[2]
        if court == "supreme":
            return (f"us.{state}", 50)
        if court in ("app", "dca", "appeals", "appellate"):
            return (f"us.{state}", 30)
        if court in ("trial", "superior", "circuit", "county", "district"):
            return (f"us.{state}", 10)
    return None


def _is_strictly_lower_jurisdiction(lower: str, higher: str) -> bool:
    """Return True iff `lower` is strictly below `higher` in the same vertical judicial hierarchy."""
    lo = _parse_jurisdiction_level(lower)
    hi = _parse_jurisdiction_level(higher)
    if lo is None or hi is None:
        return False
    branch_lo, rank_lo = lo
    branch_hi, rank_hi = hi
    if branch_lo == branch_hi:
        return rank_lo < rank_hi
    if branch_hi == "universal" and branch_lo != "universal":
        return True
    return False



# ---------------------------------------------------------------------------
# Unranked rule collision analysis (W004)
# ---------------------------------------------------------------------------

_COLLISION_EXHAUSTIVE_LIMIT = 16
_COLLISION_SAMPLES = 4096


def _expr_key(expr: Expr) -> str:
    """Canonical text for an expression, used to key non-boolean atoms like `x > 0.5`."""
    if isinstance(expr, LiteralExpr):
        return repr(expr.value)
    if isinstance(expr, IdentExpr):
        return expr.name
    if isinstance(expr, UnaryExpr):
        return f"({expr.op} {_expr_key(expr.operand)})"
    if isinstance(expr, BinaryExpr):
        return f"({_expr_key(expr.left)} {expr.op} {_expr_key(expr.right)})"
    return "?"


class _BoolAbstraction:
    """Propositional abstraction of rule conditions.

    Derived `expr:` sublemmas are inlined so rules gated on, e.g., `negligence_established`
    share atoms with rules gated on its conjuncts. Bool facts, states, and leaf sublemmas
    are free atoms; every comparison or arithmetic subterm is an opaque free atom. Opaque
    atoms over-approximate (x > 0.5 and x < 0.3 are treated as independent), so the check
    can warn on a pair that is in fact disjoint, but it never misses a propositional overlap
    when it enumerates exhaustively.
    """

    def __init__(self, derived: Dict[str, Expr]) -> None:
        self.derived = derived

    def atoms(self, expr: Expr, out: Set[str], stack: Tuple[str, ...] = ()) -> None:
        if isinstance(expr, LiteralExpr):
            return
        if isinstance(expr, IdentExpr):
            if expr.name in self.derived and expr.name not in stack:
                self.atoms(self.derived[expr.name], out, stack + (expr.name,))
            else:
                out.add(expr.name)
            return
        if isinstance(expr, UnaryExpr) and expr.op == "not":
            self.atoms(expr.operand, out, stack)
            return
        if isinstance(expr, BinaryExpr) and expr.op in ("and", "or"):
            self.atoms(expr.left, out, stack)
            self.atoms(expr.right, out, stack)
            return
        out.add(_expr_key(expr))

    def eval(self, expr: Expr, asg: Dict[str, bool], stack: Tuple[str, ...] = ()) -> bool:
        if isinstance(expr, LiteralExpr):
            return bool(expr.value)
        if isinstance(expr, IdentExpr):
            if expr.name in self.derived and expr.name not in stack:
                return self.eval(self.derived[expr.name], asg, stack + (expr.name,))
            return asg.get(expr.name, False)
        if isinstance(expr, UnaryExpr) and expr.op == "not":
            return not self.eval(expr.operand, asg, stack)
        if isinstance(expr, BinaryExpr) and expr.op == "and":
            return self.eval(expr.left, asg, stack) and self.eval(expr.right, asg, stack)
        if isinstance(expr, BinaryExpr) and expr.op == "or":
            return self.eval(expr.left, asg, stack) or self.eval(expr.right, asg, stack)
        return asg.get(_expr_key(expr), False)

    def witness(self, a: Expr, b: Expr, seed: int = 0) -> Optional[Dict[str, bool]]:
        """Return an assignment making both `a` and `b` true, or None if none was found."""
        names: Set[str] = set()
        self.atoms(a, names)
        self.atoms(b, names)
        order = sorted(names)
        if len(order) <= _COLLISION_EXHAUSTIVE_LIMIT:
            for bits in range(1 << len(order)):
                asg = {n: bool((bits >> i) & 1) for i, n in enumerate(order)}
                if self.eval(a, asg) and self.eval(b, asg):
                    return asg
            return None
        import random as _random

        rng = _random.Random(seed)
        for _ in range(_COLLISION_SAMPLES):
            asg = {n: rng.random() < 0.5 for n in order}
            if self.eval(a, asg) and self.eval(b, asg):
                return asg
        return None


def _rule_collisions(program: Program, rule_map: Dict[str, "object"]) -> List[Diagnostic]:
    """W004: two yielding rules can fire together, yield different outcomes, and are unranked."""
    derived = {sl.name: sl.expr for sl in program.sublemmas if sl.expr is not None}
    absn = _BoolAbstraction(derived)

    reach: Dict[str, Set[str]] = {}

    def reachable(u: str) -> Set[str]:
        if u in reach:
            return reach[u]
        reach[u] = set()
        acc: Set[str] = set()
        for v in rule_map[u].overrides:  # type: ignore[attr-defined]
            if v in rule_map:
                acc.add(v)
                acc |= reachable(v)
        reach[u] = acc
        return acc

    yielding = [r for r in program.rules if r.yields is not None]
    diags: List[Diagnostic] = []
    for i, r1 in enumerate(yielding):
        out1 = {r1.yields, r1.else_yields} - {None}
        for r2 in yielding[i + 1 :]:
            if r1.priority != r2.priority:
                continue
            if r2.name in reachable(r1.name) or r1.name in reachable(r2.name):
                continue
            out2 = {r2.yields, r2.else_yields} - {None}
            if out1 == out2 and len(out1) == 1:
                continue
            w = absn.witness(r1.when, r2.when)
            if w is None:
                continue
            shown = ", ".join(f"{k}={'true' if v else 'false'}" for k, v in sorted(w.items())[:6])
            if len(w) > 6:
                shown += ", ..."
            diags.append(
                Diagnostic(
                    "warning",
                    "W004",
                    f"Rules '{r1.name}' ({'/'.join(sorted(out1))}) and '{r2.name}' ({'/'.join(sorted(out2))}) "
                    f"can both fire (e.g. {shown}) but neither overrides the other; declaration order "
                    f"silently decides. Add an 'overrides' relation, a priority, or disjoint conditions.",
                    r2.span,
                )
            )
    return diags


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

        if sl.n_cases < 1:
            diags.append(Diagnostic("error", "E043", f"Sublemma '{sl.name}' n_cases must be >= 1", sl.span))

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

        if r.n_cases < 1:
            diags.append(Diagnostic("error", "E043", f"Rule '{r.name}' n_cases must be >= 1", r.span))

        if r.weigh is not None:
            for term in r.weigh.terms:
                tt = _infer_expr_type(term.expr, env, diags)
                if tt is not None and tt not in ("float", "bool"):
                    diags.append(
                        Diagnostic("error", "E044", f"Weigh term in rule '{r.name}' must be float or bool, got {tt}", term.span)
                    )

        domain_jur = program.domain.jurisdiction if program.domain else ""
        r_jur = r.jurisdiction or domain_jur
        for ov in r.overrides:
            if ov not in rule_map:
                diags.append(Diagnostic("error", "E045", f"Rule '{r.name}' overrides undefined rule '{ov}'", r.span))
            else:
                ov_jur = rule_map[ov].jurisdiction or domain_jur
                if _is_strictly_lower_jurisdiction(r_jur, ov_jur):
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

    # 4b. Unranked rule collisions (only meaningful once the override graph is acyclic)
    if not any(d.code == "E046" for d in diags):
        diags.extend(_rule_collisions(program, rule_map))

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
