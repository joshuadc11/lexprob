"""Circuit-split and forum-shopping analyzer for comparing two .lex programs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from lexprob.ast_nodes import Program, ScenarioDecl
from lexprob.engine import EvaluationResult, evaluate_scenario


@dataclass
class DeclDiffItem:
    name: str
    kind: str  # "move", "sublemma", or "rule"
    jurisdiction: str = ""
    description: str = ""
    cites: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "jurisdiction": self.jurisdiction,
            "description": self.description,
            "cites": list(self.cites),
        }


@dataclass
class OutcomeDiff:
    outcome: str
    prob_a: float
    prob_b: float
    delta: float
    ci_a: Tuple[float, float] = (0.0, 0.0)
    ci_b: Tuple[float, float] = (0.0, 0.0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome,
            "prob_a": round(self.prob_a, 4),
            "prob_b": round(self.prob_b, 4),
            "delta": round(self.delta, 4),
            "ci_a": [round(self.ci_a[0], 4), round(self.ci_a[1], 4)],
            "ci_b": [round(self.ci_b[0], 4), round(self.ci_b[1], 4)],
        }


@dataclass
class SublemmaDiff:
    name: str
    pass_rate_a: float
    pass_rate_b: float
    delta: float
    cites: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "pass_rate_a": round(self.pass_rate_a, 4),
            "pass_rate_b": round(self.pass_rate_b, 4),
            "delta": round(self.delta, 4),
            "cites": list(self.cites),
        }


@dataclass
class JurisdictionDiff:
    domain_a: str
    domain_b: str
    jurisdiction_a: str
    jurisdiction_b: str
    scenario_name: str
    only_in_a: Dict[str, List[DeclDiffItem]]
    only_in_b: Dict[str, List[DeclDiffItem]]
    outcome_diffs: List[OutcomeDiff]
    sublemma_diffs: List[SublemmaDiff]
    result_a: EvaluationResult
    result_b: EvaluationResult

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain_a": self.domain_a,
            "domain_b": self.domain_b,
            "jurisdiction_a": self.jurisdiction_a,
            "jurisdiction_b": self.jurisdiction_b,
            "scenario_name": self.scenario_name,
            "only_in_a": {
                k: [item.to_dict() for item in items]
                for k, items in self.only_in_a.items()
            },
            "only_in_b": {
                k: [item.to_dict() for item in items]
                for k, items in self.only_in_b.items()
            },
            "outcome_diffs": [o.to_dict() for o in self.outcome_diffs],
            "sublemma_diffs": [s.to_dict() for s in self.sublemma_diffs],
        }


def _resolve_scenario(
    prog_a: Program,
    prog_b: Program,
    scenario: Optional[ScenarioDecl],
    scenario_name: Optional[str],
    has_adhoc: bool,
) -> Optional[ScenarioDecl]:
    if scenario is not None:
        return scenario
    if scenario_name is not None:
        for prog in (prog_b, prog_a):
            smap = prog.scenario_map()
            if scenario_name in smap:
                return smap[scenario_name]
        lower = scenario_name.lower()
        for prog in (prog_b, prog_a):
            for sc in prog.scenarios:
                if sc.name.lower() == lower:
                    return sc
        raise ValueError(f"Scenario '{scenario_name}' not found in either program")
    if has_adhoc:
        return None
    names_a = {s.name for s in prog_a.scenarios}
    for sc in prog_b.scenarios:
        if sc.name not in names_a:
            return sc
    if prog_b.scenarios:
        return prog_b.scenarios[0]
    if prog_a.scenarios:
        return prog_a.scenarios[0]
    return None


def _declared_vars(prog: Program) -> Set[str]:
    return (
        {f.name for f in prog.facts}
        | {s.name for s in prog.states}
        | {sl.name for sl in prog.sublemmas}
    )


def _structural_diff(prog_a: Program, prog_b: Program) -> Tuple[Dict[str, List[DeclDiffItem]], Dict[str, List[DeclDiffItem]]]:
    jur_a = prog_a.domain.jurisdiction if prog_a.domain else ""
    jur_b = prog_b.domain.jurisdiction if prog_b.domain else ""

    moves_a, moves_b = prog_a.move_map(), prog_b.move_map()
    sls_a, sls_b = prog_a.sublemma_map(), prog_b.sublemma_map()
    rules_a, rules_b = prog_a.rule_map(), prog_b.rule_map()

    only_a: Dict[str, List[DeclDiffItem]] = {
        "moves": [
            DeclDiffItem(m.name, "move", m.jurisdiction or jur_a, m.description, list(m.cites))
            for m in prog_a.moves
            if m.name not in moves_b
        ],
        "sublemmas": [
            DeclDiffItem(sl.name, "sublemma", sl.jurisdiction or jur_a, sl.description, list(sl.cites))
            for sl in prog_a.sublemmas
            if sl.name not in sls_b
        ],
        "rules": [
            DeclDiffItem(r.name, "rule", r.jurisdiction or jur_a, r.description, list(r.cites))
            for r in prog_a.rules
            if r.name not in rules_b
        ],
    }
    only_b: Dict[str, List[DeclDiffItem]] = {
        "moves": [
            DeclDiffItem(m.name, "move", m.jurisdiction or jur_b, m.description, list(m.cites))
            for m in prog_b.moves
            if m.name not in moves_a
        ],
        "sublemmas": [
            DeclDiffItem(sl.name, "sublemma", sl.jurisdiction or jur_b, sl.description, list(sl.cites))
            for sl in prog_b.sublemmas
            if sl.name not in sls_a
        ],
        "rules": [
            DeclDiffItem(r.name, "rule", r.jurisdiction or jur_b, r.description, list(r.cites))
            for r in prog_b.rules
            if r.name not in rules_a
        ],
    }
    return only_a, only_b


def diff_programs(
    prog_a: Program,
    prog_b: Program,
    *,
    scenario: Optional[ScenarioDecl] = None,
    scenario_name: Optional[str] = None,
    observations: Optional[Dict[str, Any]] = None,
    moves: Optional[List[str]] = None,
    n_epistemic: int = 30,
    n_aleatoric: int = 150,
    seed: int = 42,
) -> JurisdictionDiff:
    """Compare two .lex programs structurally and probabilistically using Common Random Numbers."""
    chosen_sc = _resolve_scenario(
        prog_a, prog_b, scenario, scenario_name, has_adhoc=(observations is not None or moves is not None)
    )
    resolved_name = chosen_sc.name if chosen_sc else "Ad-hoc Scenario"

    base_obs: Dict[str, Any] = {}
    base_moves: List[str] = []
    if chosen_sc is not None:
        for obs in chosen_sc.observations:
            base_obs[obs.name] = obs.distribution if obs.distribution is not None else obs.value
        base_moves = list(chosen_sc.moves)

    if observations:
        base_obs.update(observations)
    if moves is not None:
        base_moves = list(moves)

    vars_a = _declared_vars(prog_a)
    vars_b = _declared_vars(prog_b)
    moves_a_set = set(prog_a.move_map().keys())
    moves_b_set = set(prog_b.move_map().keys())

    obs_a = {k: v for k, v in base_obs.items() if k in vars_a}
    obs_b = {k: v for k, v in base_obs.items() if k in vars_b}
    mv_a = [m for m in base_moves if m in moves_a_set]
    mv_b = [m for m in base_moves if m in moves_b_set]

    res_a = evaluate_scenario(
        prog_a,
        observations=obs_a,
        moves=mv_a,
        n_epistemic=n_epistemic,
        n_aleatoric=n_aleatoric,
        seed=seed,
        compute_trajectory=False,
        compute_sensitivity=False,
    )
    res_b = evaluate_scenario(
        prog_b,
        observations=obs_b,
        moves=mv_b,
        n_epistemic=n_epistemic,
        n_aleatoric=n_aleatoric,
        seed=seed,
        compute_trajectory=False,
        compute_sensitivity=False,
    )

    only_in_a, only_in_b = _structural_diff(prog_a, prog_b)

    # Outcome diffs across outcomes_a ∪ outcomes_b
    out_map_a = {o.outcome: o for o in res_a.outcomes}
    out_map_b = {o.outcome: o for o in res_b.outcomes}
    all_outcomes: List[str] = []
    for o in list(out_map_a.keys()) + list(out_map_b.keys()):
        if o not in all_outcomes:
            all_outcomes.append(o)

    outcome_diffs: List[OutcomeDiff] = []
    for out in all_outcomes:
        oa = out_map_a.get(out)
        ob = out_map_b.get(out)
        pa = oa.mean if oa else 0.0
        pb = ob.mean if ob else 0.0
        outcome_diffs.append(
            OutcomeDiff(
                outcome=out,
                prob_a=pa,
                prob_b=pb,
                delta=pb - pa,
                ci_a=(oa.ci_low, oa.ci_high) if oa else (0.0, 0.0),
                ci_b=(ob.ci_low, ob.ci_high) if ob else (0.0, 0.0),
            )
        )

    # Sublemma pass-rate diffs for shared sublemmas
    sl_map_a = {s.name: s for s in res_a.sublemma_stats}
    sl_map_b = {s.name: s for s in res_b.sublemma_stats}
    sublemma_diffs: List[SublemmaDiff] = []
    for sl in prog_a.sublemmas:
        if sl.name in sl_map_b:
            sa = sl_map_a[sl.name]
            sb = sl_map_b[sl.name]
            sublemma_diffs.append(
                SublemmaDiff(
                    name=sl.name,
                    pass_rate_a=sa.pass_rate,
                    pass_rate_b=sb.pass_rate,
                    delta=sb.pass_rate - sa.pass_rate,
                    cites=list(sb.cites or sa.cites),
                )
            )

    return JurisdictionDiff(
        domain_a=prog_a.domain.name if prog_a.domain else "",
        domain_b=prog_b.domain.name if prog_b.domain else "",
        jurisdiction_a=prog_a.domain.jurisdiction if prog_a.domain else "",
        jurisdiction_b=prog_b.domain.jurisdiction if prog_b.domain else "",
        scenario_name=resolved_name,
        only_in_a=only_in_a,
        only_in_b=only_in_b,
        outcome_diffs=outcome_diffs,
        sublemma_diffs=sublemma_diffs,
        result_a=res_a,
        result_b=res_b,
    )


def format_diff_text(diff: JurisdictionDiff) -> str:
    """Format a JurisdictionDiff as a clean CLI table."""
    jur_a = diff.jurisdiction_a or "unspecified"
    jur_b = diff.jurisdiction_b or "unspecified"
    lines: List[str] = [
        f"Jurisdiction Diff: {diff.domain_a} ({jur_a})  vs.  {diff.domain_b} ({jur_b})",
        f"Scenario: {diff.scenario_name}",
        "",
        "Outcome Distribution Diff (B - A):",
        f"  {'Outcome':<26} {'A':>8} {'B':>8} {'Delta':>10}",
        f"  {'-' * 26} {'-' * 8} {'-' * 8} {'-' * 10}",
    ]
    for o in diff.outcome_diffs:
        sign = "+" if o.delta > 0 else ""
        lines.append(
            f"  {o.outcome:<26} {o.prob_a * 100:7.1f}% {o.prob_b * 100:7.1f}% {sign}{o.delta * 100:8.1f} pp"
        )

    def _render_structural(label: str, bucket: Dict[str, List[DeclDiffItem]]) -> None:
        total = sum(len(v) for v in bucket.values())
        if total == 0:
            lines.append(f"  {label}: (none)")
            return
        lines.append(f"  {label}:")
        for kind in ("moves", "sublemmas", "rules"):
            for item in bucket.get(kind, []):
                cite_str = "; ".join(item.cites) if item.cites else "ungrounded"
                jur_tag = f" [{item.jurisdiction}]" if item.jurisdiction else ""
                lines.append(f"    - [{item.kind}] {item.name}{jur_tag} — {cite_str}")

    lines.append("")
    lines.append("Structural Doctrinal Diff:")
    _render_structural(f"Only in A ({diff.domain_a})", diff.only_in_a)
    _render_structural(f"Only in B ({diff.domain_b})", diff.only_in_b)

    if diff.sublemma_diffs:
        lines.append("")
        lines.append("Shared Sublemma Pass-Rate Diff (B - A):")
        lines.append(f"  {'Sublemma':<30} {'A':>8} {'B':>8} {'Delta':>10}")
        lines.append(f"  {'-' * 30} {'-' * 8} {'-' * 8} {'-' * 10}")
        for s in diff.sublemma_diffs:
            sign = "+" if s.delta > 0 else ""
            lines.append(
                f"  {s.name:<30} {s.pass_rate_a * 100:7.1f}% {s.pass_rate_b * 100:7.1f}% {sign}{s.delta * 100:8.1f} pp"
            )

    return "\n".join(lines)
