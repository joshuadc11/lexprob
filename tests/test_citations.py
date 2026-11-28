"""Tests for canonical offline citation validation (lexprob/citations.py)."""

from lexprob.citations import (
    GROUNDED,
    UNGROUNDED,
    UNPINNED,
    assess_declaration,
    check_citation,
    consistency_issues,
    is_valid_primary_citation,
)


def test_valid_primary_authorities():
    good = [
        "United States v. Olano, 507 U.S. 725, 734 (1993)",
        "Ashcroft v. Iqbal, 556 U.S. 662, 678–79 (2009)",
        "Clay Elec. Coop., Inc. v. Johnson, 873 So. 2d at 1185",
        "Fed. R. Crim. P. 52(b)",
        "Fed. R. Civ. P. 12(b)(6)",
        "28 U.S.C. § 2111",
        "U.S. Const. art. III, § 2",
        "U.S. Const. amend. IV",
        "Restatement (Second) of Contracts § 71(1) (1981)",
        "U.C.C. § 2-302(1)",
        "Fla. Stat. § 768.81(6) (2023)",
        "Ch. 2023-15, §§ 9, 30, Laws of Fla.",
    ]
    for cite in good:
        chk = check_citation(cite)
        assert chk.counts_as_authority, f"Expected valid authority: {cite} ({chk.issues})"
        assert chk.pinned, f"Expected pinpointed: {cite}"
        assert is_valid_primary_citation(cite)


def test_rejects_placeholders_and_malformed_cases():
    for bad in ["Hypothetical", "TBD", "TODO", "", "Id."]:
        chk = check_citation(bad)
        assert not chk.counts_as_authority
        assert any(i.code == "C003" for i in chk.issues)
        assert not is_valid_primary_citation(bad)

    malformed = check_citation("United States v. Olano (no reporter)")
    assert any(i.code == "C001" for i in malformed.issues)
    assert not is_valid_primary_citation("United States v. Olano (no reporter)")

    garbled_name = check_citation("United States v. Dominguez Benitez (cf. Crawford), 542 U.S. 74, 81 (2004)")
    assert any(i.code == "C001" for i in garbled_name.issues)


def test_unpinned_case_and_assess_declaration():
    unpinned = check_citation("Puckett v. United States, 556 U.S. 129 (2009)")
    assert unpinned.counts_as_authority
    assert not unpinned.pinned
    assert any(i.code == "C002" for i in unpinned.issues)

    status, _ = assess_declaration(["Puckett v. United States, 556 U.S. 129 (2009)"])
    assert status == UNPINNED

    status_ok, _ = assess_declaration([
        "United States v. Olano, 507 U.S. 725, 734 (1993)",
        "Puckett v. United States, 556 U.S. 129 (2009)",
    ])
    assert status_ok == GROUNDED

    status_bad, _ = assess_declaration(["Hypothetical"])
    assert status_bad == UNGROUNDED


def test_consistency_issues_flags_conflicting_reporter_locations():
    c1 = check_citation("United States v. Olano, 507 U.S. 725, 734 (1993)")
    c2 = check_citation("United States v. Olano, 508 U.S. 999, 1001 (1993)")
    issues = consistency_issues([c1, c2])
    assert len(issues) == 2
    assert all(i.code == "C004" for i in issues)
