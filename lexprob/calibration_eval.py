"""Held-out cross-validated calibration & Brier score evaluation for LexProb."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from lexprob.domains import get_domain_pack
from lexprob.domains.base import CaseRecord, fit_logistic_weights

PRIEST_KLEIN_DISCLOSURE = (
    "Priest-Klein Selection-Bias Disclosure: Published judicial opinions are a non-random "
    "subset of disputes that proceed to litigation and appeal (Priest & Klein, 13 J. Legal "
    "Stud. 1 (1984)). Calibrated probabilities reflect empirical rates among litigated opinions "
    "in the calibration corpus, not unconditional population base rates."
)


def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


@dataclass
class CalibrationReport:
    pack_name: str
    positive_outcome: str
    n_cases: int
    folds: int
    positive_rate: float
    brier_score: float
    baseline_brier_score: float
    brier_skill_score: float
    ece: float
    validated: bool
    feature_names: List[str] = field(default_factory=list)
    selection_bias_note: str = PRIEST_KLEIN_DISCLOSURE

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pack_name": self.pack_name,
            "positive_outcome": self.positive_outcome,
            "n_cases": self.n_cases,
            "folds": self.folds,
            "positive_rate": round(self.positive_rate, 4),
            "brier_score": round(self.brier_score, 4),
            "baseline_brier_score": round(self.baseline_brier_score, 4),
            "brier_skill_score": round(self.brier_skill_score, 4),
            "ece": round(self.ece, 4),
            "validated": self.validated,
            "feature_names": list(self.feature_names),
            "selection_bias_note": self.selection_bias_note,
        }


def _extract_feature_matrix(
    records: List[CaseRecord], positive_outcome: str
) -> Tuple[List[str], List[Tuple[List[float], int]]]:
    key_set = set()
    for r in records:
        for k, v in (r.facts or {}).items():
            if isinstance(v, (bool, int, float)):
                key_set.add(k)
    feature_names = sorted(key_set)
    samples: List[Tuple[List[float], int]] = []
    for r in records:
        row: List[float] = []
        for k in feature_names:
            val = (r.facts or {}).get(k, 0.5)
            if isinstance(val, bool):
                row.append(1.0 if val else 0.0)
            elif isinstance(val, (int, float)):
                row.append(float(val))
            else:
                row.append(0.5)
        y = 1 if r.outcome == positive_outcome else 0
        samples.append((row, y))
    return feature_names, samples


def _compute_ece(preds: List[Tuple[float, int]], n_bins: int = 5) -> float:
    if not preds:
        return 0.0
    n = len(preds)
    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        bucket = [
            (p, y)
            for p, y in preds
            if (lo <= p < hi) or (b == n_bins - 1 and p == 1.0)
        ]
        if not bucket:
            continue
        avg_p = sum(p for p, _ in bucket) / len(bucket)
        avg_y = sum(y for _, y in bucket) / len(bucket)
        ece += (len(bucket) / n) * abs(avg_p - avg_y)
    return ece


def evaluate_calibration(
    records: List[CaseRecord],
    pack_name: str,
    folds: int = 5,
    positive_outcome: Optional[str] = None,
) -> CalibrationReport:
    """Evaluate held-out calibration via k-fold / LOO cross-validation of MAP logistic weights."""
    pack = get_domain_pack(pack_name)
    pos = positive_outcome or pack.outcomes[0]
    n = len(records)
    if n < 2:
        pos_rate = (sum(1 for r in records if r.outcome == pos) / n) if n else 0.0
        return CalibrationReport(
            pack_name=pack.name,
            positive_outcome=pos,
            n_cases=n,
            folds=0,
            positive_rate=pos_rate,
            brier_score=0.25,
            baseline_brier_score=0.25,
            brier_skill_score=0.0,
            ece=0.0,
            validated=False,
        )

    feature_names, samples = _extract_feature_matrix(records, pos)
    d = len(feature_names)
    k = min(max(2, folds), n)

    # Stratified-ish round-robin fold assignment (deterministic, no leakage)
    pos_idx = [i for i, (_, y) in enumerate(samples) if y == 1]
    neg_idx = [i for i, (_, y) in enumerate(samples) if y == 0]
    ordered_idx = pos_idx + neg_idx
    fold_bins: List[List[int]] = [[] for _ in range(k)]
    for pos_i, idx in enumerate(ordered_idx):
        fold_bins[pos_i % k].append(idx)

    held_out_preds: List[Tuple[float, int]] = []
    brier_terms: List[float] = []
    baseline_terms: List[float] = []

    for f_idx in range(k):
        test_ids = set(fold_bins[f_idx])
        train_samples = [samples[i] for i in range(n) if i not in test_ids]
        test_samples = [samples[i] for i in fold_bins[f_idx]]
        if not train_samples or not test_samples:
            continue

        train_pos_rate = sum(y for _, y in train_samples) / len(train_samples)
        prior_p = max(0.05, min(0.95, train_pos_rate))
        prior_bias = math.log(prior_p / (1.0 - prior_p))

        if d > 0:
            w, b = fit_logistic_weights(
                train_samples,
                prior_weights=[0.0] * d,
                prior_bias=prior_bias,
                l2_strength=0.4,
                steps=350,
                lr=0.15,
            )
        else:
            w, b = [], prior_bias

        for x, y in test_samples:
            z = b + sum(w[j] * x[j] for j in range(d))
            p_hat = _sigmoid(z)
            held_out_preds.append((p_hat, y))
            brier_terms.append((p_hat - y) ** 2)
            baseline_terms.append((train_pos_rate - y) ** 2)

    brier = sum(brier_terms) / len(brier_terms) if brier_terms else 0.25
    baseline_brier = sum(baseline_terms) / len(baseline_terms) if baseline_terms else 0.25
    bss = (1.0 - (brier / baseline_brier)) if baseline_brier > 1e-12 else 0.0
    ece = _compute_ece(held_out_preds, n_bins=5)
    pos_rate = sum(y for _, y in samples) / n
    validated = (n >= 10) and (brier < baseline_brier)

    return CalibrationReport(
        pack_name=pack.name,
        positive_outcome=pos,
        n_cases=n,
        folds=k,
        positive_rate=pos_rate,
        brier_score=brier,
        baseline_brier_score=baseline_brier,
        brier_skill_score=bss,
        ece=ece,
        validated=validated,
        feature_names=feature_names,
    )


def format_calibration_report(rep: CalibrationReport) -> str:
    status = "VALIDATED" if rep.validated else "NOT VALIDATED (needs n>=10 & Brier < baseline)"
    lines = [
        f"\n=== Held-Out Calibration Evaluation :: {rep.pack_name} ===",
        f"Positive outcome     : {rep.positive_outcome} (base rate {rep.positive_rate*100:.1f}%)",
        f"Sample size / CV     : n={rep.n_cases} ({rep.folds}-fold held-out cross-validation)",
        f"Held-out Brier score : {rep.brier_score:.4f}",
        f"Base-rate Brier      : {rep.baseline_brier_score:.4f}",
        f"Brier Skill Score    : {rep.brier_skill_score:+.4f}",
        f"Expected Calib. Err. : {rep.ece:.4f}",
        f"Validation Status    : {status}",
        f"\nNote: {rep.selection_bias_note}\n",
    ]
    return "\n".join(lines)
