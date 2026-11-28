"""Tests for the offline citation-form gate behind `lexprob audit`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lexprob.citations import (
    GROUNDED,
    UNGROUNDED,
    UNPINNED,
    assess_declaration,
    check_citation,
    consistency_issues,
)
from lexprob.cli import main


@pytest.mark.parametrize(
    "cite, kind, location",
    [
        ("United States v. Olano, 507 U.S. 725, 732-36 (1993)", "case", ("507", "U.S.", "725")),
        ("McCain v. Fla. Power Corp., 593 So. 2d 500, 502-03 (Fla. 1992)", "case", ("593", "So. 2d", "500")),
        ("Armendariz v. Found. Health Psychcare Servs., Inc., 24 Cal. 4th 83, 114 (2000)", "case", ("24", "Cal. 4th", "83")),
        ("Williams v. Walker-Thomas Furniture Co., 350 F.2d 445, 449 (D.C. Cir. 1965)", "case", ("350", "F.2d", "445")),
        ("United States v. Frazier, 387 F.3d 1244, 1260 (11th Cir. 2004) (en banc)", "case", ("387", "F.3d", "1244")),
        ("Katz v. United States, 389 U.S. 347, 361 (1967) (Harlan, J., concurring)", "case", ("389", "U.S.", "347")),
        ("In re Match Grp., Inc. Derivative Litig., 315 A.3d 446, 462-64 (Del. 2024)", "case", ("315", "A.3d", "446")),
    ],
)
def test_pinpointed_case_citations_parse(cite, kind, location):
    chk = check_citation(cite)
    assert chk.kind == kind
    assert chk.pinned is True
    assert chk.location == location
    assert chk.issues == []


@pytest.mark.parametrize(
    "cite, kind",
    [
        ("U.S. Const. amend. IV", "constitution"),
        ("U.S. Const. art. III, § 2", "constitution"),
        ("28 U.S.C. § 2111", "statute"),
        ("Fla. Stat. § 768.81(3)(a)1. (2023)", "statute"),
        ("Del. Code Ann. tit. 8, § 102(b)(7)", "statute"),
        ("Cal. Civ. Code § 1670.5", "statute"),
        ("17 C.F.R. § 240.10b-5", "regulation"),
        ("Fed. R. Crim. P. 52(b)", "rule"),
        ("Fed. R. Evid. 702", "rule"),
        ("Fla. R. Civ. P. 1.110(d)", "rule"),
        ("Restatement (Second) of Contracts §§ 24, 33(1) (1981)", "restatement"),
        ("U.C.C. § 2-302(1)", "ucc"),
        ("Ch. 2023-15, §§ 9, 30, Laws of Fla.", "session_law"),
    ],
)
def test_non_case_authority_forms_are_pinned(cite, kind):
    chk = check_citation(cite)
    assert chk.kind == kind
    assert chk.pinned is True
    assert chk.issues == []


@pytest.mark.parametrize("cite", ["Hypothetical", "TBD", "Id.", "supra note 4", "", "  ", "citation needed"])
def test_placeholders_are_errors(cite):
    chk = check_citation(cite)
    assert chk.kind == "placeholder"
    assert [i.code for i in chk.issues] == ["C003"]
    assert not chk.counts_as_authority


def test_malformed_and_unpinned_case_citations():
    no_pin = check_citation("Chapman v. California, 386 U.S. 18 (1967)")
    assert no_pin.kind == "case" and not no_pin.pinned
    assert [i.code for i in no_pin.issues] == ["C002"]
    assert no_pin.counts_as_authority

    no_reporter = check_citation("Smith v. Jones (Fla. 2001)")
    assert [i.code for i in no_reporter.issues] == ["C001"]

    garbled = check_citation(
        "United States v. Dominguez Benitez (cf. Crawford Confrontation Clause Appeal), 412 F.3d 901 (9th Cir. 2005)"
    )
    assert "C001" in [i.code for i in garbled.issues]
    assert not garbled.counts_as_authority

    unknown = check_citation("Black's Law Dictionary (12th ed. 2024)")
    assert unknown.kind == "unknown" and [i.code for i in unknown.issues] == ["C005"]


def test_declaration_status_levels():
    assert assess_declaration(["United States v. Olano, 507 U.S. 725, 734 (1993)"])[0] == GROUNDED
    assert assess_declaration(["Chapman v. California, 386 U.S. 18 (1967)"])[0] == UNPINNED
    assert assess_declaration(["Hypothetical"])[0] == UNGROUNDED
    assert assess_declaration([])[0] == UNGROUNDED
    assert assess_declaration(["28 U.S.C. § 2111"], ungrounded_flag=True)[0] == UNGROUNDED
    # A pinned authority does not launder a malformed one in the same list.
    mixed = ["Fed. R. Crim. P. 52(a)", "Smith v. Jones (Fla. 2001)"]
    assert assess_declaration(mixed)[0] == UNGROUNDED
    # Unpinned corpus data points alongside pinned authority stay GROUNDED (warnings only).
    corpus = ["United States v. Olano, 507 U.S. 725, 734 (1993)", "Chapman v. California, 386 U.S. 18 (1967)"]
    assert assess_declaration(corpus)[0] == GROUNDED


def test_consistency_flags_same_case_at_two_locations():
    checks = [
        check_citation("United States v. Dominguez Benitez, 542 U.S. 74, 81-82 (2004)"),
        check_citation("United States v. Dominguez Benitez (cf. Crawford), 412 F.3d 901 (9th Cir. 2005)"),
        check_citation("United States v. Olano, 507 U.S. 725, 734 (1993)"),
        check_citation("United States v. Olano, 507 U.S. 725, 736 (1993)"),  # same location, different pin: fine
    ]
    issues = consistency_issues(checks)
    assert {i.code for i in issues} == {"C004"}
    assert len(issues) == 2
    assert all("Dominguez" in i.cite for i in issues)


_TOY = (
    'domain Toy {{ jurisdiction: "us.supreme" outcomes: [yes, no] default_outcome: no }}\n'
    "fact x: bool ~ bernoulli(0.5)\n"
    'rule r1 {{ when: x yields: yes cite: [{cite}] }}\n'
)


def _write_toy(tmp_path: Path, name: str, cite: str) -> Path:
    path = tmp_path / f"{name}.lex"
    path.write_text(_TOY.format(cite=json.dumps(cite)), encoding="utf-8")
    return path


def test_audit_strict_exit_codes(tmp_path: Path, capsys):
    placeholder = _write_toy(tmp_path, "placeholder", "Hypothetical")
    assert main(["audit", str(placeholder)]) == 0  # informational by default
    out = capsys.readouterr().out
    assert "UNGROUNDED [!]" in out and "C003" in out
    assert main(["audit", str(placeholder), "--strict"]) == 1
    assert "AUDIT FAILED (--strict)" in capsys.readouterr().out

    unpinned = _write_toy(tmp_path, "unpinned", "Chapman v. California, 386 U.S. 18 (1967)")
    assert main(["audit", str(unpinned), "--strict"]) == 1
    assert "UNPINNED [!]" in capsys.readouterr().out

    good = _write_toy(tmp_path, "good", "Chapman v. California, 386 U.S. 18, 24 (1967)")
    assert main(["audit", str(good), "--strict"]) == 0
    assert "AUDIT PASS" in capsys.readouterr().out

    assert main(["audit", str(placeholder), "--strict", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["gate_ok"] is False
    assert report["ungrounded_items"] == ["rule:r1"]
    assert report["citation_issues"][0]["code"] == "C003"


def test_contracts_pack_passes_strict_gate(tmp_path: Path, capsys):
    from lexprob.domains import get_domain_pack

    path = tmp_path / "contracts.lex"
    path.write_text(get_domain_pack("contracts").compile_lex([]), encoding="utf-8")
    assert main(["audit", str(path), "--strict"]) == 0
    assert "AUDIT PASS" in capsys.readouterr().out
