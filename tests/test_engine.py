"""Tests for the probabilistic inference engine, epistemic CIs, trajectories, and sensitivity."""

import math

from lexprob.engine import evaluate_scenario
from lexprob.parser import parse_lex


def test_analytical_logistic_accuracy():
    """With large n_cases and fixed fact x=0.8, P(win) should match sigmoid(2.0*0.8 - 0.6) = sigmoid(1.0)."""
    src = """
    domain ExactLogistic { outcomes: [win, lose] }
    fact x: float ~ beta(2, 2)
    rule r {
      when: true
      weigh: { 2.0 * x, bias: -0.6 } -> logistic -> yields: win else: lose
      n_cases: 5000
      cite: "Analytical Test"
    }
    scenario "Fixed" { observe: { x = 0.8 } }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(
        prog, prog.scenarios[0], n_epistemic=40, n_aleatoric=250, seed=7,
        compute_trajectory=False, compute_sensitivity=False
    )
    expected = 1.0 / (1.0 + math.exp(-1.0))  # ~0.7311
    win_stat = next(o for o in res.outcomes if o.outcome == "win")
    assert abs(win_stat.mean - expected) < 0.025


def test_epistemic_ci_narrows_with_more_cases():
    """A rule backed by n_cases=3 must have a substantially wider 90% CI than one backed by n_cases=300."""
    def ci_width(n_cases: int) -> float:
        src = f"""
        domain EpistemicTest {{ outcomes: [yes, no] }}
        fact f: bool ~ bernoulli(1.0)
        rule r {{
          when: f
          prob: 0.6
          yields: yes else: no
          n_cases: {n_cases}
          cite: "Test"
        }}
        """
        prog = parse_lex(src)
        res = evaluate_scenario(
            prog, n_epistemic=80, n_aleatoric=100, seed=11,
            compute_trajectory=False, compute_sensitivity=False
        )
        yes = next(o for o in res.outcomes if o.outcome == "yes")
        return yes.ci_high - yes.ci_low

    w_small = ci_width(3)
    w_large = ci_width(300)
    assert w_small > w_large * 2.5


def test_overrides_and_move_order_semantics():
    """Verify move preconditions, state transitions, and defeasible rule overrides."""
    src = """
    domain OrderTest {
      outcomes: [reversed, waived, affirmed]
      default_outcome: affirmed
    }
    fact err: bool ~ bernoulli(1.0)
    state preserved: bool = false
    state waived_flag: bool = false

    move object { sets: { preserved = true } }
    move consent { sets: { waived_flag = true, preserved = false } }

    rule waiver_bar overrides preserved_review {
      when: waived_flag
      yields: waived
      cite: "Olano"
    }
    rule preserved_review {
      when: err and preserved
      yields: reversed
      cite: "Chapman"
    }
    """
    prog = parse_lex(src)

    # Objecting then consenting -> waived (overrides preserved_review)
    res1 = evaluate_scenario(prog, moves=["object", "consent"], n_epistemic=10, n_aleatoric=50, seed=1)
    assert next(o for o in res1.outcomes if o.outcome == "waived").mean == 1.0
    # Trajectory shows baseline -> reversed after object -> waived after consent
    assert res1.trajectory[0].distribution["affirmed"] == 1.0
    assert res1.trajectory[1].distribution["reversed"] == 1.0
    assert res1.trajectory[2].distribution["waived"] == 1.0


def test_sensitivity_identifies_dominant_driver():
    src = """
    domain SensTest { outcomes: [win, lose] }
    fact strong_factor: float ~ beta(2, 2)
    fact weak_factor: float ~ beta(2, 2)
    rule r {
      when: true
      weigh: {
        4.0 * strong_factor,
        0.1 * weak_factor,
        bias: -2.0
      } -> logistic -> yields: win else: lose
      n_cases: 100
      cite: "Test"
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(prog, target_outcome="win", n_epistemic=20, n_aleatoric=100, seed=5)
    assert res.sensitivity[0].name == "strong_factor"
    assert res.sensitivity[0].delta > 0.45


def test_strict_conjunctive_gate_no_compensatory_leakage():
    """If any prong sublemma is observed false, a conjunctive rule yields exactly 0.0%."""
    src = """
    domain PlainErrorGate {
      outcomes: [reversed_remanded, affirmed]
      default_outcome: affirmed
    }

    fact error_occurred: bool ~ bernoulli(1.0)
    state preserved: bool = false

    sublemma error_is_plain {
      prob: 0.8
      n_cases: 20
      cite: ["Olano"]
    }
    sublemma affects_substantial_rights {
      prob: 0.9
      n_cases: 20
      cite: ["Olano"]
    }
    sublemma impugns_fairness_integrity {
      prob: 0.9
      n_cases: 20
      cite: ["Olano"]
    }

    rule plain_error_reversal {
      when: error_occurred and not preserved and error_is_plain and affects_substantial_rights and impugns_fairness_integrity
      priority: 10
      yields: reversed_remanded
      cite: ["Fed. R. Crim. P. 52(b)"]
    }

    rule plain_error_forfeited {
      when: error_occurred and not preserved
      priority: 1
      yields: affirmed
      cite: ["Olano"]
    }

    scenario "ProngFailed" {
      observe: {
        error_is_plain = false,
        affects_substantial_rights = true,
        impugns_fairness_integrity = true
      }
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(
        prog, prog.scenarios[0], n_epistemic=20, n_aleatoric=100, seed=42,
        compute_trajectory=False, compute_sensitivity=False
    )
    rev = next(o for o in res.outcomes if o.outcome == "reversed_remanded")
    aff = next(o for o in res.outcomes if o.outcome == "affirmed")
    assert rev.mean == 0.0
    assert rev.ci_low == 0.0
    assert rev.ci_high == 0.0
    assert aff.mean == 1.0

    plain_stat = next(s for s in res.sublemma_stats if s.name == "error_is_plain")
    assert plain_stat.pass_rate == 0.0
    assert plain_stat.cites == ["Olano"]


def test_sublemma_prob_weigh_expr_stats_and_bernoulli_override():
    """Verify prob, weigh->logistic, expr sublemmas, to_dict serialization, and bernoulli overrides."""
    src = """
    domain SublemmaModes {
      outcomes: [pass_all, fail]
      default_outcome: fail
    }
    fact x: float ~ beta(2, 2)

    sublemma s_prob {
      prob: 0.7
      n_cases: 5000
      cite: ["C1"]
    }
    sublemma s_weigh {
      weigh: { 2.0 * x, bias: -0.6 } -> logistic
      n_cases: 5000
      cite: ["C2"]
    }
    sublemma s_expr {
      expr: s_prob and s_weigh
      cite: ["C3"]
    }

    rule gate {
      when: s_expr
      yields: pass_all
      cite: ["R1"]
    }

    scenario "FixedX" {
      observe: { x = 0.8 }
    }

    scenario "BernoulliOverride" {
      observe: { x = 0.8, s_prob ~ bernoulli(0.95) }
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(
        prog, prog.scenarios[0], n_epistemic=30, n_aleatoric=250, seed=7,
        compute_trajectory=False, compute_sensitivity=False
    )
    stats = {s.name: s for s in res.sublemma_stats}
    expected_weigh = 1.0 / (1.0 + math.exp(-1.0))  # sigmoid(2.0*0.8 - 0.6) ~ 0.7311
    assert abs(stats["s_prob"].pass_rate - 0.7) < 0.03
    assert abs(stats["s_weigh"].pass_rate - expected_weigh) < 0.03
    assert abs(stats["s_expr"].pass_rate - (0.7 * expected_weigh)) < 0.03

    d = res.to_dict()
    assert "sublemma_stats" in d
    assert [s["name"] for s in d["sublemma_stats"]] == ["s_prob", "s_weigh", "s_expr"]
    assert d["sublemma_stats"][0]["cites"] == ["C1"]

    res_ov = evaluate_scenario(
        prog, prog.scenarios[1], n_epistemic=30, n_aleatoric=250, seed=7,
        compute_trajectory=False, compute_sensitivity=False
    )
    ov_prob = next(s for s in res_ov.sublemma_stats if s.name == "s_prob")
    assert abs(ov_prob.pass_rate - 0.95) < 0.02


def test_sublemma_crn_sensitivity():
    """Uncertain sublemmas are included in CRN sensitivity; deterministically observed ones are excluded."""
    src = """
    domain SublemmaSens {
      outcomes: [reversed, affirmed]
      default_outcome: affirmed
    }

    sublemma prong_a {
      prob: 0.5
      n_cases: 100
      cite: ["A"]
    }
    sublemma prong_b {
      prob: 0.8
      n_cases: 100
      cite: ["B"]
    }
    sublemma prong_fixed {
      prob: 0.5
      n_cases: 100
      cite: ["C"]
    }

    rule r {
      when: prong_a and prong_b and prong_fixed
      yields: reversed
      cite: ["R"]
    }

    scenario "PartialObs" {
      observe: { prong_fixed = true }
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(
        prog, prog.scenarios[0], target_outcome="reversed",
        n_epistemic=30, n_aleatoric=200, seed=13, compute_trajectory=False
    )
    sl_sens = {s.name: s for s in res.sensitivity if s.kind == "sublemma"}
    assert "prong_a" in sl_sens
    assert "prong_b" in sl_sens
    assert "prong_fixed" not in sl_sens

    # Flipping prong_a false -> true shifts P(reversed) from 0.0 to ~P(prong_b) = 0.8
    assert sl_sens["prong_a"].low_prob == 0.0
    assert abs(sl_sens["prong_a"].high_prob - 0.8) < 0.06
    assert sl_sens["prong_a"].delta > 0.7

    # Flipping prong_b false -> true shifts P(reversed) from 0.0 to ~P(prong_a) = 0.5
    assert sl_sens["prong_b"].low_prob == 0.0
    assert abs(sl_sens["prong_b"].high_prob - 0.5) < 0.06
    assert sl_sens["prong_a"].delta > sl_sens["prong_b"].delta


def test_jurisdiction_propagates_to_sublemma_stats_and_provenance():
    src = """
    domain JurProp {
      outcomes: [reversed, affirmed]
      default_outcome: affirmed
      jurisdiction: "us.supreme"
    }
    sublemma sl_explicit {
      jurisdiction: "us.fed.cir11"
      prob: 1.0
      n_cases: 100
      cite: ["11th Cir."]
    }
    sublemma sl_inherited {
      prob: 1.0
      n_cases: 100
      cite: ["SCOTUS"]
    }
    rule r {
      jurisdiction: "us.const"
      when: sl_explicit and sl_inherited
      yields: reversed
      cite: ["U.S. Const."]
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(prog, n_epistemic=10, n_aleatoric=20, seed=1, compute_trajectory=False, compute_sensitivity=False)
    sl_map = {s.name: s for s in res.sublemma_stats}
    assert sl_map["sl_explicit"].jurisdiction == "us.fed.cir11"
    assert sl_map["sl_inherited"].jurisdiction == "us.supreme"
    assert res.provenance[0].jurisdiction == "us.const"
    d = res.to_dict()
    assert d["sublemma_stats"][0]["jurisdiction"] == "us.fed.cir11"
    assert d["provenance"][0]["jurisdiction"] == "us.const"


def test_gaussian_copula_preserves_marginals_and_shifts_joint_probability():
    """Positive rho preserves marginal pass rates of A and B while strictly increasing P(A and B)."""
    def run_with_rho(rho_clause: str):
        src = f"""
        domain CopulaTest {{
          outcomes: [both_pass, fail]
          default_outcome: fail
        }}
        sublemma a {{ prob: 0.5 n_cases: 5000 cite: ["A"] }}
        sublemma b {{ prob: 0.5 n_cases: 5000 cite: ["B"] }}
        {rho_clause}
        rule gate {{
          when: a and b
          yields: both_pass
          cite: ["R"]
        }}
        """
        prog = parse_lex(src)
        return evaluate_scenario(
            prog, n_epistemic=30, n_aleatoric=300, seed=19,
            compute_trajectory=False, compute_sensitivity=False
        )

    res_indep = run_with_rho("")
    res_pos = run_with_rho('correlate { a, b, rho: 0.70, cite: ["Rosales-Mireles"] }')
    res_neg = run_with_rho('correlate { a, b, rho: -0.70, cite: ["Neg"] }')

    # Marginals preserved at ~0.50 in all cases
    for res in (res_indep, res_pos, res_neg):
        sl_map = {s.name: s.pass_rate for s in res.sublemma_stats}
        assert abs(sl_map["a"] - 0.5) < 0.03
        assert abs(sl_map["b"] - 0.5) < 0.03

    p_indep = next(o.mean for o in res_indep.outcomes if o.outcome == "both_pass")
    p_pos = next(o.mean for o in res_pos.outcomes if o.outcome == "both_pass")
    p_neg = next(o.mean for o in res_neg.outcomes if o.outcome == "both_pass")

    assert abs(p_indep - 0.25) < 0.03
    assert p_pos > p_indep + 0.09  # theoretical ~0.373 for rho=0.70
    assert p_neg < p_indep - 0.09  # theoretical ~0.127 for rho=-0.70


def test_sublemma_calibration_status_prior_only_preliminary_calibrated():
    src = """
    domain CalStatus {
      outcomes: [win, lose]
      default_outcome: lose
    }
    sublemma uncalibrated { prob: 0.6 n_cases: 0 cite: ["C1"] }
    sublemma prelim { prob: 0.6 n_cases: 5 cite: ["C2"] }
    sublemma cal { prob: 0.6 n_cases: 12 cite: ["C3"] }
    rule gate {
      when: uncalibrated and prelim and cal
      yields: win
      cite: ["R1"]
    }
    """
    prog = parse_lex(src)
    res = evaluate_scenario(
        prog, n_epistemic=40, n_aleatoric=100, seed=42,
        compute_trajectory=False, compute_sensitivity=False
    )
    st = {s.name: s for s in res.sublemma_stats}
    assert st["uncalibrated"].calibration_status == "prior_only"
    assert st["prelim"].calibration_status == "preliminary"
    assert st["cal"].calibration_status == "calibrated"
    # prior_only (n=0 -> wide spread) must have wider CI than calibrated (n=12)
    assert (st["uncalibrated"].ci_high - st["uncalibrated"].ci_low) > (st["cal"].ci_high - st["cal"].ci_low)

    d = res.to_dict()
    statuses = {s["name"]: s["calibration_status"] for s in d["sublemma_stats"]}
    assert statuses == {"uncalibrated": "prior_only", "prelim": "preliminary", "cal": "calibrated"}


def test_temporal_effective_dates_as_of_filtering():
    """Rules and sublemmas outside the as_of date window are skipped cleanly."""
    src = """
    domain TemporalRegime {
      jurisdiction: "us.fl.stat"
      outcomes: [barred_modified, reduced_pure]
      default_outcome: reduced_pure
    }
    fact fault_over_50: bool ~ bernoulli(1.0)

    sublemma hb837_in_effect {
      expr: true
      effective_from: "2023-03-24"
      cite: ["Fla. Stat. § 768.81(6)"]
    }

    rule hb837_bar {
      when: fault_over_50 and hb837_in_effect
      priority: 10
      effective_from: "2023-03-24"
      yields: barred_modified
      cite: ["Fla. Stat. § 768.81(6)"]
    }

    rule pre_hb837_pure {
      when: fault_over_50
      priority: 5
      effective_until: "2023-03-23"
      yields: reduced_pure
      cite: ["Hoffman v. Jones, 280 So. 2d 431, 438 (Fla. 1973)"]
    }

    scenario "PreReform" {
      as_of: "2023-03-01"
      observe: { fault_over_50 = true }
    }
    """
    prog = parse_lex(src)

    # Pre-reform (from scenario.as_of): hb837_in_effect is inactive (false) & hb837_bar is skipped
    res_pre = evaluate_scenario(
        prog, prog.scenarios[0], n_epistemic=10, n_aleatoric=50, seed=1,
        compute_trajectory=False, compute_sensitivity=False
    )
    assert res_pre.as_of == "2023-03-01"
    assert res_pre.to_dict()["as_of"] == "2023-03-01"
    assert next(o.mean for o in res_pre.outcomes if o.outcome == "reduced_pure") == 1.0
    assert next(o.mean for o in res_pre.outcomes if o.outcome == "barred_modified") == 0.0
    assert res_pre.sublemma_stats[0].pass_rate == 0.0

    # Post-reform (via as_of kwarg overriding scenario): hb837_in_effect & hb837_bar active
    res_post = evaluate_scenario(
        prog, prog.scenarios[0], as_of="2023-04-01", n_epistemic=10, n_aleatoric=50, seed=1,
        compute_trajectory=False, compute_sensitivity=False
    )
    assert res_post.as_of == "2023-04-01"
    assert next(o.mean for o in res_post.outcomes if o.outcome == "barred_modified") == 1.0
    assert next(o.mean for o in res_post.outcomes if o.outcome == "reduced_pure") == 0.0
    assert res_post.sublemma_stats[0].pass_rate == 1.0
