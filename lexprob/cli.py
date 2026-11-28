"""Command-line interface for LexProb."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from lexprob.domains import list_domain_packs
from lexprob.engine import EvaluationResult, evaluate_scenario
from lexprob.ingest import ingest_corpus
from lexprob.parser import ParseError, parse_lex
from lexprob.report import render_html_report
from lexprob.site import build_site, collect_audit_entries
from lexprob.verifier import verify_program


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
    print(f"Moves executed : {', '.join(res.moves_executed) or '(none)'}")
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
    source = Path(args.file).read_text(encoding="utf-8")
    try:
        prog = parse_lex(source)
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
    source = Path(args.file).read_text(encoding="utf-8")
    try:
        prog = parse_lex(source)
    except ParseError as exc:
        print(f"PARSE ERROR: {exc}", file=sys.stderr)
        return 1
    vr = verify_program(prog)
    rows = collect_audit_entries(prog)
    domain_name = prog.domain.name if prog.domain else "(unknown)"
    ungrounded_names = [f"{r['kind']}:{r['name']}" for r in rows if r["status"] == "UNGROUNDED"]
    unpinned_names = [f"{r['kind']}:{r['name']}" for r in rows if r["status"] == "UNPINNED"]
    issues = [dict(i, declaration=f"{r['kind']}:{r['name']}") for r in rows for i in r["cite_issues"]]
    n_errors = sum(1 for i in issues if i["severity"] == "error")
    n_warnings = len(issues) - n_errors
    gate_ok = vr.ok and (
        not args.strict or (not ungrounded_names and not unpinned_names and n_errors == 0)
    )
    rc = 0 if gate_ok else 1

    if args.json:
        print(
            json.dumps(
                {
                    "file": str(args.file),
                    "domain": domain_name,
                    "verified": vr.ok,
                    "strict": bool(args.strict),
                    "gate_ok": gate_ok,
                    "ungrounded_count": len(ungrounded_names),
                    "ungrounded_items": ungrounded_names,
                    "unpinned_count": len(unpinned_names),
                    "unpinned_items": unpinned_names,
                    "citation_errors": n_errors,
                    "citation_warnings": n_warnings,
                    "citation_issues": issues,
                    "entries": rows,
                },
                indent=2,
            )
        )
        return rc

    if args.markdown:
        print(f"## Doctrinal & Calibration Audit — `{domain_name}`\n")
        print("| Kind | Name | Jurisdiction | Rule Type / Layer | `n_cases` | Status | Pinpoint Citations |")
        print("| :--- | :--- | :--- | :--- | :---: | :---: | :--- |")
        for r in rows:
            jur = f"`{r['jurisdiction']}`" if r["jurisdiction"] else "—"
            nc = f"`n={r['n_cases']}`" if r["n_cases"] is not None else "—"
            status = r["status"] if r["grounded"] else f"**{r['status']}**"
            cite_str = "; ".join(r["cites"]) if r["cites"] else "*(none)*"
            print(f"| `{r['kind']}` | `{r['name']}` | {jur} | {r['layer']} | {nc} | {status} | {cite_str} |")
        if issues:
            print("\n**Citation issues**\n")
            for i in issues:
                print(f"- `{i['code']}` ({i['severity']}) `{i['declaration']}`: {i['message']} — {i['cite']}")
        return rc

    print(f"\n=== Doctrinal & Calibration Audit :: {domain_name} ===")
    print(
        f"File: {args.file}  |  Static Verification: {'OK' if vr.ok else 'FAILED'}  |  "
        f"Declarations: {len(rows)}  |  Ungrounded: {len(ungrounded_names)}  |  Unpinned: {len(unpinned_names)}  |  "
        f"Citation issues: {n_errors} error(s), {n_warnings} warning(s)\n"
    )
    print(
        f"{'Kind':<9} {'Name':<30} {'Jurisdiction':<18} {'Type / Layer':<34} "
        f"{'n_cases':<8} {'Status':<14} Pinpoint Citations"
    )
    print("-" * 140)
    for r in rows:
        jur = r["jurisdiction"] or "-"
        nc = f"n={r['n_cases']}" if r["n_cases"] is not None else "-"
        status = r["status"] if r["grounded"] else f"{r['status']} [!]"
        cite_str = "; ".join(r["cites"][:3]) if r["cites"] else "(missing citation)"
        if len(r["cites"]) > 3:
            cite_str += f" (+{len(r['cites']) - 3} more)"
        print(
            f"{r['kind']:<9} {r['name']:<30} {jur:<18} {r['layer']:<34} "
            f"{nc:<8} {status:<14} {cite_str}"
        )

    if issues:
        print("\nCitation issues:")
        for i in issues:
            print(f"  [{i['severity'].upper()} {i['code']}] {i['declaration']}: {i['message']}: {i['cite']!r}")
    if ungrounded_names:
        print(f"\nWARNING: {len(ungrounded_names)} ungrounded item(s): {', '.join(ungrounded_names)}")
    if unpinned_names:
        print(f"WARNING: {len(unpinned_names)} unpinned item(s): {', '.join(unpinned_names)}")
    if not ungrounded_names and not unpinned_names and n_errors == 0:
        print(f"\nAUDIT PASS: All {len(rows)} moves, sublemmas, and rules cite pinpointed primary legal authority.\n")
    elif args.strict:
        print("\nAUDIT FAILED (--strict): fix the ungrounded/unpinned declarations and citation errors above.\n")
    else:
        print()
    return rc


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


def cmd_run(args: argparse.Namespace) -> int:
    source = Path(args.file).read_text(encoding="utf-8")
    prog = parse_lex(source)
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
    source = Path(args.file).read_text(encoding="utf-8")
    prog = parse_lex(source)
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
    p_audit.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero unless every declaration is GROUNDED (pinpointed) with no citation errors",
    )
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

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
