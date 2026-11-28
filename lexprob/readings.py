"""Competing Legal Readings comparator using Common Random Numbers (CRN)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from lexprob.ast_nodes import Program
from lexprob.engine import EvaluationResult, evaluate_scenario


@dataclass
class ReadingOutcomeDiff:
    outcome: str
    prob_a: float
    prob_b: float
    delta: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome,
            "prob_a": round(self.prob_a, 4),
            "prob_b": round(self.prob_b, 4),
            "delta": round(self.delta, 4),
        }


@dataclass
class SublemmaAgreement:
    name: str
    pass_rate_a: float
    pass_rate_b: float
    diff: float
    cites: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "pass_rate_a": round(self.pass_rate_a, 4),
            "pass_rate_b": round(self.pass_rate_b, 4),
            "diff": round(self.diff, 4),
            "cites": list(self.cites),
        }


@dataclass
class PremiseAttribution:
    premise: str
    value_a: Any
    value_b: Any
    prob_before: float
    prob_after: float
    delta: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "premise": self.premise,
            "value_a": self.value_a,
            "value_b": self.value_b,
            "prob_before": round(self.prob_before, 4),
            "prob_after": round(self.prob_after, 4),
            "delta": round(self.delta, 4),
        }


@dataclass
class ReadingComparison:
    domain_name: str
    name_a: str
    name_b: str
    target_outcome: str
    as_of: str
    moves: List[str]
    outcome_diffs: List[ReadingOutcomeDiff]
    agreements: List[SublemmaAgreement]
    premise_attributions: List[PremiseAttribution]
    decisive_premise: Optional[str]
    summary: str
    result_a: EvaluationResult
    result_b: EvaluationResult

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain_name": self.domain_name,
            "name_a": self.name_a,
            "name_b": self.name_b,
            "target_outcome": self.target_outcome,
            "as_of": self.as_of,
            "moves": list(self.moves),
            "outcome_diffs": [o.to_dict() for o in self.outcome_diffs],
            "agreements": [a.to_dict() for a in self.agreements],
            "premise_attributions": [p.to_dict() for p in self.premise_attributions],
            "decisive_premise": self.decisive_premise,
            "summary": self.summary,
        }


def compare_readings(
    program: Program,
    reading_a: Dict[str, Any],
    reading_b: Dict[str, Any],
    *,
    name_a: str = "Reading A",
    name_b: str = "Reading B",
    moves: Optional[List[str]] = None,
    as_of: Optional[str] = None,
    target_outcome: Optional[str] = None,
    n_epistemic: int = 30,
    n_aleatoric: int = 150,
    seed: int = 42,
) -> ReadingComparison:
    """Compare two competing legal readings against the same program & moves using CRN."""
    assert program.domain is not None
    target = target_outcome or program.domain.outcomes[0]
    move_seq = list(moves) if moves is not None else []

    res_a = evaluate_scenario(
        program,
        observations=dict(reading_a),
        moves=move_seq,
        as_of=as_of,
        target_outcome=target,
        n_epistemic=n_epistemic,
        n_aleatoric=n_aleatoric,
        seed=seed,
        compute_trajectory=False,
        compute_sensitivity=False,
    )
    res_b = evaluate_scenario(
        program,
        observations=dict(reading_b),
        moves=move_seq,
        as_of=as_of,
        target_outcome=target,
        n_epistemic=n_epistemic,
        n_aleatoric=n_aleatoric,
        seed=seed,
        compute_trajectory=False,
        compute_sensitivity=False,
    )

    out_a = {o.outcome: o.mean for o in res_a.outcomes}
    out_b = {o.outcome: o.mean for o in res_b.outcomes}
    outcome_diffs = [
        ReadingOutcomeDiff(
            outcome=o,
            prob_a=out_a.get(o, 0.0),
            prob_b=out_b.get(o, 0.0),
            delta=out_b.get(o, 0.0) - out_a.get(o, 0.0),
        )
        for o in program.domain.outcomes
    ]

    sl_a = {s.name: s for s in res_a.sublemma_stats}
    sl_b = {s.name: s for s in res_b.sublemma_stats}
    agreements: List[SublemmaAgreement] = []
    for sl in program.sublemmas:
        sa, sb = sl_a[sl.name], sl_b[sl.name]
        diff_val = abs(sa.pass_rate - sb.pass_rate)
        if diff_val <= 0.05:
            agreements.append(
                SublemmaAgreement(
                    name=sl.name,
                    pass_rate_a=sa.pass_rate,
                    pass_rate_b=sb.pass_rate,
                    diff=sb.pass_rate - sa.pass_rate,
                    cites=list(sl.cites),
                )
            )

    # CRN premise attribution: flip each differing premise individually from reading_a -> reading_b
    base_prob = out_a.get(target, 0.0)
    all_keys = list(dict.fromkeys(list(reading_a.keys()) + list(reading_b.keys())))
    attributions: List[PremiseAttribution] = []
    for key in all_keys:
        val_a = reading_a.get(key)
        val_b = reading_b.get(key)
        if key in reading_a and key in reading_b and val_a == val_b:
            continue
        flipped = dict(reading_a)
        if key in reading_b:
            flipped[key] = val_b
        else:
            flipped.pop(key, None)
        res_flip = evaluate_scenario(
            program,
            observations=flipped,
            moves=move_seq,
            as_of=as_of,
            target_outcome=target,
            n_epistemic=n_epistemic,
            n_aleatoric=n_aleatoric,
            seed=seed,
            compute_trajectory=False,
            compute_sensitivity=False,
        )
        prob_after = next((o.mean for o in res_flip.outcomes if o.outcome == target), 0.0)
        attributions.append(
            PremiseAttribution(
                premise=key,
                value_a=val_a,
                value_b=val_b,
                prob_before=base_prob,
                prob_after=prob_after,
                delta=prob_after - base_prob,
            )
        )

    attributions.sort(key=lambda p: abs(p.delta), reverse=True)
    decisive = attributions[0].premise if attributions else None

    agree_names = [f"`{a.name}`" for a in agreements]
    if agree_names and decisive is not None:
        top = attributions[0]
        sign = "+" if top.delta > 0 else ""
        summary = (
            f"Both readings agree on {', '.join(agree_names)}; "
            f"they diverge decisively on `{decisive}` ({sign}{top.delta * 100:.1f} pp on `{target}`)."
        )
    elif decisive is not None:
        top = attributions[0]
        sign = "+" if top.delta > 0 else ""
        summary = (
            f"{name_a} and {name_b} diverge decisively on `{decisive}` "
            f"({sign}{top.delta * 100:.1f} pp on `{target}`)."
        )
    elif agree_names:
        summary = f"Both readings agree on {', '.join(agree_names)} with no differing premises."
    else:
        summary = f"{name_a} and {name_b} have no differing premises."

    return ReadingComparison(
        domain_name=program.domain.name,
        name_a=name_a,
        name_b=name_b,
        target_outcome=target,
        as_of=as_of or "",
        moves=move_seq,
        outcome_diffs=outcome_diffs,
        agreements=agreements,
        premise_attributions=attributions,
        decisive_premise=decisive,
        summary=summary,
        result_a=res_a,
        result_b=res_b,
    )


def format_reading_comparison(comp: ReadingComparison) -> str:
    """Format a ReadingComparison as a clean CLI report."""
    lines: List[str] = [
        f"Competing Readings: {comp.name_a}  vs.  {comp.name_b}  ({comp.domain_name})",
        f"Target Outcome: {comp.target_outcome}" + (f"  |  As of: {comp.as_of}" if comp.as_of else ""),
        f"Summary: {comp.summary}",
        "",
        "Outcome Comparison (B - A):",
        f"  {'Outcome':<30} {'A':>8} {'B':>8} {'Delta':>10}",
        f"  {'-' * 30} {'-' * 8} {'-' * 8} {'-' * 10}",
    ]
    for o in comp.outcome_diffs:
        sign = "+" if o.delta > 0 else ""
        lines.append(
            f"  {o.outcome:<30} {o.prob_a * 100:7.1f}% {o.prob_b * 100:7.1f}% {sign}{o.delta * 100:8.1f} pp"
        )

    if comp.agreements:
        lines.append("")
        lines.append("Shared Sublemma Agreements (|diff| <= 5 pp):")
        for a in comp.agreements:
            lines.append(f"  - {a.name}: A={a.pass_rate_a * 100:.1f}%, B={a.pass_rate_b * 100:.1f}%")

    if comp.premise_attributions:
        lines.append("")
        lines.append(f"Premise Attributions (CRN flip on `{comp.target_outcome}`):")
        for p in comp.premise_attributions:
            sign = "+" if p.delta > 0 else ""
            lines.append(
                f"  - {p.premise}: {p.value_a!r} -> {p.value_b!r}  "
                f"({p.prob_before * 100:.1f}% -> {p.prob_after * 100:.1f}%, {sign}{p.delta * 100:.1f} pp)"
            )

    return "\n".join(lines)
