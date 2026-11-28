"""Pleading doctrine invariants and opinion calibration provenance."""

from itertools import product
from pathlib import Path

import pytest

from lexprob.domains import get_domain_pack
from lexprob.engine import evaluate_scenario
from lexprob.parser import parse_lex
from lexprob.site import collect_audit_entries
from lexprob.verifier import verify_program


@pytest.fixture
def program():
    return parse_lex(get_domain_pack("civpro_12b6").compile_lex([]))


def test_compiled_module_is_current_and_grounded(program):
    source = (Path(__file__).resolve().parents[1] / "domains" / "civpro_12b6.lex").read_text(
        encoding="utf-8"
    )
    assert source == get_domain_pack("civpro_12b6").compile_lex([])
    assert not verify_program(program).diagnostics
    rows = collect_audit_entries(program)
    assert len(rows) == 8
    assert all(row["grounded"] and row["jurisdiction"] == "us.supreme" for row in rows)
    assert all(rule.prob is None and rule.weigh is None for rule in program.rules)


def test_lower_court_cannot_override_supreme_court_pleading_gates():
    source = get_domain_pack("civpro_12b6").compile_lex([])
    conversion = source.index("rule rule_12d_conversion")
    lower_court = source[:conversion] + source[conversion:].replace(
        'jurisdiction: "us.supreme"', 'jurisdiction: "us.fed.cir7"', 1
    )
    errors = verify_program(parse_lex(lower_court)).errors
    assert [error.code for error in errors] == ["E047", "E047", "E047"]


@pytest.mark.parametrize("requires_particularity,plausible,particular", product((False, True), repeat=3))
def test_particularity_cannot_compensate_for_plausibility(
    program, requires_particularity, plausible, particular,
):
    if not plausible:
        expected = "insufficient_under_rule_8"
    elif requires_particularity and not particular:
        expected = "insufficient_under_rule_9b"
    else:
        expected = "sufficiently_pleaded"
    result = evaluate_scenario(
        program,
        observations={
            "requires_particularity": requires_particularity,
            "plausible_entitlement": plausible,
            "particular_circumstances": particular,
        },
        moves=["file_motion_to_dismiss"],
        n_epistemic=2,
        n_aleatoric=4,
    )
    assert {outcome.outcome: outcome.mean for outcome in result.outcomes}[expected] == 1.0


@pytest.mark.parametrize(("moves", "expected"), [
    ([], "outside_pleading_review"),
    (["accept_outside_material"], "outside_pleading_review"),
    (["file_motion_to_dismiss", "accept_outside_material"], "converted_to_summary_judgment"),
])
def test_scope_and_conversion_do_not_depend_on_leaf_draws(program, moves, expected):
    result = evaluate_scenario(program, moves=moves, n_epistemic=2, n_aleatoric=4)
    assert {outcome.outcome: outcome.mean for outcome in result.outcomes}[expected] == 1.0


def test_calibration_counts_separate_prongs_and_ignores_abstentions(program):
    leaves = {leaf.name: leaf for leaf in program.sublemmas}
    assert leaves["plausible_entitlement"].n_cases == 6
    assert leaves["plausible_entitlement"].prob == pytest.approx(2 / 6)
    assert leaves["particular_circumstances"].n_cases == 6
    assert leaves["particular_circumstances"].prob == 0.5

    pack = get_domain_pack("civpro_12b6")
    duplicate = pack.extract_offline(
        "Citation: Swanson v. Citibank, N.A., 614 F.3d 400, 403 (7th Cir. 2010)\n"
        "plausible_entitlement: failed\n",
        "duplicate.txt",
    )
    unlabeled = pack.extract_offline("The court notes Rule 9(b).", "unlabeled.txt")
    assert not unlabeled.sublemmas

    additional_vote = pack.parse_decision_answers(
        {"plausible_entitlement": {"choice": "satisfied"},
         "particular_circumstances": {"choice": "undecided"}},
        "test_fixture.txt",
        citation="Test Fixture v. Test Party, 1 F.4th 200, 205 (2d Cir. 2021)",
    )
    assert additional_vote.sublemmas == {"plausible_entitlement": True}
    updated = parse_lex(pack.compile_lex([duplicate, unlabeled, additional_vote]))
    leaves = {leaf.name: leaf for leaf in updated.sublemmas}
    assert leaves["plausible_entitlement"].n_cases == 7
    assert leaves["plausible_entitlement"].prob == pytest.approx(3 / 7)
    assert leaves["particular_circumstances"].n_cases == 6
