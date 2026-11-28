from pathlib import Path

import pytest

from lexprob.engine import evaluate_scenario
from lexprob.parser import load_lex_file
from lexprob.site import collect_audit_entries
from lexprob.verifier import verify_program


MODEL = Path(__file__).resolve().parents[2] / "domains/civpro/us_fed_cir9/vess.lex"


@pytest.fixture
def program():
    return load_lex_file(MODEL)


def test_vess_authority_and_uncalibrated_leaves(program):
    assert not verify_program(program).diagnostics
    assert all(row["status"] == "GROUNDED" for row in collect_audit_entries(program))
    assert all(rule.prob is None and rule.weigh is None for rule in program.rules)
    assert all(sl.n_cases == 0 for sl in program.sublemmas if sl.expr is None)
    assert "plausible_entitlement" not in {sl.name for sl in program.sublemmas}


@pytest.mark.parametrize("scenario, changes, moves, outcome, funding, warning", [
    ("Novartis", {}, None, "independent_allegations_survive_rule_8_undecided", True, True),
    ("American Psychiatric Association", {}, None, "insufficient_under_rule_9b", False, False),
    ("Novartis alternative reading", {}, None, "insufficient_under_rule_9b", False, False),
    ("Novartis", {"funding_read_independently": False}, None,
     "independent_allegations_survive_rule_8_undecided", False, True),
    ("Novartis", {"warning_read_independently": False}, None,
     "independent_allegations_survive_rule_8_undecided", True, False),
    ("Novartis", {}, ["challenge_fraud_averments", "file_sufficiency_motion"],
     "assess_remainder_under_rule_8", True, True),
    ("Novartis", {}, ["file_sufficiency_motion"], "outside_review", True, True),
    ("American Psychiatric Association", {"fraud_particular": True}, None,
     "fraud_averments_clear_rule_9b", False, False),
])
def test_which_allegations_remain(program, scenario, changes, moves, outcome, funding, warning):
    result = evaluate_scenario(program, program.scenario_map()[scenario], observations=changes,
                               moves=moves, n_epistemic=2, n_aleatoric=4,
                               compute_sensitivity=False, compute_trajectory=False)
    assert {o.outcome for o in result.outcomes if o.mean == 1} == {outcome}
    rates = {sl.name: sl.pass_rate for sl in result.sublemma_stats}
    assert rates["independent_funding_omission"] == funding
    assert rates["independent_warning_omission"] == warning
