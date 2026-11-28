"""Unit tests for the git-native opinion calibration store."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from lexprob.calibration_store import (
    compute_text_sha256,
    fetch_opinion_from_url,
    load_calibrations,
    save_calibration_records,
)
from lexprob.domains import CaseRecord, get_domain_pack
from lexprob.parser import parse_lex
from lexprob.verifier import verify_program


def _sample_record(
    case_id: str,
    citation: str,
    outcome: str = "reversed_remanded",
    rule_category: str = "plain_error",
    source_file: str = "",
) -> CaseRecord:
    return CaseRecord(
        case_id=case_id,
        citation=citation,
        domain="appellate",
        facts={
            "error_occurred": True,
            "error_is_constitutional": False,
            "error_is_structural": False,
            "error_is_jurisdictional": False,
            "error_obviousness": 0.85,
            "prejudice_strength": 0.80,
            "fairness_integrity_impact": 0.75,
            "government_evidence_strength": 0.30,
        },
        moves=["raise_in_opening_brief"],
        sublemmas={
            "error_is_plain": True,
            "affects_substantial_rights": outcome == "reversed_remanded",
            "impugns_fairness_integrity": outcome == "reversed_remanded",
        },
        rule_category=rule_category,
        outcome=outcome,
        quote="The error was plain and affected substantial rights.",
        source_file=source_file or f"{case_id}.txt",
    )


def test_jsonl_roundtrip_and_deduplication_by_hash_and_citation(tmp_path: Path):
    r1 = _sample_record("case_01", "United States v. Alpha, 100 F.4th 1 (11th Cir. 2024)")
    r2 = _sample_record("case_02", "United States v. Beta, 100 F.4th 20 (11th Cir. 2024)", outcome="affirmed_forfeited")

    h1 = compute_text_sha256("Opinion text for Alpha")
    h2 = compute_text_sha256("Opinion text for Beta")

    out_path, added, skipped = save_calibration_records(
        tmp_path,
        "appellate",
        "us.fed.cir11",
        [r1, r2],
        source_urls={"case_01.txt": "https://media.ca11.uscourts.gov/alpha.pdf"},
        hashes={"case_01.txt": h1, "case_02.txt": h2},
        extractor="offline",
    )
    assert out_path == tmp_path / "appellate" / "us.fed.cir11" / "records.jsonl"
    assert out_path.is_file()
    assert added == 2
    assert skipped == 0

    # Re-submitting same hash (different citation) AND same citation (different hash) must both dedupe
    r1_same_hash = _sample_record("case_01_dup", "Different Title Same Text")
    r2_same_cit = _sample_record("case_02_dup", "  united states v.   beta, 100 f.4th 20 (11th cir. 2024) ")
    r3_new = _sample_record("case_03", "United States v. Gamma, 100 F.4th 50 (11th Cir. 2024)")
    h3 = compute_text_sha256("Opinion text for Gamma")

    _, added2, skipped2 = save_calibration_records(
        tmp_path,
        "appellate",
        "us.fed.cir11",
        [r1_same_hash, r2_same_cit, r3_new],
        hashes={
            "case_01_dup.txt": h1,
            "case_02_dup.txt": compute_text_sha256("Different text"),
            "case_03.txt": h3,
        },
        extractor="decision",
    )
    assert added2 == 1
    assert skipped2 == 2

    loaded_all = load_calibrations(tmp_path, "appellate")
    assert len(loaded_all) == 3
    loaded_cir11 = load_calibrations(tmp_path, "appellate", jurisdiction="us.fed.cir11")
    assert len(loaded_cir11) == 3
    loaded_cir7 = load_calibrations(tmp_path, "appellate", jurisdiction="us.fed.cir7")
    assert loaded_cir7 == []

    # Recalibrate directly into a verified .lex program
    pack = get_domain_pack("appellate")
    lex_src = pack.compile_lex(loaded_cir11)
    prog = parse_lex(lex_src)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]


def test_fetch_opinion_from_url_strips_html_cleanly():
    html_body = (
        "<!DOCTYPE html><html><head><title>Op</title>"
        "<style>body{color:red;}</style><script>alert(1);</script></head>"
        "<body><h1>United States v. Sapuppo</h1>"
        "<p>We hold that the appellant abandoned the issue &amp; affirm.</p>"
        "</body></html>"
    ).encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.read.return_value = html_body
    mock_resp.headers = {"Content-Type": "text/html; charset=utf-8"}
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=mock_resp):
        text, sha = fetch_opinion_from_url("https://example.gov/opinions/sapuppo.html")

    assert "United States v. Sapuppo" in text
    assert "abandoned the issue & affirm." in text
    assert "alert(1)" not in text
    assert "color:red" not in text
    assert "<h1>" not in text
    assert sha == compute_text_sha256(text)

    with pytest.raises(ValueError, match="Unsupported URL scheme"):
        fetch_opinion_from_url("file:///etc/passwd")


def test_seeded_cir11_calibration_store_loads_and_recalibrates():
    repo_root = Path(__file__).resolve().parent.parent
    seeded = repo_root / "calibrations" / "appellate" / "us.fed.cir11" / "records.jsonl"
    assert seeded.is_file()

    records = load_calibrations(repo_root / "calibrations", "appellate", jurisdiction="us.fed.cir11")
    assert len(records) == 25

    pack = get_domain_pack("appellate")
    lex_src = pack.compile_lex(records)
    prog = parse_lex(lex_src)
    vr = verify_program(prog)
    assert vr.ok, [str(e) for e in vr.errors]
    assert not vr.warnings, [str(w) for w in vr.warnings]
