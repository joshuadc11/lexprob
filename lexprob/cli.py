"""Command-line interface for LexProb."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from lexprob.calibration_eval import evaluate_calibration, format_calibration_report
from lexprob.calibration_store import (
    compute_text_sha256,
    fetch_opinion_from_url,
    load_calibrations,
    save_calibration_records,
)
from lexprob.challenges import VALID_CHALLENGE_KINDS, load_challenges, record_challenge
from lexprob.citations import is_valid_primary_citation
from lexprob.diff import diff_programs, format_diff_text
from lexprob.domains import get_domain_pack, list_domain_packs
from lexprob.engine import EvaluationResult, evaluate_scenario
from lexprob.ingest import (
    GeminiDecisionExtractor,
    LLMExtractor,
    OfflineDomainExtractor,
    ingest_corpus,
    is_judicial_opinion,
    load_document_text,
)
from lexprob.native_lex_extractor import generate_decision_questions_from_lex
from lexprob.parser import ParseError, load_lex_file, parse_lex
from lexprob.report import render_html_report
from lexprob.site import build_site, collect_audit_entries
from lexprob.verifier import verify_program

_is_valid_primary_citation = is_valid_primary_citation


def _parse_override_kv(pairs: List[str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"Invalid --observe value {item!r}; expected key=value")
        k, v = item.split("=", 1)
        k, v = k.strip(), v.strip()
        if v.lower() == "true":
            out[k] = True
        elif v.lower() == "false":
            out[k] = False
        else:
            try:
                out[k] = float(v)
            except ValueError:
                out[k] = v
    return out


def _print_result(res: EvaluationResult) -> None:
    print(f"\n=== {res.domain_name} :: {res.scenario_name} ===")
    if res.scenario_description:
        print(res.scenario_description)
    print(f"Moves attempted: {', '.join(res.moves_executed) or '(none)'}")
    print(f"Draws          : {res.n_epistemic_draws} epistemic x {res.n_aleatoric_draws} aleatoric\n")

    print("Outcome Probability Distribution (mean & 90% credible interval):")
    for o in res.outcomes:
        bar = "#" * int(round(o.mean * 30))
        marker = " *" if o.outcome == res.target_outcome else ""
        print(
            f"  {o.outcome:<26} {o.mean*100:5.1f}%  [{o.ci_low*100:4.1f}% - {o.ci_high*100:4.1f}%]  {bar}{marker}"
        )

    sublemma_stats = getattr(res, "sublemma_stats", None) or []
    if sublemma_stats:
        print("\nFormal Skeleton — Sublemma Pass Rates (mean & 90% credible interval):")
        for sl in sublemma_stats:
            bar = "#" * int(round(sl.pass_rate * 24))
            cite_str = f"  [{'; '.join(sl.cites[:2])}]" if sl.cites else ""
            print(
                f"  {sl.name:<30} {sl.pass_rate*100:5.1f}%  "
                f"[{sl.ci_low*100:4.1f}% - {sl.ci_high*100:4.1f}%]  {bar}{cite_str}"
            )

            if sl.calibration_status == "derived" and sl.pass_rate == 1 and sl.description:
                print(f"    {sl.description}")

    if res.event_trace:
        print("\nProcedural events (first simulation draw):")
        for i, event in enumerate(res.event_trace, 1):
            status = "applied" if event.applied else "skipped"
            print(f"  {i}. {event.move} — {status} (condition: {event.condition})")
            before = json.dumps(event.before, ensure_ascii=False, separators=(",", ":"))
            after = json.dumps(event.after, ensure_ascii=False, separators=(",", ":"))
            print(f"     {before} → {after}")

    if res.trajectory:
        print(f"\nMove-by-Move Trajectory for P({res.target_outcome}):")
        for step in res.trajectory:
            label = "0. (baseline)" if step.move_name is None else f"{step.step_index}. {step.move_name}"
            p = step.distribution.get(res.target_outcome, 0.0) * 100
            print(f"  {label:<36} -> {p:5.1f}%")

    if res.sensitivity:
        print(f"\nTop Counterfactual Drivers for P({res.target_outcome}):")
        for s in res.sensitivity[:6]:
            sign = "+" if s.delta >= 0 else ""
            print(f"  [{s.kind:<8}] {s.name:<30} {sign}{s.delta*100:5.1f} pp  ({s.description})")

    if res.provenance:
        print("\nTop Rule Provenance:")
        for p in res.provenance[:5]:
            cite_str = "; ".join(p.cites[:2]) if p.cites else "default"
            if p.description:
                print(f"  {p.description}")
            print(f"  {p.outcome:<24} <- {p.rule_name:<34} ({p.share_of_total*100:4.1f}%) [{cite_str}]")
    print()


def cmd_domains(args: argparse.Namespace) -> int:
    packs = list_domain_packs()
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "name": p.name,
                        "title": p.title,
                        "description": p.description,
                        "outcomes": p.outcomes,
                    }
                    for p in packs
                ],
                indent=2,
            )
        )
        return 0
    print("\nRegistered LexProb Domain Packs:")
    for p in packs:
        print(f"  - {p.name:<14} {p.title}")
        print(f"    Outcomes: {', '.join(p.outcomes)}")
        if p.description:
            print(f"    {p.description}")
    print()
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    try:
        prog = load_lex_file(Path(args.file))
    except ParseError as exc:
        print(f"PARSE ERROR: {exc}", file=sys.stderr)
        return 1
    vr = verify_program(prog)
    for d in vr.diagnostics:
        print(d)
    if vr.ok:
        n_sublemmas = len(getattr(prog, "sublemmas", []))
        sub_part = f", {n_sublemmas} sublemmas" if n_sublemmas else ""
        print(
            f"OK: {args.file} verified ({len(prog.facts)} facts, {len(prog.moves)} moves"
            f"{sub_part}, {len(prog.rules)} rules, {len(prog.scenarios)} scenarios, "
            f"{len(vr.warnings)} warnings)."
        )
        return 0
    print(f"FAILED: {len(vr.errors)} error(s), {len(vr.warnings)} warning(s).", file=sys.stderr)
    return 1


def cmd_audit(args: argparse.Namespace) -> int:
    try:
        prog = load_lex_file(Path(args.file))
    except ParseError as exc:
        print(f"PARSE ERROR: {exc}", file=sys.stderr)
        return 1
    vr = verify_program(prog)
    domain_name = prog.domain.name if prog.domain else "(unknown)"
    ch_dir = Path(getattr(args, "challenges_dir", "challenges"))
    open_challenges = [
        c
        for c in load_challenges(ch_dir, status="open")
        if Path(c.target_file).name == Path(args.file).name
        or domain_name.lower() in c.target_file.lower()
    ]
    rows = collect_audit_entries(prog, open_challenges=open_challenges)
    failed_items = [f"{r['kind']}:{r['name']} ({r['status']})" for r in rows if not r["grounded"]]
    ungrounded_names = [f"{r['kind']}:{r['name']}" for r in rows if r["status"] == "UNGROUNDED"]
    missing_pinpoint_names = [f"{r['kind']}:{r['name']}" for r in rows if r["status"] == "MISSING_PINPOINT"]
    audit_ok = vr.ok and not failed_items

    if args.json:
        print(
            json.dumps(
                {
                    "file": str(args.file),
                    "domain": domain_name,
                    "verified": vr.ok,
                    "audit_ok": audit_ok,
                    "ungrounded_count": len(ungrounded_names),
                    "missing_pinpoint_count": len(missing_pinpoint_names),
                    "open_challenges_count": len(open_challenges),
                    "ungrounded_items": ungrounded_names,
                    "missing_pinpoint_items": missing_pinpoint_names,
                    "entries": rows,
                },
                indent=2,
            )
        )
        return 0 if audit_ok else 1

    if args.markdown:
        print(f"## Doctrinal & Calibration Audit — `{domain_name}`\n")
        print("| Kind | Name | Jurisdiction | Rule Type / Layer | `n_cases` | Status | Pinpoint Citations |")
        print("| :--- | :--- | :--- | :--- | :---: | :---: | :--- |")
        for r in rows:
            jur = f"`{r['jurisdiction']}`" if r["jurisdiction"] else "—"
            if r["n_cases"] == 0:
                nc = "`prior_only (n=0)`"
            elif r["n_cases"] is not None:
                nc = f"`n={r['n_cases']}`"
            else:
                nc = "—"
            status = "GROUNDED" if r["status"] == "GROUNDED" else f"**{r['status']}**"
            if r.get("open_challenges", 0) > 0:
                status += f" · CONTESTED ({r['open_challenges']} open)"
            cite_str = "; ".join(r["cites"]) if r["cites"] else "*(none)*"
            print(f"| `{r['kind']}` | `{r['name']}` | {jur} | {r['layer']} | {nc} | {status} | {cite_str} |")
        return 0 if audit_ok else 1

    print(f"\n=== Doctrinal & Calibration Audit :: {domain_name} ===")
    print(
        f"File: {args.file}  |  Static Verification: {'OK' if vr.ok else 'FAILED'}  |  "
        f"Declarations: {len(rows)}  |  Ungrounded: {len(ungrounded_names)}  |  "
        f"Missing Pinpoint: {len(missing_pinpoint_names)}  |  Open Challenges: {len(open_challenges)}\n"
    )
    print(
        f"{'Kind':<9} {'Name':<30} {'Jurisdiction':<18} {'Type / Layer':<34} "
        f"{'n_cases':<10} {'Status':<24} Pinpoint Citations"
    )
    print("-" * 152)
    for r in rows:
        jur = r["jurisdiction"] or "-"
        if r["n_cases"] == 0:
            nc = "prior(0)"
        elif r["n_cases"] is not None:
            nc = f"n={r['n_cases']}"
        else:
            nc = "-"
        status = "GROUNDED" if r["status"] == "GROUNDED" else f"{r['status']} [!]"
        if r.get("open_challenges", 0) > 0:
            status = f"CONTESTED ({r['open_challenges']} open)"
        cite_str = "; ".join(r["cites"][:3]) if r["cites"] else "(missing citation)"
        if len(r["cites"]) > 3:
            cite_str += f" (+{len(r['cites']) - 3} more)"
        print(
            f"{r['kind']:<9} {r['name']:<30} {jur:<18} {r['layer']:<34} "
            f"{nc:<10} {status:<24} {cite_str}"
        )

    if failed_items:
        print(f"\nAUDIT FAILED: {len(failed_items)} item(s) lack valid pinpoint primary authority: {', '.join(failed_items)}\n")
    else:
        print(f"\nAUDIT PASS: All {len(rows)} moves, sublemmas, and rules cite primary legal authority.\n")
    return 0 if audit_ok else 1


def cmd_build_site(args: argparse.Namespace) -> int:
    lex_files = [Path(f) for f in args.files] if args.files else None
    summary = build_site(
        output_dir=Path(args.output),
        lex_files=lex_files,
        epistemic=args.epistemic,
        aleatoric=args.aleatoric,
        seed=args.seed,
    )
    print(
        f"Built LexProb public formalization site -> {summary['output_dir']} "
        f"({len(summary['domains'])} domain(s), {len(summary['files'])} HTML files)"
    )
    for f in summary["files"]:
        print(f"  - {f}")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    prog_a = load_lex_file(Path(args.file_a))
    prog_b = load_lex_file(Path(args.file_b))
    obs = _parse_override_kv(args.observe or [])
    moves: Optional[List[str]] = args.moves.split(",") if args.moves else None
    result = diff_programs(
        prog_a,
        prog_b,
        scenario_name=args.scenario,
        observations=obs or None,
        moves=moves,
        n_epistemic=args.epistemic,
        n_aleatoric=args.aleatoric,
        seed=args.seed,
    )
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_diff_text(result))
    return 0


def _make_extractor(backend: str, pack: str):
    domain_pack = get_domain_pack(pack)
    if backend == "offline":
        return OfflineDomainExtractor(pack=domain_pack)
    if backend == "decision":
        return GeminiDecisionExtractor(pack=domain_pack)
    if backend == "auto":
        import os

        if os.environ.get("GEMINI_API_KEY"):
            return GeminiDecisionExtractor(pack=domain_pack)
        return LLMExtractor(provider="auto", pack=domain_pack)
    if backend in ("gemini", "openai"):
        return LLMExtractor(provider=backend, pack=domain_pack)
    raise ValueError(f"Unknown backend: {backend}")


def cmd_submit_opinion(args: argparse.Namespace) -> int:
    extractor = _make_extractor(args.backend, args.pack)
    source_urls: Dict[str, str] = {}
    hashes: Dict[str, str] = {}

    if args.url:
        text, sha = fetch_opinion_from_url(args.url)
        source_name = Path(args.url.split("?")[0]).name or "opinion_from_url.txt"
        source_url = args.url
    else:
        file_path = Path(args.file)
        text = load_document_text(file_path)
        sha = compute_text_sha256(text)
        source_name = file_path.name
        source_url = ""

    if args.opinions_only and not is_judicial_opinion(text, source_name):
        print(f"SKIPPED: {source_name} does not look like a judicial opinion (--opinions-only).", file=sys.stderr)
        return 1

    rec = extractor.extract(text, source_name)
    hashes[rec.case_id] = sha
    if source_url:
        source_urls[rec.case_id] = source_url

    out_path, added, skipped = save_calibration_records(
        Path(args.calibrations_dir),
        args.pack,
        args.jurisdiction,
        [rec],
        source_urls=source_urls or None,
        hashes=hashes,
        extractor=args.backend,
    )
    print(
        f"Submitted {rec.citation} ({rec.outcome}, sha256={sha[:12]}...) -> {out_path} "
        f"[added={added}, skipped_dupes={skipped}]"
    )
    return 0


def cmd_recalibrate(args: argparse.Namespace) -> int:
    cal_dir = Path(args.calibrations_dir)
    records = load_calibrations(cal_dir, args.pack, jurisdiction=args.jurisdiction)
    if not records:
        print(
            f"No calibration records found for pack={args.pack!r} "
            f"(jurisdiction={args.jurisdiction!r}) in {cal_dir}",
            file=sys.stderr,
        )
        return 1
    domain_pack = get_domain_pack(args.pack)
    lex_source = domain_pack.compile_lex(records, domain_name=args.domain)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(lex_source, encoding="utf-8")

    prog = parse_lex(lex_source)
    vr = verify_program(prog)
    jur_note = f" [{args.jurisdiction}]" if args.jurisdiction else ""
    print(f"Recalibrated {len(records)} deduplicated records for pack={args.pack}{jur_note} -> {out_path}")
    print(f"Static verification: {'OK' if vr.ok else 'FAILED'} ({len(vr.errors)} errors, {len(vr.warnings)} warnings)")
    return 0 if vr.ok else 1


def cmd_eval_calibration(args: argparse.Namespace) -> int:
    cal_dir = Path(args.calibrations_dir)
    records = load_calibrations(cal_dir, args.pack, jurisdiction=args.jurisdiction)
    if not records:
        print(
            f"No calibration records found for pack={args.pack!r} "
            f"(jurisdiction={args.jurisdiction!r}) in {cal_dir}",
            file=sys.stderr,
        )
        return 1
    rep = evaluate_calibration(records, args.pack, folds=args.folds)
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2))
    else:
        print(format_calibration_report(rep))
    return 0


def cmd_emit_questions(args: argparse.Namespace) -> int:
    prog = load_lex_file(Path(args.file))
    qs = generate_decision_questions_from_lex(prog)
    print(json.dumps(qs, indent=2, ensure_ascii=False))
    return 0


def cmd_challenge(args: argparse.Namespace) -> int:
    file_path = Path(args.file)
    prog = load_lex_file(file_path)
    domain_slug = prog.domain.name if prog.domain else file_path.stem
    ch = record_challenge(
        Path(args.challenges_dir),
        domain_slug,
        target_file=str(file_path),
        target_symbol=args.target,
        kind=args.kind,
        cite=args.cite,
        summary=args.summary,
        challenger=args.challenger,
    )
    print(
        f"Recorded challenge {ch.challenge_id} against {ch.target_symbol} "
        f"[{ch.kind}] in {args.challenges_dir}/{domain_slug.lower()}.jsonl"
    )
    return 0


def cmd_compare_readings(args: argparse.Namespace) -> int:
    from lexprob.readings import compare_readings, format_reading_comparison

    prog = load_lex_file(Path(args.file))
    reading_a = json.loads(args.a_json) if args.a_json else {}
    reading_b = json.loads(args.b_json) if args.b_json else {}
    reading_a.update(_parse_override_kv(args.reading_a or []))
    reading_b.update(_parse_override_kv(args.reading_b or []))
    moves: Optional[List[str]] = args.moves.split(",") if args.moves else None
    comp = compare_readings(
        prog,
        reading_a,
        reading_b,
        name_a=args.name_a,
        name_b=args.name_b,
        moves=moves,
        as_of=args.as_of,
        target_outcome=args.target,
        n_epistemic=args.epistemic,
        n_aleatoric=args.aleatoric,
        seed=args.seed,
    )
    if args.json:
        print(json.dumps(comp.to_dict(), indent=2))
    else:
        print(format_reading_comparison(comp))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    prog = load_lex_file(Path(args.file))
    scenario = None
    if args.scenario:
        smap = prog.scenario_map()
        if args.scenario not in smap:
            print(f"Unknown scenario {args.scenario!r}. Available: {list(smap.keys())}", file=sys.stderr)
            return 1
        scenario = smap[args.scenario]
    elif prog.scenarios and not args.moves and not args.observe:
        scenario = prog.scenarios[0]

    obs = _parse_override_kv(args.observe or [])
    moves: Optional[List[str]] = args.moves.split(",") if args.moves else None
    res = evaluate_scenario(
        prog,
        scenario=scenario,
        observations=obs or None,
        moves=moves,
        target_outcome=args.target,
        n_epistemic=args.epistemic,
        n_aleatoric=args.aleatoric,
        seed=args.seed,
    )
    if args.json:
        print(json.dumps(res.to_dict(), indent=2))
    else:
        _print_result(res)
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    corpus_dir = Path(args.corpus_dir)
    records, lex_source = ingest_corpus(
        corpus_dir,
        backend=args.backend,
        domain_name=args.domain,
        pack=args.pack,
        opinions_only=args.opinions_only,
    )
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(lex_source, encoding="utf-8")

    # Verify the compiled .lex immediately
    prog = parse_lex(lex_source)
    vr = verify_program(prog)
    filter_note = " (opinions only)" if args.opinions_only else ""
    print(
        f"Ingested {len(records)} legal documents{filter_note} from {corpus_dir} "
        f"[pack={args.pack}] -> {out_path}"
    )
    print(f"Static verification: {'OK' if vr.ok else 'FAILED'} ({len(vr.errors)} errors, {len(vr.warnings)} warnings)")
    if args.records_json:
        rec_path = Path(args.records_json)
        rec_path.write_text(
            json.dumps([r.__dict__ for r in records], indent=2), encoding="utf-8"
        )
        print(f"Wrote extracted case records -> {rec_path}")
    return 0 if vr.ok else 1


def cmd_report(args: argparse.Namespace) -> int:
    prog = load_lex_file(Path(args.file))
    scenario = None
    if args.scenario:
        scenario = prog.scenario_map()[args.scenario]
    elif prog.scenarios:
        scenario = prog.scenarios[0]
    res = evaluate_scenario(
        prog,
        scenario=scenario,
        target_outcome=args.target,
        n_epistemic=args.epistemic,
        n_aleatoric=args.aleatoric,
        seed=args.seed,
    )
    html_out = render_html_report(prog, res)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8")
    print(f"Generated interactive HTML report -> {out_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lexprob", description="Probabilistic Legal Verification Compiler")
    sub = p.add_subparsers(dest="command", required=True)

    p_dom = sub.add_parser("domains", help="List all registered legal domain packs")
    p_dom.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    p_dom.set_defaults(func=cmd_domains)

    p_check = sub.add_parser("check", help="Parse and statically verify a .lex file")
    p_check.add_argument("file", help="Path to .lex program")
    p_check.set_defaults(func=cmd_check)

    p_audit = sub.add_parser(
        "audit",
        help="Print a doctrinal & calibration audit table (citations, rule types, n_cases, ungrounded flags)",
    )
    p_audit.add_argument("file", help="Path to .lex program")
    p_audit.add_argument("--json", action="store_true", help="Emit JSON audit report")
    p_audit.add_argument("--markdown", action="store_true", help="Emit GitHub-flavored Markdown audit table")
    p_audit.add_argument("--challenges-dir", default="challenges", help="Directory containing challenge JSONL files")
    p_audit.set_defaults(func=cmd_audit)

    p_run = sub.add_parser("run", help="Evaluate a scenario and output outcome probabilities")
    p_run.add_argument("file", help="Path to .lex program")
    p_run.add_argument("-s", "--scenario", help="Named scenario inside the .lex file")
    p_run.add_argument("-o", "--observe", action="append", help="Fact/sublemma override key=value (repeatable)")
    p_run.add_argument("-m", "--moves", help="Comma-separated move sequence")
    p_run.add_argument("-t", "--target", help="Target outcome for trajectory & sensitivity")
    p_run.add_argument("--epistemic", type=int, default=40, help="Outer epistemic draws")
    p_run.add_argument("--aleatoric", type=int, default=200, help="Inner aleatoric draws")
    p_run.add_argument("--seed", type=int, default=42, help="Random seed")
    p_run.add_argument("--json", action="store_true", help="Emit JSON instead of table")
    p_run.set_defaults(func=cmd_run)

    p_ing = sub.add_parser("ingest", help="Ingest a folder of legal documents into a calibrated .lex program")
    p_ing.add_argument("corpus_dir", help="Directory containing .md/.txt/.pdf/.json legal documents")
    p_ing.add_argument("-o", "--output", required=True, help="Output .lex file path")
    p_ing.add_argument("--backend", choices=["offline", "decision", "auto", "gemini", "openai"], default="offline")
    p_ing.add_argument(
        "--pack",
        "--domain-pack",
        dest="pack",
        default="appellate",
        help="Registered domain pack (default: appellate)",
    )
    p_ing.add_argument(
        "--opinions-only",
        action="store_true",
        help="Exclude party and Solicitor General briefs, ingesting judicial opinions only",
    )
    p_ing.add_argument("--domain", default=None, help="Optional domain name override for compiled .lex")
    p_ing.add_argument("--records-json", help="Optional path to save extracted JSON case records")
    p_ing.set_defaults(func=cmd_ingest)

    p_rep = sub.add_parser("report", help="Generate a standalone interactive HTML report")
    p_rep.add_argument("file", help="Path to .lex program")
    p_rep.add_argument("-o", "--output", required=True, help="Output .html file path")
    p_rep.add_argument("-s", "--scenario", help="Named scenario inside the .lex file")
    p_rep.add_argument("-t", "--target", help="Target outcome for trajectory & sensitivity")
    p_rep.add_argument("--epistemic", type=int, default=40)
    p_rep.add_argument("--aleatoric", type=int, default=200)
    p_rep.add_argument("--seed", type=int, default=42)
    p_rep.set_defaults(func=cmd_report)

    p_site = sub.add_parser(
        "build-site",
        help="Build a static public formalization website (index.html + per-domain blueprint pages)",
    )
    p_site.add_argument("files", nargs="*", help="Optional .lex files to include (defaults to all registered domain packs)")
    p_site.add_argument("-o", "--output", required=True, help="Output directory for generated HTML site")
    p_site.add_argument("--epistemic", type=int, default=20)
    p_site.add_argument("--aleatoric", type=int, default=80)
    p_site.add_argument("--seed", type=int, default=42)
    p_site.set_defaults(func=cmd_build_site)

    p_diff = sub.add_parser(
        "diff",
        help="Compare two .lex jurisdictions (structural rule diff + CRN outcome probability delta)",
    )
    p_diff.add_argument("file_a", help="Baseline .lex program")
    p_diff.add_argument("file_b", help="Comparison .lex program (e.g. circuit or state override)")
    p_diff.add_argument("-s", "--scenario", help="Named scenario to compare")
    p_diff.add_argument("-o", "--observe", action="append", help="Fact/sublemma override key=value (repeatable)")
    p_diff.add_argument("-m", "--moves", help="Comma-separated move sequence")
    p_diff.add_argument("--epistemic", type=int, default=30)
    p_diff.add_argument("--aleatoric", type=int, default=150)
    p_diff.add_argument("--seed", type=int, default=42)
    p_diff.add_argument("--json", action="store_true", help="Emit JSON diff report")
    p_diff.set_defaults(func=cmd_diff)

    p_sub = sub.add_parser(
        "submit-opinion",
        help="Extract a single judicial opinion (file or URL) and append deduplicated calibration record to JSONL",
    )
    src_grp = p_sub.add_mutually_exclusive_group(required=True)
    src_grp.add_argument("--file", help="Path to local judicial opinion (.txt/.md/.pdf)")
    src_grp.add_argument("--url", help="Public HTTP/HTTPS URL of a judicial opinion")
    p_sub.add_argument("--pack", "--domain-pack", dest="pack", default="appellate", help="Registered domain pack")
    p_sub.add_argument("--jurisdiction", required=True, help="Hierarchical jurisdiction path (e.g. us.fed.cir11)")
    p_sub.add_argument("--backend", choices=["offline", "decision", "auto", "gemini", "openai"], default="offline")
    p_sub.add_argument("--calibrations-dir", default="calibrations", help="Root calibrations directory")
    p_sub.add_argument("--opinions-only", action="store_true", help="Reject party/SG briefs before extracting")
    p_sub.set_defaults(func=cmd_submit_opinion)

    p_rec = sub.add_parser(
        "recalibrate",
        help="Recompile Bayesian weights & n_cases for a domain pack from stored JSONL calibration records",
    )
    p_rec.add_argument("--pack", "--domain-pack", dest="pack", default="appellate", help="Registered domain pack")
    p_rec.add_argument("--jurisdiction", default=None, help="Optional jurisdiction filter (e.g. us.fed.cir11)")
    p_rec.add_argument("--calibrations-dir", default="calibrations", help="Root calibrations directory")
    p_rec.add_argument("--domain", default=None, help="Optional domain name override")
    p_rec.add_argument("-o", "--output", required=True, help="Output recalibrated .lex file path")
    p_rec.set_defaults(func=cmd_recalibrate)

    p_eval = sub.add_parser(
        "eval-calibration",
        help="Evaluate held-out Brier score, BSS, and ECE via cross-validation",
    )
    p_eval.add_argument("--pack", "--domain-pack", dest="pack", default="appellate", help="Registered domain pack")
    p_eval.add_argument("--jurisdiction", default=None, help="Optional jurisdiction filter")
    p_eval.add_argument("--calibrations-dir", default="calibrations", help="Root calibrations directory")
    p_eval.add_argument("--folds", type=int, default=5, help="Cross-validation folds")
    p_eval.add_argument("--json", action="store_true", help="Emit JSON calibration report")
    p_eval.set_defaults(func=cmd_eval_calibration)

    p_emit = sub.add_parser(
        "emit-questions",
        help="Auto-generate official gemini-decision-1 JSON question schema directly from a .lex file",
    )
    p_emit.add_argument("file", help="Path to .lex program")
    p_emit.set_defaults(func=cmd_emit_questions)

    p_ch = sub.add_parser(
        "challenge",
        help="Record an adversarial doctrinal or empirical challenge against a .lex declaration",
    )
    p_ch.add_argument("file", help="Target .lex file")
    p_ch.add_argument("--target", required=True, help="Target rule, sublemma, or move name")
    p_ch.add_argument("--kind", required=True, choices=sorted(VALID_CHALLENGE_KINDS))
    p_ch.add_argument("--cite", required=True, help="Supporting primary authority citation")
    p_ch.add_argument("--summary", required=True, help="Concise explanation of the challenge")
    p_ch.add_argument("--challenger", default="anonymous", help="Challenger name or handle")
    p_ch.add_argument("--challenges-dir", default="challenges", help="Directory for challenge JSONL logs")
    p_ch.set_defaults(func=cmd_challenge)

    p_cmp = sub.add_parser(
        "compare-readings",
        help="Compare two competing legal readings on the same .lex module with CRN premise attribution",
    )
    p_cmp.add_argument("file", help="Path to .lex program")
    p_cmp.add_argument("--a-json", help="JSON dict of Reading A observations")
    p_cmp.add_argument("--b-json", help="JSON dict of Reading B observations")
    p_cmp.add_argument("--reading-a", action="append", help="Reading A key=value override (repeatable)")
    p_cmp.add_argument("--reading-b", action="append", help="Reading B key=value override (repeatable)")
    p_cmp.add_argument("--name-a", default="Reading A", help="Display label for Reading A")
    p_cmp.add_argument("--name-b", default="Reading B", help="Display label for Reading B")
    p_cmp.add_argument("-m", "--moves", help="Comma-separated move sequence")
    p_cmp.add_argument("--as-of", default=None, help="Temporal evaluation date (YYYY-MM-DD)")
    p_cmp.add_argument("-t", "--target", help="Target outcome for premise attribution")
    p_cmp.add_argument("--epistemic", type=int, default=30)
    p_cmp.add_argument("--aleatoric", type=int, default=150)
    p_cmp.add_argument("--seed", type=int, default=42)
    p_cmp.add_argument("--json", action="store_true", help="Emit JSON comparison")
    p_cmp.set_defaults(func=cmd_compare_readings)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
