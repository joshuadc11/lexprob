"""Probabilistic inference, stateful move-sequence evaluation, and sensitivity engine."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from lexprob.ast_nodes import (
    BinaryExpr,
    Distribution,
    Expr,
    IdentExpr,
    LiteralExpr,
    Program,
    RuleDecl,
    ScenarioDecl,
    SublemmaDecl,
    UnaryExpr,
)
from lexprob.verifier import verify_program


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _std_normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _is_active_as_of(effective_from: str, effective_until: str, as_of: Optional[str]) -> bool:
    if not as_of:
        return True
    if effective_from and effective_from > as_of:
        return False
    if effective_until and effective_until < as_of:
        return False
    return True


def _sample_dist(dist: Distribution, rng: random.Random) -> Any:
    k = dist.kind
    p = dist.params
    if k == "bernoulli":
        return rng.random() < float(p[0])
    if k == "beta":
        return rng.betavariate(float(p[0]), float(p[1]))
    if k == "normal":
        return rng.gauss(float(p[0]), float(p[1]))
    if k == "uniform":
        return rng.uniform(float(p[0]), float(p[1]))
    if k == "categorical":
        r = rng.random()
        cum = 0.0
        for label, prob in p:
            cum += float(prob)
            if r <= cum:
                return label
        return p[-1][0]
    if k == "const":
        return p[0]
    raise ValueError(f"Unsupported distribution: {k}")


def _eval_expr(expr: Expr, env: Dict[str, Any]) -> Any:
    if isinstance(expr, LiteralExpr):
        return expr.value
    if isinstance(expr, IdentExpr):
        return env[expr.name]
    if isinstance(expr, UnaryExpr):
        val = _eval_expr(expr.operand, env)
        if expr.op == "not":
            return not bool(val)
        if expr.op == "-":
            return -float(val)
        raise ValueError(f"Unknown unary op: {expr.op}")
    if isinstance(expr, BinaryExpr):
        if expr.op == "and":
            return bool(_eval_expr(expr.left, env)) and bool(_eval_expr(expr.right, env))
        if expr.op == "or":
            return bool(_eval_expr(expr.left, env)) or bool(_eval_expr(expr.right, env))
        lval = _eval_expr(expr.left, env)
        rval = _eval_expr(expr.right, env)
        if expr.op == "==":
            return lval == rval
        if expr.op == "!=":
            return lval != rval
        if expr.op == "<":
            return float(lval) < float(rval)
        if expr.op == "<=":
            return float(lval) <= float(rval)
        if expr.op == ">":
            return float(lval) > float(rval)
        if expr.op == ">=":
            return float(lval) >= float(rval)
        if expr.op == "+":
            return float(lval) + float(rval)
        if expr.op == "-":
            return float(lval) - float(rval)
        if expr.op == "*":
            return float(lval) * float(rval)
        if expr.op == "/":
            return float(lval) / float(rval)
    raise ValueError(f"Unsupported expression: {expr}")


def _topological_rules(rules: List[RuleDecl]) -> List[RuleDecl]:
    """Order rules so overriding rules always precede overridden rules, tie-breaking by priority desc."""
    rule_map = {r.name: r for r in rules}
    order_idx = {r.name: i for i, r in enumerate(rules)}
    indeg: Dict[str, int] = {r.name: 0 for r in rules}
    adj: Dict[str, List[str]] = defaultdict(list)

    for r in rules:
        for target in r.overrides:
            if target in rule_map:
                adj[r.name].append(target)
                indeg[target] += 1

    ready = [r.name for r in rules if indeg[r.name] == 0]
    ordered: List[RuleDecl] = []

    while ready:
        # Pick highest priority, then earliest declaration order
        ready.sort(key=lambda name: (-rule_map[name].priority, order_idx[name]))
        curr = ready.pop(0)
        ordered.append(rule_map[curr])
        for nxt in adj[curr]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)

    # Fallback if cycle existed (verifier catches cycles, but keep engine safe)
    if len(ordered) < len(rules):
        seen = {r.name for r in ordered}
        for r in rules:
            if r.name not in seen:
                ordered.append(r)
    return ordered


def _quantile(sorted_vals: List[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


# ---------------------------------------------------------------------------
# Result Data Structures
# ---------------------------------------------------------------------------

@dataclass
class MoveEvent:
    move: str
    condition: str
    applied: bool
    before: Dict[str, Any]
    after: Dict[str, Any]


@dataclass
class OutcomeStats:
    outcome: str
    mean: float
    ci_low: float   # 5th percentile (90% credible interval)
    ci_high: float  # 95th percentile (90% credible interval)


@dataclass
class MoveStepSnapshot:
    step_index: int
    move_name: Optional[str]  # None for baseline (step 0)
    actor: str
    applied_rate: float       # fraction of draws where precondition held
    distribution: Dict[str, float]


@dataclass
class ProvenanceEntry:
    outcome: str
    rule_name: str
    share_of_total: float
    share_of_outcome: float
    cites: List[str]
    jurisdiction: str = ""
    description: str = ""


@dataclass
class SublemmaStats:
    name: str
    pass_rate: float
    ci_low: float   # 5th percentile (90% credible interval)
    ci_high: float  # 95th percentile (90% credible interval)
    cites: List[str] = field(default_factory=list)
    jurisdiction: str = ""
    calibration_status: str = "calibrated"
    description: str = ""


@dataclass
class SensitivityItem:
    kind: str         # "fact", "sublemma", or "move"
    name: str
    description: str
    target_outcome: str
    delta: float      # signed change in P(target_outcome)
    low_prob: float
    high_prob: float


@dataclass
class EvaluationResult:
    domain_name: str
    scenario_name: str
    outcomes: List[OutcomeStats]
    trajectory: List[MoveStepSnapshot]
    provenance: List[ProvenanceEntry]
    sensitivity: List[SensitivityItem]
    target_outcome: str
    n_epistemic_draws: int
    n_aleatoric_draws: int
    moves_executed: List[str]
    observations_summary: Dict[str, str]
    sublemma_stats: List[SublemmaStats] = field(default_factory=list)
    event_trace: List[MoveEvent] = field(default_factory=list)
    scenario_description: str = ""
    as_of: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain_name": self.domain_name,
            "scenario_name": self.scenario_name,
            "scenario_description": self.scenario_description,
            "as_of": self.as_of,
            "target_outcome": self.target_outcome,
            "n_epistemic_draws": self.n_epistemic_draws,
            "n_aleatoric_draws": self.n_aleatoric_draws,
            "moves_executed": self.moves_executed,
            "event_trace": [asdict(event) for event in self.event_trace],
            "observations_summary": self.observations_summary,
            "outcomes": [
                {
                    "outcome": o.outcome,
                    "mean": round(o.mean, 4),
                    "ci_low": round(o.ci_low, 4),
                    "ci_high": round(o.ci_high, 4),
                }
                for o in self.outcomes
            ],
            "sublemma_stats": [
                {
                    "name": sl.name,
                    "pass_rate": round(sl.pass_rate, 4),
                    "ci_low": round(sl.ci_low, 4),
                    "ci_high": round(sl.ci_high, 4),
                    "cites": sl.cites,
                    "jurisdiction": sl.jurisdiction,
                    "calibration_status": sl.calibration_status,
                    "description": sl.description,
                }
                for sl in self.sublemma_stats
            ],
            "trajectory": [
                {
                    "step_index": t.step_index,
                    "move_name": t.move_name,
                    "actor": t.actor,
                    "applied_rate": round(t.applied_rate, 4),
                    "distribution": {k: round(v, 4) for k, v in t.distribution.items()},
                }
                for t in self.trajectory
            ],
            "provenance": [
                {
                    "outcome": p.outcome,
                    "rule_name": p.rule_name,
                    "description": p.description,
                    "share_of_total": round(p.share_of_total, 4),
                    "share_of_outcome": round(p.share_of_outcome, 4),
                    "cites": p.cites,
                    "jurisdiction": p.jurisdiction,
                }
                for p in self.provenance
            ],
            "sensitivity": [
                {
                    "kind": s.kind,
                    "name": s.name,
                    "description": s.description,
                    "target_outcome": s.target_outcome,
                    "delta": round(s.delta, 4),
                    "low_prob": round(s.low_prob, 4),
                    "high_prob": round(s.high_prob, 4),
                }
                for s in self.sensitivity
            ],
        }


# ---------------------------------------------------------------------------
# Core Simulation
# ---------------------------------------------------------------------------

def _sample_epistemic_params(
    rules: List[RuleDecl], rng: random.Random, include_epistemic: bool = True
) -> Dict[str, Dict[str, Any]]:
    """Sample rule-level epistemic parameters reflecting corpus size (n_cases)."""
    params: Dict[str, Dict[str, Any]] = {}
    for r in rules:
        entry: Dict[str, Any] = {}
        n = max(1, r.n_cases)
        if r.prob is not None:
            if include_epistemic:
                alpha = r.prob * n + 1.0
                beta = (1.0 - r.prob) * n + 1.0
                entry["prob"] = rng.betavariate(alpha, beta)
            else:
                entry["prob"] = r.prob
        if r.weigh is not None:
            sigma = (1.15 / math.sqrt(n + 1.0)) if include_epistemic else 0.0
            entry["weights"] = [
                t.weight + (rng.gauss(0.0, sigma) if sigma > 0 else 0.0)
                for t in r.weigh.terms
            ]
            entry["bias"] = r.weigh.bias + (rng.gauss(0.0, sigma) if sigma > 0 else 0.0)
        params[r.name] = entry
    return params


def _sample_sublemma_epistemic_params(
    sublemmas: List[SublemmaDecl], rng: random.Random, include_epistemic: bool = True
) -> Dict[str, Dict[str, Any]]:
    """Sample sublemma-level epistemic parameters reflecting corpus size (n_cases)."""
    params: Dict[str, Dict[str, Any]] = {}
    for sl in sublemmas:
        entry: Dict[str, Any] = {}
        n = max(1, sl.n_cases)
        if sl.prob is not None:
            if include_epistemic:
                alpha = sl.prob * n + 1.0
                beta = (1.0 - sl.prob) * n + 1.0
                entry["prob"] = rng.betavariate(alpha, beta)
            else:
                entry["prob"] = sl.prob
        if sl.weigh is not None:
            sigma = (1.15 / math.sqrt(n + 1.0)) if include_epistemic else 0.0
            entry["weights"] = [
                t.weight + (rng.gauss(0.0, sigma) if sigma > 0 else 0.0)
                for t in sl.weigh.terms
            ]
            entry["bias"] = sl.weigh.bias + (rng.gauss(0.0, sigma) if sigma > 0 else 0.0)
        params[sl.name] = entry
    return params


def condition_text(expr: Optional[Expr]) -> str:
    if expr is None:
        return "always"
    if isinstance(expr, IdentExpr):
        return expr.name
    if isinstance(expr, LiteralExpr):
        return repr(expr.value)
    if isinstance(expr, UnaryExpr):
        return f"{expr.op} {condition_text(expr.operand)}"
    if isinstance(expr, BinaryExpr):
        return f"({condition_text(expr.left)} {expr.op} {condition_text(expr.right)})"
    raise TypeError(f"Unknown expression {expr!r}")


def _run_single_draw(
    program: Program,
    ordered_rules: List[RuleDecl],
    obs_map: Dict[str, Any],
    moves: List[str],
    epistemic: Dict[str, Dict[str, Any]],
    sublemma_ep: Dict[str, Dict[str, Any]],
    rng: random.Random,
    trace: Optional[List[MoveEvent]] = None,
    as_of: Optional[str] = None,
) -> Tuple[str, str, List[bool], Dict[str, bool]]:
    """Run one aleatoric draw: sample facts, execute moves, evaluate sublemmas, evaluate rules."""
    env: Dict[str, Any] = {}

    # 1. Sample facts (respecting observations)
    for f in program.facts:
        if f.name in obs_map:
            obs = obs_map[f.name]
            if isinstance(obs, Distribution):
                env[f.name] = _sample_dist(obs, rng)
            else:
                env[f.name] = obs
        else:
            env[f.name] = _sample_dist(f.prior, rng)

    # 2. Initialize states
    for s in program.states:
        if s.name in obs_map:
            obs = obs_map[s.name]
            env[s.name] = _sample_dist(obs, rng) if isinstance(obs, Distribution) else obs
        else:
            env[s.name] = s.initial

    # 3. Execute ordered moves
    move_map = program.move_map()
    move_applied: List[bool] = []
    for mv_name in moves:
        mv = move_map[mv_name]
        if trace is not None:
            before = {s.name: env[s.name] for s in program.states}
        if mv.precondition is None or bool(_eval_expr(mv.precondition, env)):
            for target, expr in mv.sets.items():
                env[target] = _eval_expr(expr, env)
            move_applied.append(True)
        else:
            move_applied.append(False)
        if trace is not None:
            after = {s.name: env[s.name] for s in program.states}
            trace.append(MoveEvent(mv_name, condition_text(mv.precondition),
                                   move_applied[-1], before, after))

    # 3b. Evaluate sublemmas in declaration order (respecting scenario observations & Gaussian copula correlations)
    copula_u: Dict[str, float] = {}
    copula_z: Dict[str, float] = {}
    for corr in program.correlations:
        rho = corr.rho
        scale = math.sqrt(max(0.0, 1.0 - rho * rho))
        if corr.left not in copula_z and corr.right not in copula_z:
            z1 = rng.gauss(0.0, 1.0)
            eps = rng.gauss(0.0, 1.0)
            z2 = rho * z1 + scale * eps
            copula_z[corr.left] = z1
            copula_z[corr.right] = z2
            copula_u[corr.left] = _std_normal_cdf(z1)
            copula_u[corr.right] = _std_normal_cdf(z2)
        elif corr.left in copula_z and corr.right not in copula_z:
            eps = rng.gauss(0.0, 1.0)
            z2 = rho * copula_z[corr.left] + scale * eps
            copula_z[corr.right] = z2
            copula_u[corr.right] = _std_normal_cdf(z2)
        elif corr.right in copula_z and corr.left not in copula_z:
            eps = rng.gauss(0.0, 1.0)
            z1 = rho * copula_z[corr.right] + scale * eps
            copula_z[corr.left] = z1
            copula_u[corr.left] = _std_normal_cdf(z1)

    sublemma_vals: Dict[str, bool] = {}
    for sl in program.sublemmas:
        if not _is_active_as_of(sl.effective_from, sl.effective_until, as_of):
            val = False
        elif sl.name in obs_map:
            obs = obs_map[sl.name]
            val = bool(_sample_dist(obs, rng)) if isinstance(obs, Distribution) else bool(obs)
        elif sl.expr is not None:
            val = bool(_eval_expr(sl.expr, env))
        elif sl.weigh is not None:
            ep = sublemma_ep[sl.name]
            logit = ep["bias"]
            for w, term in zip(ep["weights"], sl.weigh.terms):
                tval = _eval_expr(term.expr, env)
                logit += w * (1.0 if tval is True else 0.0 if tval is False else float(tval))
            u = copula_u[sl.name] if sl.name in copula_u else rng.random()
            val = u < _sigmoid(logit)
        elif sl.prob is not None:
            u = copula_u[sl.name] if sl.name in copula_u else rng.random()
            val = u < sublemma_ep[sl.name]["prob"]
        else:
            val = False
        env[sl.name] = val
        sublemma_vals[sl.name] = val

    # 4. Evaluate rules in topological precedence order
    suppressed: set[str] = set()
    chosen_outcome: Optional[str] = None
    chosen_rule: str = "<default_outcome>"

    for r in ordered_rules:
        if not _is_active_as_of(r.effective_from, r.effective_until, as_of):
            continue
        if r.name in suppressed:
            continue
        if not bool(_eval_expr(r.when, env)):
            continue

        # Apply state mutations
        for target, expr in r.sets.items():
            env[target] = _eval_expr(expr, env)

        # Suppress overridden rules once this rule triggers
        for ov in r.overrides:
            suppressed.add(ov)

        if r.yields is not None and chosen_outcome is None:
            if r.weigh is not None:
                ep = epistemic[r.name]
                logit = ep["bias"]
                for w, term in zip(ep["weights"], r.weigh.terms):
                    val = _eval_expr(term.expr, env)
                    logit += w * (1.0 if val is True else 0.0 if val is False else float(val))
                p_yes = _sigmoid(logit)
                if rng.random() < p_yes:
                    chosen_outcome = r.yields
                    chosen_rule = r.name
                elif r.else_yields is not None:
                    chosen_outcome = r.else_yields
                    chosen_rule = f"{r.name} (else)"
            elif r.prob is not None:
                p_yes = epistemic[r.name]["prob"]
                if rng.random() < p_yes:
                    chosen_outcome = r.yields
                    chosen_rule = r.name
                elif r.else_yields is not None:
                    chosen_outcome = r.else_yields
                    chosen_rule = f"{r.name} (else)"
            else:
                chosen_outcome = r.yields
                chosen_rule = r.name

    if chosen_outcome is None:
        assert program.domain is not None
        chosen_outcome = program.domain.default_outcome or program.domain.outcomes[-1]

    return chosen_outcome, chosen_rule, move_applied, sublemma_vals


def _estimate_distribution(
    program: Program,
    ordered_rules: List[RuleDecl],
    obs_map: Dict[str, Any],
    moves: List[str],
    n_epistemic: int,
    n_aleatoric: int,
    rng: random.Random,
    track_provenance: bool = False,
    trace: Optional[List[MoveEvent]] = None,
    as_of: Optional[str] = None,
) -> Tuple[Dict[str, Tuple[float, float, float]], Counter, List[float], Dict[str, Tuple[float, float, float]]]:
    """Run hierarchical Monte Carlo and return outcome stats, provenance counts, move rates, and sublemma stats."""
    assert program.domain is not None
    outcomes = program.domain.outcomes
    per_outer: Dict[str, List[float]] = {o: [] for o in outcomes}
    per_outer_sl: Dict[str, List[float]] = {sl.name: [] for sl in program.sublemmas}
    prov_counts: Counter = Counter()
    move_hits = [0] * len(moves)
    total_draws = n_epistemic * n_aleatoric

    for _ in range(n_epistemic):
        ep = _sample_epistemic_params(ordered_rules, rng, include_epistemic=True)
        sl_ep = _sample_sublemma_epistemic_params(program.sublemmas, rng, include_epistemic=True)
        local_counts: Counter = Counter()
        local_sl_hits: Counter = Counter()
        for _ in range(n_aleatoric):
            out, rname, applied, sl_vals = _run_single_draw(
                program, ordered_rules, obs_map, moves, ep, sl_ep, rng, trace, as_of=as_of
            )
            trace = None  # Record just the first draw of the primary evaluation.
            local_counts[out] += 1
            for sl_name, sl_ok in sl_vals.items():
                if sl_ok:
                    local_sl_hits[sl_name] += 1
            if track_provenance:
                prov_counts[(out, rname)] += 1
            for idx, ok in enumerate(applied):
                if ok:
                    move_hits[idx] += 1
        for o in outcomes:
            per_outer[o].append(local_counts[o] / n_aleatoric)
        for sl in program.sublemmas:
            per_outer_sl[sl.name].append(local_sl_hits[sl.name] / n_aleatoric)

    summary: Dict[str, Tuple[float, float, float]] = {}
    for o in outcomes:
        vals = sorted(per_outer[o])
        mean = sum(vals) / len(vals)
        summary[o] = (mean, _quantile(vals, 0.05), _quantile(vals, 0.95))

    sublemma_summary: Dict[str, Tuple[float, float, float]] = {}
    for sl in program.sublemmas:
        vals = sorted(per_outer_sl[sl.name])
        mean = sum(vals) / len(vals)
        sublemma_summary[sl.name] = (mean, _quantile(vals, 0.05), _quantile(vals, 0.95))

    move_rates = [h / total_draws for h in move_hits] if total_draws > 0 else []
    return summary, prov_counts, move_rates, sublemma_summary


def evaluate_scenario(
    program: Program,
    scenario: Optional[ScenarioDecl] = None,
    *,
    observations: Optional[Dict[str, Any]] = None,
    moves: Optional[List[str]] = None,
    as_of: Optional[str] = None,
    target_outcome: Optional[str] = None,
    n_epistemic: int = 40,
    n_aleatoric: int = 200,
    seed: int = 42,
    compute_trajectory: bool = True,
    compute_sensitivity: bool = True,
) -> EvaluationResult:
    """Compile and evaluate a .lex program for a given scenario (or ad-hoc observations & moves)."""
    vr = verify_program(program)
    if not vr.ok:
        msgs = "\n".join(str(e) for e in vr.errors)
        raise ValueError(f"Program failed static verification:\n{msgs}")

    assert program.domain is not None
    ordered_rules = _topological_rules(program.rules)
    rule_map = program.rule_map()
    move_map = program.move_map()

    effective_as_of = as_of if as_of is not None else (scenario.as_of if scenario and scenario.as_of else None)

    # Build observation map and move sequence
    obs_map: Dict[str, Any] = {}
    obs_summary: Dict[str, str] = {}
    scenario_name = scenario.name if scenario else "Ad-hoc Scenario"
    move_seq: List[str] = list(scenario.moves) if scenario else []

    if scenario:
        for obs in scenario.observations:
            if obs.distribution is not None:
                obs_map[obs.name] = obs.distribution
                obs_summary[obs.name] = f"~ {obs.distribution.kind}{obs.distribution.params}"
            else:
                obs_map[obs.name] = obs.value
                obs_summary[obs.name] = str(obs.value)

    if observations:
        for k, v in observations.items():
            obs_map[k] = v
            obs_summary[k] = str(v)

    if moves is not None:
        move_seq = list(moves)

    target = target_outcome or program.domain.outcomes[0]
    rng = random.Random(seed)

    # 1. Primary hierarchical Monte Carlo evaluation
    event_trace: List[MoveEvent] = []
    summary, prov_counts, move_rates, sublemma_summary = _estimate_distribution(
        program,
        ordered_rules,
        obs_map,
        move_seq,
        n_epistemic,
        n_aleatoric,
        rng,
        track_provenance=True,
        trace=event_trace,
        as_of=effective_as_of,
    )

    outcome_stats = [
        OutcomeStats(outcome=o, mean=summary[o][0], ci_low=summary[o][1], ci_high=summary[o][2])
        for o in program.domain.outcomes
    ]

    domain_jur = program.domain.jurisdiction
    sublemma_stats = [
        SublemmaStats(
            name=sl.name,
            pass_rate=sublemma_summary[sl.name][0],
            ci_low=sublemma_summary[sl.name][1],
            ci_high=sublemma_summary[sl.name][2],
            cites=list(sl.cites),
            jurisdiction=sl.jurisdiction or domain_jur,
            description=sl.description,
            calibration_status=(
                "derived" if sl.expr is not None else
                "prior_only" if sl.n_cases == 0 else "preliminary" if sl.n_cases < 10 else "calibrated"
            ),
        )
        for sl in program.sublemmas
    ]

    # 2. Provenance table
    total_draws = n_epistemic * n_aleatoric
    outcome_totals: Counter = Counter()
    for (out, _), cnt in prov_counts.items():
        outcome_totals[out] += cnt

    provenance: List[ProvenanceEntry] = []
    for (out, rname), cnt in prov_counts.most_common():
        base_rname = rname.replace(" (else)", "")
        cites = list(rule_map[base_rname].cites) if base_rname in rule_map else []
        jur = (rule_map[base_rname].jurisdiction or domain_jur) if base_rname in rule_map else domain_jur
        provenance.append(
            ProvenanceEntry(
                outcome=out,
                rule_name=rname,
                description=rule_map[base_rname].description if base_rname in rule_map else "",
                share_of_total=cnt / total_draws,
                share_of_outcome=cnt / outcome_totals[out] if outcome_totals[out] else 0.0,
                cites=cites,
                jurisdiction=jur,
            )
        )

    # 3. Move-by-move trajectory
    trajectory: List[MoveStepSnapshot] = []
    if compute_trajectory:
        traj_ep = max(12, n_epistemic // 3)
        traj_al = max(80, n_aleatoric // 2)
        for step_idx in range(len(move_seq) + 1):
            prefix = move_seq[:step_idx]
            step_sum, _, step_rates, _ = _estimate_distribution(
                program, ordered_rules, obs_map, prefix, traj_ep, traj_al, random.Random(seed + 100 + step_idx), as_of=effective_as_of
            )
            mv_name = prefix[-1] if prefix else None
            actor = move_map[mv_name].actor if mv_name else "baseline"
            applied = step_rates[-1] if step_rates else 1.0
            trajectory.append(
                MoveStepSnapshot(
                    step_index=step_idx,
                    move_name=mv_name,
                    actor=actor,
                    applied_rate=applied,
                    distribution={o: step_sum[o][0] for o in program.domain.outcomes},
                )
            )

    # 4. Counterfactual sensitivity analysis
    sensitivity: List[SensitivityItem] = []
    if compute_sensitivity:
        sens_ep = max(12, n_epistemic // 3)
        sens_al = max(80, n_aleatoric // 2)

        # Perturb uncertain facts using Common Random Numbers (CRN) for zero-noise counterfactuals
        for idx, f in enumerate(program.facts):
            if f.name in obs_map and not isinstance(obs_map[f.name], Distribution):
                continue
            if f.var_type == "bool":
                lo_val, hi_val = False, True
                desc = f"Flip '{f.name}' from false -> true"
            elif f.var_type == "float":
                lo_val, hi_val = 0.1, 0.9
                desc = f"Shift '{f.name}' from 0.10 -> 0.90"
            else:
                continue

            lo_obs = dict(obs_map, **{f.name: lo_val})
            hi_obs = dict(obs_map, **{f.name: hi_val})
            pair_seed = seed + 1000 + idx
            lo_sum, _, _, _ = _estimate_distribution(
                program, ordered_rules, lo_obs, move_seq, sens_ep, sens_al, random.Random(pair_seed), as_of=effective_as_of
            )
            hi_sum, _, _, _ = _estimate_distribution(
                program, ordered_rules, hi_obs, move_seq, sens_ep, sens_al, random.Random(pair_seed), as_of=effective_as_of
            )
            p_lo, p_hi = lo_sum[target][0], hi_sum[target][0]
            sensitivity.append(
                SensitivityItem(
                    kind="fact",
                    name=f.name,
                    description=desc,
                    target_outcome=target,
                    delta=p_hi - p_lo,
                    low_prob=p_lo,
                    high_prob=p_hi,
                )
            )

        # Perturb uncertain sublemmas using Common Random Numbers (CRN)
        for idx, sl in enumerate(program.sublemmas):
            if sl.name in obs_map and not isinstance(obs_map[sl.name], Distribution):
                continue
            if sl.prob is None and sl.weigh is None and not isinstance(obs_map.get(sl.name), Distribution):
                continue
            lo_obs = dict(obs_map, **{sl.name: False})
            hi_obs = dict(obs_map, **{sl.name: True})
            pair_seed = seed + 2000 + idx
            lo_sum, _, _, _ = _estimate_distribution(
                program, ordered_rules, lo_obs, move_seq, sens_ep, sens_al, random.Random(pair_seed), as_of=effective_as_of
            )
            hi_sum, _, _, _ = _estimate_distribution(
                program, ordered_rules, hi_obs, move_seq, sens_ep, sens_al, random.Random(pair_seed), as_of=effective_as_of
            )
            p_lo, p_hi = lo_sum[target][0], hi_sum[target][0]
            sensitivity.append(
                SensitivityItem(
                    kind="sublemma",
                    name=sl.name,
                    description=f"Flip sublemma '{sl.name}' from false -> true",
                    target_outcome=target,
                    delta=p_hi - p_lo,
                    low_prob=p_lo,
                    high_prob=p_hi,
                )
            )

        # Perturb moves using Common Random Numbers against a paired baseline
        move_base_seed = seed + 3000
        paired_base_sum, _, _, _ = _estimate_distribution(
            program, ordered_rules, obs_map, move_seq, sens_ep, sens_al, random.Random(move_base_seed), as_of=effective_as_of
        )
        paired_base_prob = paired_base_sum[target][0]

        for idx, mv in enumerate(program.moves):
            if mv.name in move_seq:
                alt_moves = [m for m in move_seq if m != mv.name]
                alt_sum, _, _, _ = _estimate_distribution(
                    program, ordered_rules, obs_map, alt_moves, sens_ep, sens_al, random.Random(move_base_seed), as_of=effective_as_of
                )
                p_without = alt_sum[target][0]
                sensitivity.append(
                    SensitivityItem(
                        kind="move",
                        name=mv.name,
                        description=f"Effect of including move '{mv.name}' (vs. omitting it)",
                        target_outcome=target,
                        delta=paired_base_prob - p_without,
                        low_prob=p_without,
                        high_prob=paired_base_prob,
                    )
                )
            else:
                alt_moves = move_seq + [mv.name]
                alt_sum, _, _, _ = _estimate_distribution(
                    program, ordered_rules, obs_map, alt_moves, sens_ep, sens_al, random.Random(move_base_seed), as_of=effective_as_of
                )
                p_with = alt_sum[target][0]
                sensitivity.append(
                    SensitivityItem(
                        kind="move",
                        name=mv.name,
                        description=f"Effect of adding move '{mv.name}'",
                        target_outcome=target,
                        delta=p_with - paired_base_prob,
                        low_prob=paired_base_prob,
                        high_prob=p_with,
                    )
                )

        sensitivity.sort(key=lambda s: abs(s.delta), reverse=True)

    return EvaluationResult(
        domain_name=program.domain.name,
        scenario_name=scenario_name,
        outcomes=outcome_stats,
        trajectory=trajectory,
        provenance=provenance,
        sensitivity=sensitivity,
        target_outcome=target,
        n_epistemic_draws=n_epistemic,
        n_aleatoric_draws=n_aleatoric,
        moves_executed=move_seq,
        event_trace=event_trace,
        scenario_description=scenario.description if scenario else "",
        as_of=effective_as_of or "",
        observations_summary=obs_summary,
        sublemma_stats=sublemma_stats,
    )
