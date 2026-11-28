"""End-to-end CLI and interactive HTML report tests."""

import json
from pathlib import Path

from lexprob.cli import main


CORPUS_DIR = Path(__file__).resolve().parent.parent / "examples" / "appellate_corpus"


def test_cli_domains_command(capsys):
    rc = main(["domains"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "appellate" in out
    assert "contracts" in out

    rc = main(["domains", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    names = {d["name"] for d in data}
    assert {"appellate", "contracts"}.issubset(names)


def test_cli_ingest_check_run_report(tmp_path: Path, capsys):
    lex_path = tmp_path / "compiled.lex"
    rec_path = tmp_path / "records.json"
    html_path = tmp_path / "report.html"

    # 1. Ingest with explicit --pack appellate
    rc = main([
        "ingest", str(CORPUS_DIR),
        "-o", str(lex_path),
        "--pack", "appellate",
        "--records-json", str(rec_path),
    ])
    assert rc == 0
    assert lex_path.exists()
    assert rec_path.exists()

    # 2. Check
    rc = main(["check", str(lex_path)])
    assert rc == 0

    # 3. Run (JSON output with sublemma_stats)
    capsys.readouterr()
    rc = main([
        "run", str(lex_path),
        "-s", "Unpreserved Error Under Plain-Error Review (Olano)",
        "--epistemic", "15", "--aleatoric", "80", "--json",
    ])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["domain_name"] == "AppellateReview"
    assert abs(sum(o["mean"] for o in out["outcomes"]) - 1.0) < 1e-2
    assert len(out["trajectory"]) == 2
    assert len(out["sensitivity"]) > 0
    assert len(out["sublemma_stats"]) >= 3

    # 3b. Run (human-readable table output includes sublemma pass rates)
    capsys.readouterr()
    rc = main([
        "run", str(lex_path),
        "-s", "Unpreserved Error Under Plain-Error Review (Olano)",
        "--epistemic", "15", "--aleatoric", "80",
    ])
    assert rc == 0
    table_out = capsys.readouterr().out
    assert "Formal Skeleton — Sublemma Pass Rates" in table_out
    assert "error_is_plain" in table_out

    # 4. Report (HTML with Sublemma Pass Rates section & sandbox sublemma support)
    rc = main([
        "report", str(lex_path),
        "-o", str(html_path),
        "-s", "Unpreserved Error Under Plain-Error Review (Olano)",
        "--epistemic", "15", "--aleatoric", "80",
    ])
    assert rc == 0
    html_text = html_path.read_text(encoding="utf-8")
    assert "LexProb Probabilistic Legal Verification Report" in html_text
    assert "Formal Skeleton &mdash; Sublemma Pass Rates" in html_text
    assert "sublemmaOverride" in html_text
    assert "runSandbox()" in html_text

    # 5. Audit (table, markdown, and JSON)
    capsys.readouterr()
    rc = main(["audit", str(lex_path)])
    assert rc == 0
    audit_text = capsys.readouterr().out
    assert "Doctrinal & Calibration Audit" in audit_text
    assert "error_is_plain" in audit_text
    assert "Probabilistic Sublemma" in audit_text

    rc = main(["audit", str(lex_path), "--json"])
    assert rc == 0
    audit_json = json.loads(capsys.readouterr().out)
    assert audit_json["verified"] is True
    assert any(e["kind"] == "sublemma" and e["name"] == "error_is_plain" for e in audit_json["entries"])

    rc = main(["audit", str(lex_path), "--markdown"])
    assert rc == 0
    audit_md = capsys.readouterr().out
    assert "| Kind | Name | Jurisdiction | Rule Type / Layer |" in audit_md

    # 5b. Audit flags ungrounded & placeholder citations and returns exit code 1
    ungrounded_lex = tmp_path / "ungrounded.lex"
    ungrounded_lex.write_text(
        'domain Toy { outcomes: [yes, no] default_outcome: no }\n'
        'fact x: bool ~ bernoulli(0.5)\n'
        'rule r1 { when: x yields: yes ungrounded: true }\n',
        encoding="utf-8",
    )
    capsys.readouterr()
    rc = main(["audit", str(ungrounded_lex)])
    assert rc == 1
    ug_out = capsys.readouterr().out
    assert "UNGROUNDED [!]" in ug_out

    hyp_lex = tmp_path / "hypothetical.lex"
    hyp_lex.write_text(
        'domain ToyHyp { outcomes: [yes, no] default_outcome: no }\n'
        'fact x: bool ~ bernoulli(0.5)\n'
        'rule r1 { when: x yields: yes cite: ["Hypothetical"] }\n',
        encoding="utf-8",
    )
    capsys.readouterr()
    rc = main(["audit", str(hyp_lex)])
    assert rc == 1
    hyp_out = capsys.readouterr().out
    assert "UNGROUNDED [!]" in hyp_out

    unpinned_lex = tmp_path / "unpinned.lex"
    unpinned_lex.write_text(
        'domain ToyUnpinned { outcomes: [yes, no] default_outcome: no }\n'
        'fact x: bool ~ bernoulli(0.5)\n'
        'rule r1 { when: x yields: yes cite: ["Puckett v. United States, 556 U.S. 129 (2009)"] }\n',
        encoding="utf-8",
    )
    capsys.readouterr()
    rc = main(["audit", str(unpinned_lex)])
    assert rc == 1
    assert "MISSING_PINPOINT [!]" in capsys.readouterr().out

    # 5c. Report HTML sandbox iterates activeMoves in exact scenario order (not declaration order)
    assert "let activeMoves = [...PROGRAM.initial_moves];" in html_text
    assert "for (const mvName of activeMoves)" in html_text


def test_cli_build_site(tmp_path: Path, capsys):
    site_dir = tmp_path / "site"
    rc = main(["build-site", "-o", str(site_dir), "--epistemic", "10", "--aleatoric", "40"])
    assert rc == 0

    index_path = site_dir / "index.html"
    assert index_path.exists()
    assert (site_dir / "skill.md").exists()
    assert (site_dir / "tasks.json").exists()
    index_html = index_path.read_text(encoding="utf-8")
    assert "Public Formalization Scoreboard" in index_html
    assert "Donate an Agent to Formalize the Law" in index_html
    assert "Map of U.S. Law" in index_html
    assert "copyGlobalPrompt" in index_html
    assert "jumpToQueue" in index_html
    assert "skill.md" in index_html
    assert "tasks.json" in index_html
    assert "Jurisdictional Hierarchy Coverage" in index_html
    assert "appellate.html" in index_html
    assert "contracts.html" in index_html
    assert "torts.html" in index_html
    assert "civpro-12b6.html" in index_html
    assert (site_dir / "civpro-12b6.html").exists()

    app_page = site_dir / "appellate.html"
    con_page = site_dir / "contracts.html"
    assert app_page.exists()
    assert con_page.exists()
    assert (site_dir / "torts.html").exists()

    app_html = app_page.read_text(encoding="utf-8")
    assert "Doctrinal Dependency &amp; Jurisdiction Graph" in app_html
    assert "Doctrinal &amp; Calibration Audit Table" in app_html
    assert "selectGraphNode" in app_html
    assert "runSandbox()" in app_html
    assert "<svg" in app_html

    # Also verify TASKS.json Donate-an-Agent queue rendering when present and resilience when absent
    from lexprob.site import build_site

    tasks_file = tmp_path / "TASKS.json"
    tasks_file.write_text(
        json.dumps([
            {
                "id": "torts-fl-negligence",
                "domain": "Torts",
                "jurisdiction": "us.fl.supreme",
                "task_type": "skeleton",
                "status": "open",
                "target_n_cases": 25,
                "primary_authorities": ["Fla. Stat. § 768.81"],
                "verify_cmd": "python3 -m lexprob.cli check domains/torts_fl.lex",
            }
        ]),
        encoding="utf-8",
    )
    site_with_tasks = tmp_path / "site_tasks"
    build_site(site_with_tasks, epistemic=5, aleatoric=20, tasks_path=tasks_file)
    idx_with = (site_with_tasks / "index.html").read_text(encoding="utf-8")
    assert "Donate an Agent &mdash; Open Formalization Queue" in idx_with
    assert "torts-fl-negligence" in idx_with
    assert "CONTRIBUTING_AGENTS.md" in idx_with

    site_no_tasks = tmp_path / "site_no_tasks"
    build_site(site_no_tasks, epistemic=5, aleatoric=20, tasks_path=tmp_path / "MISSING.json")
    idx_without = (site_no_tasks / "index.html").read_text(encoding="utf-8")
    assert "Public Formalization Scoreboard" in idx_without
    assert "Donate an Agent &mdash; Open Formalization Queue" not in idx_without

    skill_md = (site_dir / "skill.md").read_text(encoding="utf-8")
    assert "extends" in skill_md
    assert "correlate" in skill_md


def test_cli_extends_across_commands(tmp_path: Path, capsys):
    parent = tmp_path / "parent.lex"
    parent.write_text(
        'domain BaseAppellate {\n'
        '  jurisdiction: "us.supreme"\n'
        '  outcomes: [reversed, affirmed]\n'
        '  default_outcome: affirmed\n'
        '}\n'
        'fact err: bool ~ bernoulli(0.8)\n'
        'state abandoned: bool = false\n'
        'sublemma is_plain { prob: 0.7 n_cases: 10 cite: ["United States v. Olano, 507 U.S. 725, 734 (1993)"] }\n'
        'rule base_rev {\n'
        '  jurisdiction: "us.supreme"\n'
        '  when: err and not abandoned and is_plain\n'
        '  yields: reversed\n'
        '  cite: ["Fed. R. Crim. P. 52(b)"]\n'
        '}\n',
        encoding="utf-8",
    )
    child = tmp_path / "child_cir11.lex"
    child.write_text(
        'domain Cir11Appellate extends "parent.lex" {\n'
        '  jurisdiction: "us.fed.cir11"\n'
        '}\n'
        'move perfunctory_mention {\n'
        '  actor: appellant\n'
        '  jurisdiction: "us.fed.cir11"\n'
        '  sets: { abandoned = true }\n'
        '  cite: ["Sapuppo v. Allstate, 739 F.3d 678, 681 (11th Cir. 2014)"]\n'
        '}\n'
        'scenario "11th Cir Abandonment" {\n'
        '  moves: [perfunctory_mention]\n'
        '  observe: { err = true }\n'
        '}\n',
        encoding="utf-8",
    )
    assert main(["check", str(child)]) == 0
    assert main(["audit", str(child)]) == 0
    capsys.readouterr()
    assert main(["run", str(child), "--epistemic", "10", "--aleatoric", "40", "--json"]) == 0
    run_out = json.loads(capsys.readouterr().out)
    assert run_out["domain_name"] == "Cir11Appellate"
    p_aff = next(o["mean"] for o in run_out["outcomes"] if o["outcome"] == "affirmed")
    assert p_aff == 1.0

    rep_html = tmp_path / "child_report.html"
    assert main(["report", str(child), "-o", str(rep_html), "--epistemic", "10", "--aleatoric", "40"]) == 0
    assert "Cir11Appellate" in rep_html.read_text(encoding="utf-8")

    ext_site = tmp_path / "ext_site"
    assert main(["build-site", str(child), "-o", str(ext_site), "--epistemic", "5", "--aleatoric", "20"]) == 0
    assert (ext_site / "cir11appellate.html").exists()

    # Also test `lexprob diff` across parent vs child (text and JSON)
    capsys.readouterr()
    assert main(["diff", str(parent), str(child), "-s", "11th Cir Abandonment", "--epistemic", "10", "--aleatoric", "40", "--json"]) == 0
    diff_out = json.loads(capsys.readouterr().out)
    assert diff_out["domain_a"] == "BaseAppellate"
    assert diff_out["domain_b"] == "Cir11Appellate"
    assert "perfunctory_mention" in str(diff_out["only_in_b"])

    assert main(["diff", str(parent), str(child), "-s", "11th Cir Abandonment", "--epistemic", "10", "--aleatoric", "40"]) == 0
    diff_txt = capsys.readouterr().out
    assert "BaseAppellate" in diff_txt and "Cir11Appellate" in diff_txt


def test_cli_submit_opinion_and_recalibrate(tmp_path: Path, capsys):
    cal_dir = tmp_path / "calibrations"
    op1 = tmp_path / "op1.txt"
    op1.write_text(
        "Citation: United States v. SampleOne, 100 F.4th 1 (11th Cir. 2024)\n"
        "Outcome: affirmed_forfeited\n\n"
        "Chief Judge Pryor delivered the opinion of the Court. The appellant did not object at trial "
        "and fails plain-error review.\n",
        encoding="utf-8",
    )
    op2 = tmp_path / "op2.txt"
    op2.write_text(
        "Citation: United States v. SampleTwo, 101 F.4th 50 (11th Cir. 2024)\n"
        "Outcome: reversed_remanded\n\n"
        "Judge Rosenbaum delivered the opinion of the Court. The appellant lodged a timely objection "
        "to the constitutional error, and prejudice was substantial. Reversed and remanded.\n",
        encoding="utf-8",
    )

    # First submission adds 1 record
    capsys.readouterr()
    rc = main([
        "submit-opinion",
        "--file", str(op1),
        "--pack", "appellate",
        "--jurisdiction", "us.fed.cir11",
        "--backend", "offline",
        "--calibrations-dir", str(cal_dir),
        "--opinions-only",
    ])
    assert rc == 0
    assert "added=1, skipped_dupes=0" in capsys.readouterr().out

    # Re-submitting identical file deduplicates cleanly
    rc = main([
        "submit-opinion",
        "--file", str(op1),
        "--pack", "appellate",
        "--jurisdiction", "us.fed.cir11",
        "--backend", "offline",
        "--calibrations-dir", str(cal_dir),
    ])
    assert rc == 0
    assert "added=0, skipped_dupes=1" in capsys.readouterr().out

    # Second distinct opinion adds 1 more record
    rc = main([
        "submit-opinion",
        "--file", str(op2),
        "--pack", "appellate",
        "--jurisdiction", "us.fed.cir11",
        "--backend", "offline",
        "--calibrations-dir", str(cal_dir),
    ])
    assert rc == 0
    assert "added=1, skipped_dupes=0" in capsys.readouterr().out

    # Recalibrate from JSONL store into a verified .lex file
    recal_lex = tmp_path / "recalibrated_cir11.lex"
    rc = main([
        "recalibrate",
        "--pack", "appellate",
        "--jurisdiction", "us.fed.cir11",
        "--calibrations-dir", str(cal_dir),
        "-o", str(recal_lex),
    ])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Recalibrated 2 deduplicated records" in out
    assert "Static verification: OK" in out
    assert recal_lex.exists()
    assert main(["check", str(recal_lex)]) == 0


def test_cli_eval_calibration_emit_questions_and_challenge(tmp_path: Path, capsys):
    # 1. emit-questions directly from a .lex file
    civpro = Path(__file__).resolve().parent.parent / "domains" / "civpro_12b6.lex"
    capsys.readouterr()
    assert main(["emit-questions", str(civpro)]) == 0
    qs = json.loads(capsys.readouterr().out)
    assert "outcome" in qs and qs["outcome"]["type"] == "choice"
    assert "move_file_motion_to_dismiss" in qs and qs["move_file_motion_to_dismiss"]["type"] == "noul"
    assert "sublemma_plausible_entitlement" in qs and qs["sublemma_plausible_entitlement"]["type"] == "noul"

    # 2. eval-calibration on seeded 11th Cir records
    cal_dir = Path(__file__).resolve().parent.parent / "calibrations"
    capsys.readouterr()
    assert main(["eval-calibration", "--pack", "appellate", "--calibrations-dir", str(cal_dir), "--json"]) == 0
    ev = json.loads(capsys.readouterr().out)
    assert ev["n_cases"] >= 10
    assert "brier_score" in ev and "baseline_brier_score" in ev and "ece" in ev

    # 3. challenge + audit surfacing CONTESTED
    ch_dir = tmp_path / "challenges"
    capsys.readouterr()
    assert main([
        "challenge", str(civpro),
        "--target", "rule_9b_deficiency",
        "--kind", "contrary_authority",
        "--cite", "Vess v. Ciba-Geigy Corp. USA, 317 F.3d 1097, 1103-05 (9th Cir. 2003)",
        "--summary", "9th Cir extends Rule 9(b) to grounded-in-fraud non-fraud claims.",
        "--challenges-dir", str(ch_dir),
    ]) == 0
    assert "Recorded challenge ch-" in capsys.readouterr().out

    capsys.readouterr()
    assert main(["audit", str(civpro), "--challenges-dir", str(ch_dir)]) == 0
    audit_out = capsys.readouterr().out
    assert "CONTESTED (1 open)" in audit_out

    # 4. compare-readings CLI (JSON & text)
    capsys.readouterr()
    assert main([
        "compare-readings", str(civpro),
        "--reading-a", "requires_particularity=false",
        "--reading-a", "plausible_entitlement=true",
        "--reading-a", "particular_circumstances=false",
        "--reading-b", "requires_particularity=true",
        "--reading-b", "plausible_entitlement=true",
        "--reading-b", "particular_circumstances=false",
        "-m", "file_motion_to_dismiss",
        "--epistemic", "10", "--aleatoric", "40", "--json",
    ]) == 0
    cmp_out = json.loads(capsys.readouterr().out)
    assert cmp_out["decisive_premise"] == "requires_particularity"
    assert len(cmp_out["outcome_diffs"]) >= 1


def test_cli_ingest_opinions_only_and_contracts_pack(tmp_path: Path, capsys):
    mixed_dir = tmp_path / "mixed"
    mixed_dir.mkdir()
    (mixed_dir / "c_556_0129-01_0.txt").write_text(
        "Citation: Puckett v. United States, 556 U.S. 129 (2009)\n"
        "Outcome: affirmed_forfeited\n"
        "Justice Scalia delivered the opinion of the Court. The appellant did not object at trial "
        "and fails plain-error review.\n",
        encoding="utf-8",
    )
    (mixed_dir / "2008-1341.Pet.aa.txt").write_text(
        "IN THE SUPREME COURT OF THE UNITED STATES\nBRIEF FOR THE PETITIONER\n",
        encoding="utf-8",
    )
    (mixed_dir / "2008-0820.Resp.txt").write_text(
        "OPINION BELOW\nThe opinion of the court of appeals is reported at 537 F.3d 876.\n",
        encoding="utf-8",
    )

    out_lex = tmp_path / "opinions_only.lex"
    out_rec = tmp_path / "opinions_only.json"
    rc = main([
        "ingest", str(mixed_dir),
        "-o", str(out_lex),
        "--pack", "appellate",
        "--opinions-only",
        "--records-json", str(out_rec),
    ])
    assert rc == 0
    recs = json.loads(out_rec.read_text(encoding="utf-8"))
    assert len(recs) == 1
    assert recs[0]["source_file"] == "c_556_0129-01_0.txt"

    # Contracts pack CLI ingestion + check + report
    contracts_dir = tmp_path / "contracts"
    contracts_dir.mkdir()
    (contracts_dir / "c1.md").write_text(
        "Citation: Lucy v. Zehmer\nOutcome: enforced\n"
        "Signed written agreement with valid offer, acceptance, and consideration.\n",
        encoding="utf-8",
    )
    contracts_lex = tmp_path / "contracts.lex"
    contracts_html = tmp_path / "contracts.html"
    rc = main(["ingest", str(contracts_dir), "-o", str(contracts_lex), "--pack", "contracts"])
    assert rc == 0
    rc = main(["check", str(contracts_lex)])
    assert rc == 0
    rc = main(["report", str(contracts_lex), "-o", str(contracts_html), "--epistemic", "10", "--aleatoric", "50"])
    assert rc == 0
    assert "Formal Skeleton &mdash; Sublemma Pass Rates" in contracts_html.read_text(encoding="utf-8")
