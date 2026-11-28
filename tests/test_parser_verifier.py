"""Tests for the .lex lexer, parser, and static verifier."""

import pytest

from lexprob.parser import ParseError, load_lex_file, parse_lex
from lexprob.verifier import verify_program


VALID_PROGRAM = """
domain MiniAppeal {
  description: "Minimal appellate test domain"
  outcomes: [reversed, affirmed, dismissed]
  default_outcome: affirmed
}

fact error_occurred: bool ~ bernoulli(0.8)
fact prejudice: float ~ beta(2, 2)
state preserved: bool = false

move object_at_trial {
  actor: appellant
  sets: { preserved = true }
  cite: "Fed. R. Evid. 103"
}

rule structural overrides harmless {
  when: error_occurred and preserved and prejudice > 0.95
  yields: reversed
  n_cases: 5
  cite: "Fulminante"
}

rule harmless {
  when: error_occurred and preserved
  weigh: {
    2.0 * prejudice,
    bias: -1.0
  } -> logistic -> yields: reversed else: affirmed
  n_cases: 10
  cite: "Kotteakos"
}

rule jurisdictional {
  when: not error_occurred
  yields: dismissed
  n_cases: 3
  cite: "Steel Co."
}

scenario "Basic" {
  observe: { error_occurred = true, prejudice = 0.7 }
  moves: [object_at_trial]
}
"""


def test_parse_and_verify_valid_program():
    prog = parse_lex(VALID_PROGRAM)
    assert prog.domain is not None
    assert prog.domain.name == "MiniAppeal"
    assert len(prog.facts) == 2
    assert len(prog.moves) == 1
    assert len(prog.rules) == 3
    vr = verify_program(prog)
    assert vr.ok, [str(d) for d in vr.diagnostics]
    assert len(vr.warnings) == 0


def test_detects_override_cycle():
    src = """
    domain CycleTest { outcomes: [a, b] }
    fact x: bool ~ bernoulli(0.5)
    rule r1 overrides r2 { when: x yields: a cite: "C1" }
    rule r2 overrides r1 { when: x yields: b cite: "C2" }
    """
    vr = verify_program(parse_lex(src))
    assert not vr.ok
    assert any(d.code == "E046" for d in vr.errors)


def test_detects_fact_mutation_by_move():
    src = """
    domain MutTest { outcomes: [a] }
    fact x: bool ~ bernoulli(0.5)
    move bad_move { sets: { x = true } }
    rule r1 { when: x yields: a cite: "C1" }
    """
    vr = verify_program(parse_lex(src))
    assert not vr.ok
    assert any(d.code == "E030" for d in vr.errors)


def test_detects_type_and_distribution_errors():
    src = """
    domain BadDist { outcomes: [a] }
    fact x: bool ~ beta(2, 2)
    fact p: bool ~ bernoulli(1.5)
    rule r1 { when: x + 1 yields: a cite: "C1" }
    """
    vr = verify_program(parse_lex(src))
    assert not vr.ok
    codes = {d.code for d in vr.errors}
    assert "E020" in codes
    assert "E021" in codes
    assert "E040" in codes


def test_warns_on_unreachable_outcome_and_missing_citation():
    src = """
    domain WarnTest { outcomes: [a, orphan_outcome] }
    fact x: bool ~ bernoulli(0.5)
    rule r1 { when: x yields: a }
    """
    vr = verify_program(parse_lex(src))
    assert vr.ok
    wcodes = {d.code for d in vr.warnings}
    assert "W001" in wcodes  # missing citation
    assert "W002" in wcodes  # unreachable outcome


def test_parse_error_reports_line():
    with pytest.raises(ParseError) as exc_info:
        parse_lex("domain Broken {\n  outcomes: [a, b\n}")
    assert "line" in str(exc_info.value)


def test_sublemma_parsing_and_verification():
    src = """
    domain PlainError {
      outcomes: [reversed_remanded, affirmed]
      default_outcome: affirmed
    }

    fact error_occurred: bool ~ bernoulli(0.9)
    fact record_strength: float ~ beta(3, 2)
    state preserved: bool = false

    sublemma error_is_plain {
      description: "Whether the error was clear or obvious under settled law."
      prob: 0.65
      n_cases: 12
      cite: ["United States v. Olano, 507 U.S. 725, 734 (1993)"]
    }

    sublemma affects_substantial_rights {
      description: "Reasonable probability of a different outcome."
      weigh: {
        2.5 * record_strength,
        0.5 * error_is_plain,
        bias: -1.0
      } -> logistic
      n_cases: 15
      cite: ["United States v. Dominguez Benitez, 542 U.S. 74 (2004)"]
    }

    sublemma plain_and_prejudicial {
      expr: error_is_plain and affects_substantial_rights
      cite: ["Olano"]
    }

    rule plain_error_reversal {
      when: error_occurred and not preserved and plain_and_prejudicial
      yields: reversed_remanded
      cite: ["Fed. R. Crim. P. 52(b)"]
    }

    scenario "Overrides" {
      observe: {
        error_occurred = true,
        error_is_plain = true,
        affects_substantial_rights ~ bernoulli(0.9)
      }
    }
    """
    prog = parse_lex(src)
    assert len(prog.sublemmas) == 3
    assert prog.sublemmas[0].name == "error_is_plain"
    assert prog.sublemmas[0].prob == 0.65
    assert prog.sublemmas[0].n_cases == 12
    assert prog.sublemmas[1].weigh is not None
    assert len(prog.sublemmas[1].weigh.terms) == 2
    assert prog.sublemmas[2].expr is not None

    vr = verify_program(prog)
    assert vr.ok, [str(d) for d in vr.diagnostics]
    assert len(vr.warnings) == 0


def test_sublemma_static_errors_and_warnings():
    src = """
    domain BadSublemmas { outcomes: [yes, no] default_outcome: no }
    fact cat: enum ~ categorical("a": 0.5, "b": 0.5)
    fact x: float ~ beta(2, 2)

    sublemma bad_prob {
      prob: 1.5
      n_cases: -1
    }

    sublemma bad_prob {
      prob: 0.5
      cite: "Dup"
    }

    sublemma bad_weigh {
      weigh: { 1.0 * cat, bias: 0.0 } -> logistic
      cite: "C1"
    }

    sublemma bad_expr {
      expr: x + 1.0
      cite: "C2"
    }

    sublemma empty_mode {
      cite: "C3"
    }

    sublemma forward_ref {
      expr: later_sublemma
      cite: "C4"
    }

    sublemma later_sublemma {
      prob: 0.5
      cite: "C5"
    }

    rule r { when: later_sublemma yields: yes cite: "R1" }
    """
    vr = verify_program(parse_lex(src))
    assert not vr.ok
    ecodes = {d.code for d in vr.errors}
    wcodes = {d.code for d in vr.warnings}
    assert "E042" in ecodes  # prob out of [0, 1]
    assert "E043" in ecodes  # n_cases < 1
    assert "E005" in ecodes  # duplicate sublemma
    assert "E044" in ecodes  # enum in weigh term
    assert "E061" in ecodes  # non-bool expr
    assert "E060" in ecodes  # missing prob/weigh/expr
    assert "E010" in ecodes  # forward reference to later_sublemma
    assert "W001" in wcodes  # missing citation on bad_prob


def test_disallow_mutating_sublemma_in_move_or_rule():
    src = """
    domain MutSublemma { outcomes: [a, b] default_outcome: b }
    sublemma sl { prob: 0.5 cite: "C1" }
    move m { sets: { sl = true } }
    rule r {
      when: sl
      sets: { sl = false }
      yields: a
      cite: "C2"
    }
    """
    vr = verify_program(parse_lex(src))
    assert not vr.ok
    e030 = [d for d in vr.errors if d.code == "E030"]
    assert len(e030) == 2


def test_unicode_escape_decoding_in_strings():
    src = r"""
    domain UnicodeTest {
      outcomes: [a]
      jurisdiction: "us.fl.supreme"
    }
    fact x: bool ~ bernoulli(0.5)
    rule r {
      when: x
      yields: a
      cite: ["U.C.C. \u00a7 2-302(1)"]
    }
    """
    prog = parse_lex(src)
    assert prog.rules[0].cites == ["U.C.C. § 2-302(1)"]
    assert prog.domain is not None
    assert prog.domain.jurisdiction == "us.fl.supreme"


def test_jurisdiction_lex_superior_e047():
    """Lower-court rules cannot override binding higher-court rules (E047), while higher-over-lower and state-over-Restatement are allowed."""
    illegal_src = """
    domain BadSupremacy {
      outcomes: [a, b]
      default_outcome: b
    }
    fact x: bool ~ bernoulli(0.5)

    rule scotus_rule {
      jurisdiction: "us.supreme"
      when: x
      yields: a
      cite: ["SCOTUS"]
    }
    rule cir11_rule overrides scotus_rule {
      jurisdiction: "us.fed.cir11"
      when: x
      yields: b
      cite: ["11th Cir."]
    }
    rule dist_rule overrides cir11_rule {
      jurisdiction: "us.fed.dist"
      when: x
      yields: b
      cite: ["S.D. Fla."]
    }
    rule fl_supreme_rule {
      jurisdiction: "us.fl.supreme"
      when: x
      yields: a
      cite: ["Fla."]
    }
    rule fl_dca_rule overrides fl_supreme_rule {
      jurisdiction: "us.fl.dca"
      when: x
      yields: b
      cite: ["Fla. 3d DCA"]
    }
    """
    vr_bad = verify_program(parse_lex(illegal_src))
    assert not vr_bad.ok
    e047 = [d for d in vr_bad.errors if d.code == "E047"]
    assert len(e047) == 3

    legal_src = """
    domain GoodSupremacy {
      outcomes: [a, b]
      default_outcome: b
      jurisdiction: "us.fl.supreme"
    }
    fact x: bool ~ bernoulli(0.5)
    state s: bool = false

    move m {
      jurisdiction: "us.fl.trial"
      sets: { s = true }
      cite: ["Fla. R. Civ. P. 1.110"]
    }
    sublemma sl {
      jurisdiction: "us.fl.dca"
      prob: 0.6
      cite: ["Fla. 3d DCA"]
    }
    rule restatement_rule {
      jurisdiction: "model.restatement"
      when: x
      yields: b
      cite: ["Restatement (Second) of Contracts § 90"]
    }
    rule fl_supreme_override overrides restatement_rule {
      jurisdiction: "us.fl.supreme"
      when: x and sl
      yields: a
      cite: ["Fla. Sup. Ct."]
    }
    rule scotus_override overrides fl_supreme_override {
      jurisdiction: "us.supreme"
      when: x and s
      yields: a
      cite: ["U.S. Const."]
    }
    rule cir11_state_law overrides fl_supreme_override {
      jurisdiction: "us.fed.cir11"
      when: x
      yields: b
      cite: ["11th Cir. Erie"]
    }
    """
    prog_good = parse_lex(legal_src)
    assert prog_good.moves[0].jurisdiction == "us.fl.trial"
    assert prog_good.sublemmas[0].jurisdiction == "us.fl.dca"
    vr_good = verify_program(prog_good)
    assert vr_good.ok, [str(d) for d in vr_good.diagnostics]


def test_extends_merge_cycle_and_cross_file_e047(tmp_path):
    base = tmp_path / "base.lex"
    base.write_text(
        """
        domain BaseAppellate {
          description: "SCOTUS base"
          jurisdiction: "us.supreme"
          outcomes: [reversed, affirmed]
          default_outcome: affirmed
        }
        fact err: bool ~ bernoulli(0.8)
        state waived: bool = false
        sublemma plain { prob: 0.6 n_cases: 10 cite: ["Olano"] }
        rule scotus_reversal {
          when: err and not waived and plain
          yields: reversed
          cite: ["Olano"]
        }
        scenario "Shared" { observe: { err = true } }
        """,
        encoding="utf-8",
    )

    child = tmp_path / "cir11.lex"
    child.write_text(
        """
        domain EleventhCircuit extends "base.lex" {
          description: "11th Cir overlay"
          jurisdiction: "us.fed.cir11"
          outcomes: [abandoned]
        }
        move perfunctory_mention {
          jurisdiction: "us.fed.cir11"
          sets: { waived = true }
          cite: ["Sapuppo, 739 F.3d 678"]
        }
        rule cir11_abandonment {
          jurisdiction: "us.fed.cir11"
          when: waived
          priority: 20
          yields: abandoned
          cite: ["Sapuppo, 739 F.3d 678"]
        }
        scenario "Shared" { observe: { err = false } }
        scenario "Cir11Only" { moves: [perfunctory_mention] }
        """,
        encoding="utf-8",
    )

    merged = load_lex_file(child)
    assert merged.domain is not None
    assert merged.domain.name == "EleventhCircuit"
    assert merged.domain.jurisdiction == "us.fed.cir11"
    assert merged.domain.outcomes == ["reversed", "affirmed", "abandoned"]
    assert merged.domain.default_outcome == "affirmed"
    assert len(merged.moves) == 1
    assert len(merged.rules) == 2
    assert len(merged.scenarios) == 2
    shared = next(s for s in merged.scenarios if s.name == "Shared")
    assert shared.observations[0].value is False
    vr = verify_program(merged)
    assert vr.ok, [str(d) for d in vr.diagnostics]

    # Illegal cross-file override: child us.fed.cir11 overriding parent us.supreme rule -> E047
    illegal_child = tmp_path / "illegal_cir11.lex"
    illegal_child.write_text(
        """
        domain IllegalCir11 extends "base.lex" {
          jurisdiction: "us.fed.cir11"
        }
        rule bad_override overrides scotus_reversal {
          when: err
          yields: affirmed
          cite: ["11th Cir."]
        }
        """,
        encoding="utf-8",
    )
    vr_bad = verify_program(load_lex_file(illegal_child))
    assert not vr_bad.ok
    assert any(d.code == "E047" for d in vr_bad.errors)

    # Circular extends chain raises ParseError
    cyc_a = tmp_path / "cyc_a.lex"
    cyc_b = tmp_path / "cyc_b.lex"
    cyc_a.write_text('domain A extends "cyc_b.lex" { outcomes: [x] }', encoding="utf-8")
    cyc_b.write_text('domain B extends "cyc_a.lex" { outcomes: [x] }', encoding="utf-8")
    with pytest.raises(ParseError, match="Circular extends"):
        load_lex_file(cyc_a)


def test_correlate_parsing_and_verification_errors():
    valid_src = """
    domain CorrValid { outcomes: [win, lose] default_outcome: lose }
    sublemma a { prob: 0.5 cite: ["C1"] }
    sublemma b { prob: 0.5 cite: ["C2"] }
    correlate { a, b, rho: 0.60, cite: ["Rosales-Mireles v. United States, 585 U.S. 129 (2018)"] }
    rule r { when: a and b yields: win cite: ["R1"] }
    """
    prog = parse_lex(valid_src)
    assert len(prog.correlations) == 1
    assert prog.correlations[0].left == "a"
    assert prog.correlations[0].right == "b"
    assert prog.correlations[0].rho == 0.60
    vr = verify_program(prog)
    assert vr.ok, [str(d) for d in vr.diagnostics]

    bad_src = """
    domain CorrBad { outcomes: [win, lose] default_outcome: lose }
    sublemma a { prob: 0.5 cite: ["C1"] }
    correlate { a, missing_sl, rho: 1.2 }
    correlate { a, a, rho: 0.5 }
    rule r { when: a yields: win cite: ["R1"] }
    """
    vr_bad = verify_program(parse_lex(bad_src))
    assert not vr_bad.ok
    ecodes = {d.code for d in vr_bad.errors}
    assert "E062" in ecodes
    assert "E063" in ecodes


def test_n_cases_zero_and_metadata_fields():
    src = """
    domain FloridaTorts {
      jurisdiction: "us.fl.supreme"
      outcomes: [liable, not_liable]
      default_outcome: not_liable
    }
    sublemma breach_of_duty {
      prob: 0.5
      n_cases: 0
      decider: "jury"
      quote: "The question of breach is ordinarily one for the jury."
      source_url: "https://www.courtlistener.com/opinion/example/"
      cite: ["McCain v. Fla. Power Corp., 593 So. 2d 500, 504 (Fla. 1992)"]
    }
    rule negligence_gate {
      when: breach_of_duty
      yields: liable
      n_cases: 0
      decider: judge
      quote: "Duty is a minimal threshold legal requirement."
      source_url: "https://www.courtlistener.com/opinion/example2/"
      cite: ["McCain v. Fla. Power Corp., 593 So. 2d 500, 502 (Fla. 1992)"]
    }
    """
    prog = parse_lex(src)
    assert prog.domain is not None
    assert prog.domain.law_type == "state"  # auto-inferred from us.fl.supreme
    assert prog.sublemmas[0].n_cases == 0
    assert prog.sublemmas[0].decider == "jury"
    assert "ordinarily one for the jury" in prog.sublemmas[0].quote
    assert prog.sublemmas[0].source_url.startswith("https://")
    assert prog.rules[0].n_cases == 0
    assert prog.rules[0].decider == "judge"

    vr = verify_program(prog)
    assert vr.ok, [str(d) for d in vr.diagnostics]
    assert len(vr.warnings) == 0


def test_erie_state_law_supremacy_and_state_statutes():
    # On state law (auto-inferred from us.fl.supreme), state supreme court is NOT outranked by SCOTUS,
    # and enacted state statute (us.fl.stat) outranks state supreme court common law.
    state_ok = """
    domain FloridaStateLaw {
      jurisdiction: "us.fl.supreme"
      outcomes: [a, b]
      default_outcome: b
    }
    fact x: bool ~ bernoulli(0.5)
    rule scotus_dicta {
      jurisdiction: "us.supreme"
      when: x
      yields: b
      cite: ["SCOTUS Dicta"]
    }
    rule fl_supreme_rule overrides scotus_dicta {
      jurisdiction: "us.fl.supreme"
      when: x
      yields: a
      cite: ["Fla. Sup. Ct."]
    }
    rule fl_statute_rule overrides fl_supreme_rule {
      jurisdiction: "us.fl.stat"
      when: x
      yields: a
      cite: ["Fla. Stat. § 768.81(6)"]
    }
    """
    vr_ok = verify_program(parse_lex(state_ok))
    assert vr_ok.ok, [str(d) for d in vr_ok.diagnostics]

    # State supreme court overriding enacted state statute -> E047!
    statute_violation = """
    domain FloridaStatViolation {
      jurisdiction: "us.fl.supreme"
      outcomes: [a, b]
      default_outcome: b
    }
    fact x: bool ~ bernoulli(0.5)
    rule fl_statute {
      jurisdiction: "us.fl.stat"
      when: x
      yields: b
      cite: ["Fla. Stat. § 768.81(6)"]
    }
    rule fl_court_override overrides fl_statute {
      jurisdiction: "us.fl.supreme"
      when: x
      yields: a
      cite: ["Fla. Sup. Ct."]
    }
    """
    vr_stat = verify_program(parse_lex(statute_violation))
    assert not vr_stat.ok
    assert any(d.code == "E047" for d in vr_stat.errors)

    # On federal law, state supreme court overriding SCOTUS -> E047!
    fed_violation = """
    domain FederalQuestion {
      jurisdiction: "us.fl.supreme"
      law_type: "federal"
      outcomes: [a, b]
      default_outcome: b
    }
    fact x: bool ~ bernoulli(0.5)
    rule scotus_rule {
      jurisdiction: "us.supreme"
      when: x
      yields: b
      cite: ["SCOTUS"]
    }
    rule fl_override overrides scotus_rule {
      jurisdiction: "us.fl.supreme"
      when: x
      yields: a
      cite: ["Fla. Sup. Ct."]
    }
    """
    vr_fed = verify_program(parse_lex(fed_violation))
    assert not vr_fed.ok
    assert any(d.code == "E047" for d in vr_fed.errors)


def test_unranked_rule_collision_w004():
    # Two rules sharing priority 0 with no overrides and compatible when -> W004
    collide_src = """
    domain Collide { outcomes: [a, b] default_outcome: b }
    fact x: bool ~ bernoulli(0.5)
    fact y: bool ~ bernoulli(0.5)
    rule r1 { when: x yields: a cite: ["C1"] }
    rule r2 { when: y yields: b cite: ["C2"] }
    """
    vr_col = verify_program(parse_lex(collide_src))
    assert vr_col.ok
    assert any(d.code == "W004" for d in vr_col.warnings)

    # Contradictory when (x vs not x, or enum == "a" vs enum == "b") -> NO W004
    clean_src = """
    domain Disjoint { outcomes: [a, b] default_outcome: b }
    fact x: bool ~ bernoulli(0.5)
    fact kind: enum ~ categorical("alpha": 0.5, "beta": 0.5)
    rule r1 { when: x and kind == "alpha" yields: a cite: ["C1"] }
    rule r2 { when: x and kind == "beta" yields: b cite: ["C2"] }
    rule r3 { when: not x yields: b cite: ["C3"] }
    """
    vr_clean = verify_program(parse_lex(clean_src))
    assert vr_clean.ok
    assert not any(d.code == "W004" for d in vr_clean.warnings)


def test_temporal_effective_dates_parsing_and_e064():
    valid_src = """
    domain FloridaHB837 {
      jurisdiction: "us.fl.stat"
      outcomes: [barred, reduced]
      default_outcome: reduced
    }
    fact fault_over_50: bool ~ bernoulli(0.5)
    sublemma post_hb837_gate {
      prob: 1.0
      effective_from: "2023-03-24"
      cite: ["Fla. Stat. § 768.81(6)"]
    }
    rule modified_comparative_bar {
      when: fault_over_50 and post_hb837_gate
      effective_from: "2023-03-24"
      yields: barred
      cite: ["Fla. Stat. § 768.81(6)"]
    }
    rule pure_comparative_legacy {
      when: fault_over_50
      effective_until: "2023-03-23"
      yields: reduced
      cite: ["Hoffman v. Jones, 280 So. 2d 431, 438 (Fla. 1973)"]
    }
    scenario "PreHB837" {
      as_of: "2023-03-01"
      observe: { fault_over_50 = true }
    }
    """
    prog = parse_lex(valid_src)
    assert prog.sublemmas[0].effective_from == "2023-03-24"
    assert prog.rules[0].effective_from == "2023-03-24"
    assert prog.rules[1].effective_until == "2023-03-23"
    assert prog.scenarios[0].as_of == "2023-03-01"
    vr = verify_program(prog)
    assert vr.ok, [str(d) for d in vr.diagnostics]

    bad_src = """
    domain BadDates { outcomes: [a, b] default_outcome: b }
    sublemma sl_bad {
      prob: 0.5
      effective_from: "2024-05-01"
      effective_until: "2023-01-01"
      cite: ["C1"]
    }
    rule r_bad {
      when: sl_bad
      effective_from: "2023-13-45"
      yields: a
      cite: ["C2"]
    }
    scenario "BadAsOf" {
      as_of: "2023-1-1"
    }
    """
    vr_bad = verify_program(parse_lex(bad_src))
    assert not vr_bad.ok
    e064 = [d for d in vr_bad.errors if d.code == "E064"]
    assert len(e064) == 3
