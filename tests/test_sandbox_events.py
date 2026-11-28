import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from lexprob.cli import main
from lexprob.site import build_site

ROOT = Path(__file__).resolve().parents[1]
VESS = ROOT / "domains/civpro/us_fed_cir9/vess.lex"
PLEADING = ROOT / "domains/civpro_12b6.lex"
RUNNER = Path(__file__).with_name("sandbox_runner.js")
DRAW_ARGS = ["--epistemic", "2", "--aleatoric", "4"]


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sandbox")
    pleading = folder / PLEADING.name
    pleading.write_text(PLEADING.read_text().replace("requires_particularity = false }",
                                                     "requires_particularity = false, plausible_entitlement = true }"))
    build_site(folder, [VESS, pleading], epistemic=2, aleatoric=4)
    return folder


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js runs the generated browser code")
@pytest.mark.parametrize("model, scenario, page, edit", [
    (VESS, "Novartis", "vess.html", ""),
    (VESS, "American Psychiatric Association", "vess--scenario-2.html", ""),
    (VESS, "Novartis alternative reading", "vess--scenario-3.html", ""),
    (PLEADING, "ordinary_claim", "civilpleading--scenario-2.html", "reverse"),
    (PLEADING, "ordinary_claim", "civilpleading--scenario-2.html", "retry"),
])
def test_cli_report_and_site_agree(pages, tmp_path, capsys, model, scenario, page, edit):
    if edit:
        model = pages / model.name
    args = [str(model), "-s", scenario, *DRAW_ARGS]
    moves = ["accept_outside_material", "file_motion_to_dismiss", "accept_outside_material"]
    if edit == "reverse":
        moves.pop()
    run_args = ["-m", ",".join(moves)] if edit else []
    assert main(["run", *args, *run_args, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert main(["run", *args, *run_args]) == 0
    human = capsys.readouterr().out

    trace = result["event_trace"]
    if edit == "reverse":
        assert [event["applied"] for event in trace] == [False, True]
        assert trace[-1]["after"]["outside_material_considered"] is False
    if edit == "retry":
        assert [event["applied"] for event in trace] == [False, True, True]
        assert trace[0]["before"] == trace[0]["after"] == trace[1]["before"]
        assert trace[1]["after"] == trace[2]["before"]
        assert trace[2]["after"]["outside_material_considered"] is True

    report = tmp_path / "report.html"
    assert main(["report", *args, "-o", str(report)]) == 0
    for path in [report, pages / page]:
        output = subprocess.run(["node", str(RUNNER), str(path), edit],
                                check=True, capture_output=True, text=True)
        live = json.loads(output.stdout)
        assert len(live["trace"].splitlines()) == len(trace)
        for i, event in enumerate(trace, 1):
            status = "applied" if event["applied"] else "skipped"
            heading = f"{i}. {event['move']} — {status} (condition: {event['condition']})"
            before, after = [json.dumps(event[key], separators=(",", ":")) for key in ("before", "after")]
            assert heading in human and f"{before} → {after}" in human
            assert f"{heading} {before} → {after}" in live["trace"]
        for reason in result["provenance"]:
            assert reason["description"] in human and reason["description"] in live["reasons"]
        live_rates = dict(re.findall(r"<code>(\w+)</code>(?:(?!<code>).)*?dist-num[^>]*>([\d.]+)%",
                                     live["outcomes"], re.S))
        for outcome in result["outcomes"]:
            assert float(live_rates[outcome["outcome"]]) == 100 * outcome["mean"]
        for leaf in result["sublemma_stats"]:
            if leaf["calibration_status"] == "derived" and leaf["pass_rate"] == 1:
                assert leaf["description"] in human and leaf["description"] in live["reasons"]
