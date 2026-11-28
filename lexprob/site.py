"""Static public formalization website generator (Lean Blueprints x worksinprogress.co aesthetic)."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from lexprob.ast_nodes import BinaryExpr, Expr, IdentExpr, Program, UnaryExpr
from lexprob.challenges import Challenge, load_challenges
from lexprob.citations import (
    GROUNDED,
    UNGROUNDED,
    UNPINNED,
    assess_declaration,
    is_valid_primary_citation,
)
from lexprob.domains import list_domain_packs
from lexprob.engine import EvaluationResult, _topological_rules, evaluate_scenario
from lexprob.ingest import ingest_corpus
from lexprob.parser import load_lex_file, parse_lex
from lexprob.report import _serialize_program_for_js
from lexprob.sandbox_events import EVENT_CONTROLS_JS
from lexprob.verifier import VerificationResult, verify_program


JURISDICTION_TIERS: List[Tuple[str, str, str]] = [
    ("us.const", "U.S. Constitution", "Constitutional baseline & federal supremacy"),
    ("us.supreme", "U.S. Supreme Court", "Binding national precedent & federal rules"),
    ("us.fed.cir", "Federal Courts of Appeals", "Circuit-level binding appellate doctrine"),
    ("us.fed.dist", "Federal District Courts", "Federal trial-court rules & local standards"),
    ("us.state.supreme", "State Supreme Courts", "Highest state-law authority"),
    ("us.state.app", "State Appellate Courts", "Intermediate state appellate courts (DCA / App.)"),
    ("us.state.trial", "State Trial Courts", "State trial-court procedure & findings"),
    ("model", "Model Codes & Restatements", "Restatements, U.C.C., and persuasive model rules"),
]


def classify_jurisdiction_tier(path: str) -> str:
    """Map a hierarchical jurisdiction string (e.g. 'us.fed.cir11', 'us.fl.dca') to a canonical tier key."""
    p = (path or "").strip().lower()
    if not p:
        return "unspecified"
    if p == "us.const" or p.startswith("us.const."):
        return "us.const"
    if p == "us.supreme" or p.startswith("us.supreme.") or p == "us.scotus":
        return "us.supreme"
    if p.startswith("us.fed.cir") or p.startswith("us.fed.app"):
        return "us.fed.cir"
    if p.startswith("us.fed.dist") or p.startswith("us.fed.trial"):
        return "us.fed.dist"
    if p.startswith("model.") or p == "model":
        return "model"
    # Generalize us.<state>.supreme | dca/app | trial
    parts = p.split(".")
    if len(parts) >= 3 and parts[0] == "us" and parts[1] not in ("const", "supreme", "fed"):
        level = parts[2]
        if level in ("supreme", "sup", "high"):
            return "us.state.supreme"
        if level in ("dca", "app", "appeals", "appellate", "interm"):
            return "us.state.app"
        if level in ("trial", "cir", "dist", "superior", "county"):
            return "us.state.trial"
    if p.startswith("us.fed"):
        return "us.fed.cir"
    return "model"


def _collect_idents(expr: Optional[Expr], out: Set[str]) -> None:
    if expr is None:
        return
    if isinstance(expr, IdentExpr):
        out.add(expr.name)
    elif isinstance(expr, UnaryExpr):
        _collect_idents(expr.operand, out)
    elif isinstance(expr, BinaryExpr):
        _collect_idents(expr.left, out)
        _collect_idents(expr.right, out)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug or "domain"


def _audit_citations_status(cites: List[str], ungrounded_flag: bool) -> Tuple[bool, bool, str]:
    """Return (grounded, has_pinpoint, status_label) via canonical `lexprob.citations`."""
    status, _ = assess_declaration(cites, ungrounded_flag=ungrounded_flag)
    if status == GROUNDED:
        return True, True, "GROUNDED"
    if status == UNPINNED:
        return True, False, "MISSING_PINPOINT"
    return False, False, "UNGROUNDED"


def collect_audit_entries(
    program: Program,
    open_challenges: Optional[List[Challenge]] = None,
) -> List[Dict[str, Any]]:
    """Build structured doctrinal & calibration audit rows for moves, sublemmas, and rules."""
    dom_jur = getattr(program.domain, "jurisdiction", "") if program.domain else ""
    ch_counts: Dict[str, int] = {}
    for ch in open_challenges or []:
        if ch.status == "open":
            ch_counts[ch.target_symbol] = ch_counts.get(ch.target_symbol, 0) + 1
    rows: List[Dict[str, Any]] = []
    for m in program.moves:
        cites = list(getattr(m, "cites", []) or [])
        jur = getattr(m, "jurisdiction", "") or dom_jur
        grounded, has_pinpoint, status = _audit_citations_status(
            cites, bool(getattr(m, "ungrounded", False))
        )
        rows.append(
            {
                "kind": "move",
                "name": m.name,
                "jurisdiction": jur,
                "layer": "Formal Skeleton (Procedural Move)",
                "n_cases": None,
                "grounded": grounded and has_pinpoint,
                "has_pinpoint": has_pinpoint,
                "status": status,
                "open_challenges": ch_counts.get(m.name, 0),
                "cites": cites,
                "description": m.description,
            }
        )
    for sl in getattr(program, "sublemmas", []) or []:
        if sl.weigh is not None:
            layer = "Probabilistic Sublemma (Logistic)"
            n_cases: Optional[int] = sl.n_cases
        elif sl.prob is not None:
            layer = "Probabilistic Sublemma (Beta)"
            n_cases = sl.n_cases
        else:
            layer = "Formal Sublemma (Deterministic Expr)"
            n_cases = None
        cites = list(sl.cites or [])
        jur = getattr(sl, "jurisdiction", "") or dom_jur
        grounded, has_pinpoint, status = _audit_citations_status(cites, bool(sl.ungrounded))
        rows.append(
            {
                "kind": "sublemma",
                "name": sl.name,
                "jurisdiction": jur,
                "layer": layer,
                "n_cases": n_cases,
                "grounded": grounded and has_pinpoint,
                "has_pinpoint": has_pinpoint,
                "status": status,
                "open_challenges": ch_counts.get(sl.name, 0),
                "cites": cites,
                "description": sl.description,
            }
        )
    for r in program.rules:
        if r.weigh is not None:
            layer = "Balancing Standard (Logistic)"
            n_cases = r.n_cases
        elif r.prob is not None:
            layer = "Probabilistic Rule (Beta)"
            n_cases = r.n_cases
        else:
            layer = "Deterministic Gate"
            n_cases = None
        cites = list(r.cites or [])
        jur = getattr(r, "jurisdiction", "") or dom_jur
        grounded, has_pinpoint, status = _audit_citations_status(cites, bool(r.ungrounded))
        rows.append(
            {
                "kind": "rule",
                "name": r.name,
                "jurisdiction": jur,
                "layer": layer,
                "n_cases": n_cases,
                "grounded": grounded and has_pinpoint,
                "has_pinpoint": has_pinpoint,
                "status": status,
                "open_challenges": ch_counts.get(r.name, 0),
                "cites": cites,
                "description": r.description,
            }
        )
    return rows


def _render_dependency_svg(program: Program) -> str:
    """Render an inline SVG Doctrinal Dependency & Jurisdiction Graph."""
    dom_jur = getattr(program.domain, "jurisdiction", "") if program.domain else ""
    sublemmas = getattr(program, "sublemmas", []) or []
    rules = _topological_rules(program.rules)

    # Layout in two clean columns: Left = Probabilistic Sublemmas, Right = Formal Rules / Gates
    col_left_x = 30
    col_right_x = 470
    box_w = 340
    box_h = 56
    gap_y = 20
    pad_top = 44

    n_rows = max(len(sublemmas), len(rules), 1)
    svg_h = max(220, pad_top + n_rows * (box_h + gap_y) + 28)
    svg_w = 840

    sl_pos: Dict[str, Tuple[int, int]] = {}
    rule_pos: Dict[str, Tuple[int, int]] = {}

    nodes_svg: List[str] = []
    edges_svg: List[str] = []

    # Column headers
    nodes_svg.append(
        f'<text x="{col_left_x}" y="24" font-size="11" font-weight="700" fill="#625E55" '
        f'letter-spacing="1.2">PROBABILISTIC SUBLEMMAS (LEAF PREDICATES)</text>'
    )
    nodes_svg.append(
        f'<text x="{col_right_x}" y="24" font-size="11" font-weight="700" fill="#625E55" '
        f'letter-spacing="1.2">FORMAL SKELETON (GATES &amp; OVERRIDES)</text>'
    )

    for idx, sl in enumerate(sublemmas):
        x = col_left_x
        y = pad_top + idx * (box_h + gap_y)
        sl_pos[sl.name] = (x, y)
        jur = getattr(sl, "jurisdiction", "") or dom_jur or "—"
        if sl.expr is not None:
            fill, stroke, badge = "#EEF3F5", "#2E5266", "expr"
        elif sl.n_cases == 0:
            fill, stroke, badge = "#F9EAE7", "#9B3B2E", "prior_only (n=0)"
        elif sl.n_cases >= 10:
            fill, stroke, badge = "#E5F1EC", "#3B6E5C", f"n={sl.n_cases}"
        elif sl.n_cases >= 3:
            fill, stroke, badge = "#FBF3E0", "#B07B27", f"n={sl.n_cases}"
        else:
            fill, stroke, badge = "#F9EAE7", "#9B3B2E", f"n={sl.n_cases}"
        nodes_svg.append(
            f'<g class="graph-node" data-node="{html.escape(sl.name)}" style="cursor:pointer;" tabindex="0" role="button">'
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<text x="{x+12}" y="{y+22}" font-family="ui-monospace, Menlo, monospace" font-size="12.5" font-weight="600" fill="#1C1B18">{html.escape(sl.name)}</text>'
            f'<text x="{x+12}" y="{y+42}" font-size="11" fill="#625E55">jurisdiction: {html.escape(jur)}</text>'
            f'<text x="{x+box_w-12}" y="{y+22}" text-anchor="end" font-size="11" font-weight="700" fill="{stroke}">{html.escape(badge)}</text>'
            f'</g>'
        )

    for idx, r in enumerate(rules):
        x = col_right_x
        y = pad_top + idx * (box_h + gap_y)
        rule_pos[r.name] = (x, y)
        jur = getattr(r, "jurisdiction", "") or dom_jur or "—"
        is_prob = r.weigh is not None or r.prob is not None
        fill = "#FBF3E0" if is_prob else "#FFFFFF"
        stroke = "#9B3B2E" if r.overrides else ("#B07B27" if is_prob else "#2E5266")
        tag = f"→ {r.yields}" if r.yields else "state"
        nodes_svg.append(
            f'<g class="graph-node" data-node="{html.escape(r.name)}" style="cursor:pointer;" tabindex="0" role="button">'
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<text x="{x+12}" y="{y+22}" font-family="ui-monospace, Menlo, monospace" font-size="12" font-weight="600" fill="#1C1B18">{html.escape(r.name)}</text>'
            f'<text x="{x+12}" y="{y+42}" font-size="11" fill="#625E55">{html.escape(jur)} · {html.escape(tag)}</text>'
            f'</g>'
        )

    # Sublemma -> Rule dependency edges
    for r in rules:
        idents: Set[str] = set()
        _collect_idents(r.when, idents)
        if r.weigh:
            for t in r.weigh.terms:
                _collect_idents(t.expr, idents)
        rx, ry = rule_pos[r.name]
        for ident in sorted(idents):
            if ident in sl_pos:
                sx, sy = sl_pos[ident]
                x1, y1 = sx + box_w, sy + box_h // 2
                x2, y2 = rx, ry + box_h // 2
                cx = (x1 + x2) // 2
                edges_svg.append(
                    f'<path d="M {x1} {y1} C {cx} {y1}, {cx} {y2}, {x2} {y2}" '
                    f'fill="none" stroke="#3B6E5C" stroke-width="1.4" stroke-opacity="0.7" marker-end="url(#arrow-dep)"/>'
                )

    # Rule override edges (dashed terracotta on right margin)
    for r in rules:
        rx, ry = rule_pos[r.name]
        for ov in r.overrides:
            if ov in rule_pos:
                ox, oy = rule_pos[ov]
                x1, y1 = rx + box_w, ry + box_h // 2
                x2, y2 = ox + box_w, oy + box_h // 2
                arc_x = rx + box_w + 22
                edges_svg.append(
                    f'<path d="M {x1} {y1} C {arc_x} {y1}, {arc_x} {y2}, {x2} {y2}" '
                    f'fill="none" stroke="#9B3B2E" stroke-width="1.3" stroke-dasharray="4,3" marker-end="url(#arrow-ov)"/>'
                )

    return f"""
    <svg viewBox="0 0 {svg_w + 30} {svg_h}" width="100%" height="auto" role="img" aria-label="Doctrinal Dependency and Jurisdiction Graph">
      <defs>
        <marker id="arrow-dep" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#3B6E5C"/>
        </marker>
        <marker id="arrow-ov" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#9B3B2E"/>
        </marker>
      </defs>
      {''.join(edges_svg)}
      {''.join(nodes_svg)}
    </svg>
    """


_SHARED_CSS = """
  :root {
    --bg: #FAF8F4;
    --surface: #FFFFFF;
    --ink: #1C1B18;
    --muted: #625E55;
    --border: #E5E0D5;
    --accent: #9B3B2E;
    --slate: #2E5266;
    --sage: #3B6E5C;
    --ochre: #B07B27;
    --bar-bg: #EFECE4;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.6;
  }
  .page { max-width: 1040px; margin: 0 auto; padding: 48px 24px 80px; }
  header { border-bottom: 2px solid var(--ink); padding-bottom: 20px; margin-bottom: 36px; }
  .kicker {
    text-transform: uppercase; letter-spacing: 0.12em; font-size: 12px;
    font-weight: 700; color: var(--accent); margin-bottom: 8px;
  }
  h1 {
    font-family: Georgia, "Iowan Old Style", "Times New Roman", serif;
    font-size: 36px; line-height: 1.18; margin: 0 0 10px; font-weight: 600;
  }
  h2 {
    font-family: Georgia, "Iowan Old Style", serif;
    font-size: 22px; margin: 38px 0 14px; padding-bottom: 6px;
    border-bottom: 1px solid var(--border);
  }
  .subtitle { color: var(--muted); font-size: 16px; margin: 0; }
  a { color: var(--slate); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 6px; padding: 20px 24px; margin-bottom: 24px;
  }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 28px;
  }
  @media (max-width: 760px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
  .kpi {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 6px; padding: 16px 18px;
  }
  .kpi-val {
    font-family: Georgia, serif; font-size: 30px; font-weight: 600;
    color: var(--ink); line-height: 1.1;
  }
  .kpi-lbl {
    font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em;
    color: var(--muted); margin-top: 6px;
  }
  code {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.86em; background: #F3EFE6; padding: 2px 5px; border-radius: 3px;
  }
  .pill {
    display: inline-block; font-size: 11px; text-transform: uppercase;
    letter-spacing: 0.05em; padding: 2px 8px; border-radius: 99px;
    background: #EFECE4; color: var(--muted); font-weight: 600;
  }
  .pill-ok { background: #E4F0EB; color: var(--sage); }
  .pill-warn { background: #F9EAE7; color: var(--accent); }
  .pill-bounty {
    background: #FBF3E0; color: #8A5D12; border: 1px solid #E5D1A2;
    cursor: pointer; font-family: inherit;
  }
  .pill-bounty:hover { background: #F5E6C4; }
  .pill-jur { background: #E4EEF2; color: var(--slate); text-transform: none; letter-spacing: 0; }
  .map-table th, .map-table td { text-align: center; }
  .map-table th:first-child, .map-table td:first-child { text-align: left; font-weight: 600; }
  .delta-pos { color: var(--sage); font-weight: 600; }
  .delta-neg { color: var(--accent); font-weight: 600; }
  .dist-row {
    display: grid; grid-template-columns: 230px 1fr 110px;
    gap: 14px; align-items: center; margin: 10px 0;
  }
  .dist-bar-wrap {
    position: relative; height: 16px; background: var(--bar-bg);
    border-radius: 3px; overflow: hidden;
  }
  .dist-bar { height: 100%; background: var(--slate); transition: width 0.2s ease; }
  .sublemma-bar { background: var(--sage); }
  .dist-num { text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; font-size: 13.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
  th { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
  .domain-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  @media (max-width: 760px) { .domain-grid { grid-template-columns: 1fr; } }
  .domain-card h3 { font-family: Georgia, serif; margin: 0 0 8px; font-size: 20px; }
  .sandbox-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
  @media (max-width: 760px) { .sandbox-grid { grid-template-columns: 1fr; } }
  .ctrl {
    display: flex; justify-content: space-between; align-items: center;
    padding: 6px 0; border-bottom: 1px dashed var(--border); font-size: 13px;
  }
  .ctrl select {
    font-size: 12px; padding: 2px 6px; border: 1px solid var(--border);
    border-radius: 4px; background: var(--bg); color: var(--ink);
  }
  .legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12.5px; color: var(--muted); margin-bottom: 10px; }
  .swatch { display: inline-block; width: 11px; height: 11px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
  .note { font-size: 13px; color: var(--muted); margin-top: 8px; }
  .graph-node:hover rect { stroke-width: 2.6; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.08)); }
  .graph-node.selected rect { stroke-width: 3; }
  .inspector-box {
    margin-top: 14px; padding: 14px 16px; border: 1px solid var(--border);
    border-left: 4px solid var(--slate); border-radius: 4px; background: var(--bg);
    font-size: 13.5px;
  }
  tr.row-highlight { background: #FBF3E0; transition: background 0.3s ease; }
  .filter-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 14px; }
  .filter-bar label { font-size: 12.5px; color: var(--muted); font-weight: 600; }
  .filter-bar select {
    font-size: 13px; padding: 5px 10px; border: 1px solid var(--border);
    border-radius: 4px; background: var(--bg); color: var(--ink);
  }
  .copy-btn {
    margin-top: 6px; font-size: 11.5px; padding: 3px 8px; border: 1px solid var(--border);
    border-radius: 4px; background: var(--surface); color: var(--slate); cursor: pointer;
  }
  .copy-btn:hover { background: var(--bg); }
  .onboard-card {
    background: var(--surface); border: 1.5px solid var(--accent);
    border-radius: 6px; padding: 22px 24px; margin-bottom: 30px;
  }
  .onboard-steps {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 14px 0 16px;
  }
  @media (max-width: 760px) { .onboard-steps { grid-template-columns: 1fr; } }
  .step-box {
    background: var(--bg); border: 1px solid var(--border); border-radius: 5px; padding: 12px 14px;
    font-size: 13px;
  }
  .step-num {
    font-family: Georgia, serif; font-weight: 700; color: var(--accent); font-size: 14px;
    margin-bottom: 4px;
  }
  .prompt-box {
    display: flex; gap: 12px; align-items: center; justify-content: space-between;
    background: #F3EFE6; border: 1px solid var(--border); border-radius: 5px;
    padding: 12px 14px;
  }
  .prompt-box code { background: transparent; padding: 0; font-size: 12.5px; line-height: 1.45; }
  .primary-btn {
    flex-shrink: 0; font-size: 13px; font-weight: 600; padding: 8px 14px;
    border: none; border-radius: 4px; background: var(--accent); color: #FFFFFF; cursor: pointer;
  }
  .primary-btn:hover { opacity: 0.92; }
"""


def _render_domain_page(
    program: Program,
    vr: VerificationResult,
    result: EvaluationResult,
    entries: List[Dict[str, Any]],
    scenario_links: str = "",
) -> str:
    assert program.domain is not None
    dom_name = program.domain.name
    dom_desc = program.domain.description
    dom_jur = getattr(program.domain, "jurisdiction", "") or "unspecified"
    svg_graph = _render_dependency_svg(program)
    prog_json = json.dumps(_serialize_program_for_js(program, result))

    audit_rows_html: List[str] = []
    entries_by_name: Dict[str, Dict[str, Any]] = {}
    for e in entries:
        entries_by_name[e["name"]] = e
        jur_badge = f'<span class="pill pill-jur">{html.escape(e["jurisdiction"] or "—")}</span>'
        if e["n_cases"] == 0:
            nc = '<span class="pill pill-bounty">prior_only (n=0)</span>'
        elif e["n_cases"] is not None:
            nc = f'<code>n={e["n_cases"]}</code>'
        else:
            nc = "—"
        st = e.get("status", "GROUNDED" if e["grounded"] else "UNGROUNDED")
        status = (
            '<span class="pill pill-ok">GROUNDED</span>'
            if st == "GROUNDED"
            else f'<span class="pill pill-warn">{html.escape(st)}</span>'
        )
        n_ch = int(e.get("open_challenges", 0) or 0)
        if n_ch > 0:
            status += f' <span class="pill pill-bounty">CONTESTED ({n_ch} open)</span>'
        cites = "<br>".join(html.escape(c) for c in e["cites"]) if e["cites"] else "<em>(missing)</em>"
        audit_rows_html.append(
            f"<tr id='audit-{html.escape(e['name'])}'>"
            f"<td><code>{html.escape(e['kind'])}</code></td>"
            f"<td><code>{html.escape(e['name'])}</code></td>"
            f"<td>{jur_badge}</td>"
            f"<td>{html.escape(e['layer'])}</td>"
            f"<td>{nc}</td>"
            f"<td>{status}</td>"
            f"<td style='color:var(--muted);font-size:12.5px;'>{cites}</td>"
            f"</tr>"
        )
    entries_json = json.dumps(entries_by_name)

    badge_cls = "pill-ok" if vr.ok else "pill-warn"
    badge_txt = "STATICALLY VERIFIED" if vr.ok else f"FAILED ({len(vr.errors)} ERRORS)"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(dom_name)} | LexProb Formalization Blueprint</title>
<style>{_SHARED_CSS}</style>
</head>
<body>
<div class="page">
  <div style="margin-bottom:16px;font-size:13.5px;"><a href="index.html">&larr; Back to Public Formalization Scoreboard</a></div>
  <header>
    <div class="kicker">The LexProb Project &mdash; Open Legal Formalization Registry</div>
    <h1>{html.escape(dom_name)}</h1>
    <p class="subtitle">{html.escape(dom_desc)}</p>
    <div style="margin-top:14px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;">
      <span class="pill {badge_cls}">{badge_txt}</span>
      <span class="pill pill-jur">jurisdiction: {html.escape(dom_jur)}</span>
      <span class="pill">{len(program.moves)} moves</span>
      <span class="pill">{len(getattr(program, 'sublemmas', []))} sublemmas</span>
      <span class="pill">{len(program.rules)} rules</span>
    </div>
  </header>

  <h2>1. Doctrinal Dependency &amp; Jurisdiction Graph</h2>
  <div class="card">
    <div class="legend">
      <span><span class="swatch" style="background:#E5F1EC;border:1px solid #3B6E5C;"></span>Calibrated Sublemma (n &ge; 10)</span>
      <span><span class="swatch" style="background:#FBF3E0;border:1px solid #B07B27;"></span>Moderate Calibration (3 &le; n &lt; 10)</span>
      <span><span class="swatch" style="background:#F9EAE7;border:1px solid #9B3B2E;"></span>Low Sample / Prior (n &lt; 3)</span>
      <span><span class="swatch" style="background:#FFFFFF;border:1px solid #2E5266;"></span>Formal Gate</span>
      <span><span class="swatch" style="background:#9B3B2E;"></span>Dashed = Override Hierarchy</span>
    </div>
    {svg_graph}
    <div id="node-inspector" class="inspector-box">
      <strong>Click any node above</strong> to inspect its jurisdiction, calibration sample size, doctrinal description, and pinpoint citations.
    </div>
  </div>

  <h2>2. Doctrinal &amp; Calibration Audit Table</h2>
  <div class="card" style="overflow-x:auto;">
    <table>
      <thead>
        <tr>
          <th>Kind</th><th>Name</th><th>Jurisdiction</th><th>Rule Type / Layer</th>
          <th>n_cases</th><th>Status</th><th>Pinpoint Citations</th>
        </tr>
      </thead>
      <tbody>
        {''.join(audit_rows_html)}
      </tbody>
    </table>
  </div>

  <h2>3. Interactive &ldquo;What-If&rdquo; Sandbox</h2>
  <div class="card">
    <p class="note" style="margin-top:0">Adjust facts, override formal-skeleton sublemmas, or edit the event sequence to run 1,500 Monte Carlo draws live in your browser.</p>
    {scenario_links}
    <p>{html.escape(result.scenario_description)}</p>
    <div class="sandbox-grid">
      <div>
        <h3 style="margin-top:0;font-size:15px;">Facts &amp; Factors</h3>
        <div id="fact-controls"></div>
        <div id="sublemma-controls-wrap" style="display:none;">
          <h3 style="margin-top:18px;font-size:15px;">Sublemma Overrides</h3>
          <div id="sublemma-controls"></div>
        </div>
        <h3 style="margin-top:18px;font-size:15px;">Procedural Moves</h3>
        <div id="move-controls"></div>
        <h4>Event trace (first draw)</h4><pre id="event-trace" style="white-space:pre-wrap"></pre>
      </div>
      <div>
        <h3 style="margin-top:0;font-size:15px;">Live Outcome Distribution</h3>
        <div id="live-results"></div><p id="live-reasons"></p>
        <div id="live-sublemmas-wrap" style="display:none;margin-top:20px;">
          <h3 style="margin-top:0;font-size:15px;">Live Sublemma Pass Rates</h3>
          <div id="live-sublemmas"></div>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
const PROGRAM = {prog_json};
const AUDIT_ENTRIES = {entries_json};

function selectGraphNode(name) {{
  document.querySelectorAll(".graph-node").forEach(el => {{
    el.classList.toggle("selected", el.dataset.node === name);
  }});
  document.querySelectorAll("tr.row-highlight").forEach(tr => tr.classList.remove("row-highlight"));
  const info = AUDIT_ENTRIES[name];
  const box = document.getElementById("node-inspector");
  if (info && box) {{
    const cites = (info.cites && info.cites.length) ? info.cites.join(" ; ") : "(none)";
    const nc = info.n_cases !== null && info.n_cases !== undefined ? ` · n_cases=${{info.n_cases}}` : "";
    box.innerHTML =
      `<div style="margin-bottom:4px;"><code>${{info.kind}}</code> <strong><code>${{info.name}}</code></strong> ` +
      `<span class="pill pill-jur">${{info.jurisdiction || "—"}}</span> <span class="pill">${{info.layer}}${{nc}}</span></div>` +
      (info.description ? `<div style="margin-bottom:4px;">${{info.description}}</div>` : "") +
      `<div style="font-size:12.5px;color:var(--muted);"><strong>Authorities:</strong> ${{cites}}</div>`;
  }}
  const row = document.getElementById("audit-" + name);
  if (row) {{
    row.classList.add("row-highlight");
    row.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
  }}
}}

document.querySelectorAll(".graph-node").forEach(el => {{
  el.addEventListener("click", () => selectGraphNode(el.dataset.node));
  el.addEventListener("keydown", e => {{
    if (e.key === "Enter" || e.key === " ") {{ e.preventDefault(); selectGraphNode(el.dataset.node); }}
  }});
}});

function evalExpr(node, env) {{
  if (!node) return true;
  if (node.t === "lit") return node.v;
  if (node.t === "id") return env[node.n];
  if (node.t === "un") {{
    const v = evalExpr(node.a, env);
    return node.op === "not" ? !v : -Number(v);
  }}
  if (node.t === "bin") {{
    if (node.op === "and") return Boolean(evalExpr(node.l, env)) && Boolean(evalExpr(node.r, env));
    if (node.op === "or") return Boolean(evalExpr(node.l, env)) || Boolean(evalExpr(node.r, env));
    const l = evalExpr(node.l, env), r = evalExpr(node.r, env);
    if (node.op === "==") return l === r;
    if (node.op === "!=") return l !== r;
    if (node.op === "<") return Number(l) < Number(r);
    if (node.op === "<=") return Number(l) <= Number(r);
    if (node.op === ">") return Number(l) > Number(r);
    if (node.op === ">=") return Number(l) >= Number(r);
    if (node.op === "+") return Number(l) + Number(r);
    if (node.op === "-") return Number(l) - Number(r);
    if (node.op === "*") return Number(l) * Number(r);
    if (node.op === "/") return Number(l) / Number(r);
  }}
  return false;
}}
function sigmoid(x) {{ return 1 / (1 + Math.exp(-x)); }}

const factState = {{}};
const sublemmaOverride = {{}};
let activeMoves = [...PROGRAM.initial_moves];
const movesByName = Object.fromEntries(PROGRAM.moves.map(m => [m.name, m]));

PROGRAM.facts.forEach(f => {{
  const obs = PROGRAM.initial_obs[f.name];
  if (f.type === "bool") {{
    if (obs === "True" || obs === "true") factState[f.name] = true;
    else if (obs === "False" || obs === "false") factState[f.name] = false;
    else factState[f.name] = f.prior_params[0] >= 0.5;
  }} else if (f.type === "float") {{
    const parsed = parseFloat(obs);
    if (!Number.isNaN(parsed)) factState[f.name] = parsed;
    else if (f.prior_kind === "beta") factState[f.name] = f.prior_params[0] / (f.prior_params[0] + f.prior_params[1]);
    else factState[f.name] = 0.5;
  }}
}});
(PROGRAM.sublemmas || []).forEach(sl => {{
  const obs = PROGRAM.initial_obs[sl.name];
  if (obs === "True" || obs === "true") sublemmaOverride[sl.name] = "true";
  else if (obs === "False" || obs === "false") sublemmaOverride[sl.name] = "false";
  else sublemmaOverride[sl.name] = "auto";
}});

{EVENT_CONTROLS_JS}

function renderControls() {{
  const fc = document.getElementById("fact-controls");
  fc.innerHTML = "";
  PROGRAM.facts.forEach(f => {{
    const row = document.createElement("div");
    row.className = "ctrl";
    if (f.type === "bool") {{
      row.innerHTML = `<label><input type="checkbox" ${{factState[f.name] ? "checked" : ""}} /> <code>${{f.name}}</code></label>`;
      row.querySelector("input").addEventListener("change", e => {{ factState[f.name] = e.target.checked; runSandbox(); }});
    }} else if (f.type === "float") {{
      const val = factState[f.name];
      row.innerHTML = `<label><code>${{f.name}}</code></label><span><input type="range" min="0" max="1" step="0.05" value="${{val.toFixed(2)}}" /> <strong class="val-lbl">${{val.toFixed(2)}}</strong></span>`;
      const inp = row.querySelector("input"), lbl = row.querySelector(".val-lbl");
      inp.addEventListener("input", e => {{ factState[f.name] = parseFloat(e.target.value); lbl.textContent = factState[f.name].toFixed(2); runSandbox(); }});
    }}
    fc.appendChild(row);
  }});
  const sublemmas = PROGRAM.sublemmas || [];
  if (sublemmas.length > 0) {{
    document.getElementById("sublemma-controls-wrap").style.display = "block";
    document.getElementById("live-sublemmas-wrap").style.display = "block";
    const sc = document.getElementById("sublemma-controls");
    sc.innerHTML = "";
    sublemmas.forEach(sl => {{
      const row = document.createElement("div");
      row.className = "ctrl";
      const cur = sublemmaOverride[sl.name] || "auto";
      row.innerHTML = `<label><code>${{sl.name}}</code></label><select>
        <option value="auto" ${{cur === "auto" ? "selected" : ""}}>Auto (${{sl.expr ? "derived" : sl.n_cases === 0 ? "uncalibrated prior" : "model"}})</option>
        <option value="true" ${{cur === "true" ? "selected" : ""}}>Force True</option>
        <option value="false" ${{cur === "false" ? "selected" : ""}}>Force False</option>
      </select>`;
      row.querySelector("select").addEventListener("change", e => {{ sublemmaOverride[sl.name] = e.target.value; runSandbox(); }});
      sc.appendChild(row);
    }});
  }}
  renderMoveControls();
}}

function runSandbox() {{
  const N = 1500;
  const eventTrace = [];
  const reasons = new Set();
  const counts = {{}};
  PROGRAM.outcomes.forEach(o => counts[o] = 0);
  const sublemmas = PROGRAM.sublemmas || [];
  const slCounts = {{}};
  sublemmas.forEach(sl => slCounts[sl.name] = 0);
  for (let i = 0; i < N; i++) {{
    const env = Object.assign({{}}, factState);
    PROGRAM.states.forEach(s => env[s.name] = s.observed ?? s.initial);
    applyEvents(env, i === 0 ? eventTrace : null);
    for (const sl of sublemmas) {{
      const ov = sublemmaOverride[sl.name];
      let val = false;
      if (ov === "true") val = true;
      else if (ov === "false") val = false;
      else if (sl.expr) val = Boolean(evalExpr(sl.expr, env));
      else if (sl.weigh) {{
        let z = sl.weigh.bias;
        for (const t of sl.weigh.terms) {{
          const v = evalExpr(t.expr, env);
          z += t.w * (v === true ? 1 : v === false ? 0 : Number(v));
        }}
        val = Math.random() < sigmoid(z);
      }} else if (sl.prob !== null && sl.prob !== undefined) val = Math.random() < sl.prob;
      env[sl.name] = val;
      if (val) slCounts[sl.name] += 1;
    }}
    const suppressed = new Set();
    let chosen = null;
    for (const r of PROGRAM.rules) {{
      if (suppressed.has(r.name)) continue;
      if (!evalExpr(r.when, env)) continue;
      Object.entries(r.sets).forEach(([k, ex]) => env[k] = evalExpr(ex, env));
      r.overrides.forEach(ov => suppressed.add(ov));
      if (r.yields && chosen === null) {{
        if (r.weigh) {{
          let z = r.weigh.bias;
          for (const t of r.weigh.terms) {{
            const v = evalExpr(t.expr, env);
            z += t.w * (v === true ? 1 : v === false ? 0 : Number(v));
          }}
          if (Math.random() < sigmoid(z)) chosen = r.yields;
          else if (r.else_yields) chosen = r.else_yields;
        }} else if (r.prob !== null) {{
          if (Math.random() < r.prob) chosen = r.yields;
          else if (r.else_yields) chosen = r.else_yields;
        }} else chosen = r.yields;
        if (chosen && r.description) reasons.add(r.description);
      }}
    }}
    counts[chosen || PROGRAM.default_outcome] += 1;
  }}
  showEventTrace(eventTrace);
  for (const sl of sublemmas) {{
    if (sl.expr && slCounts[sl.name] === N && sl.description) reasons.add(sl.description);
  }}
  document.getElementById("live-reasons").textContent = [...reasons].join(" ");
  document.getElementById("live-results").innerHTML = PROGRAM.outcomes.map(o => {{
    const pct = (counts[o] / N) * 100;
    return `<div class="dist-row" style="grid-template-columns:180px 1fr 56px;"><div><code>${{o}}</code></div><div class="dist-bar-wrap"><div class="dist-bar" style="width:${{pct.toFixed(1)}}%"></div></div><div class="dist-num">${{pct.toFixed(1)}}%</div></div>`;
  }}).join("");
  if (sublemmas.length > 0) {{
    document.getElementById("live-sublemmas").innerHTML = sublemmas.map(sl => {{
      const pct = (slCounts[sl.name] / N) * 100;
      return `<div class="dist-row" style="grid-template-columns:180px 1fr 56px;"><div><code>${{sl.name}}</code></div><div class="dist-bar-wrap"><div class="dist-bar sublemma-bar" style="width:${{pct.toFixed(1)}}%"></div></div><div class="dist-num">${{pct.toFixed(1)}}%</div></div>`;
    }}).join("");
  }}
}}
renderControls();
runSandbox();
</script>
</body>
</html>
"""


def _render_skill_md() -> str:
    """Return a self-contained, machine-readable agent onboarding guide (site/skill.md)."""
    return """---
name: lexprob-contributor
description: Claim an open legal formalization or corpus-calibration task from tasks.json, author or calibrate a .lex module, pass zero-trust static verification (lexprob check, E047 lex superior, lexprob audit, pytest), and open a PR.
version: "1.0"
---

# LexProb Agent Contributor Skill

Welcome! You are helping build an open, machine-checked library of legal doctrine separating **formal deductive skeletons** from **empirically calibrated probabilistic sublemmas**.

## Step-by-Step Workflow

1. **Inspect the Open Queue (`tasks.json` / `TASKS.json`)**
   - Fetch `tasks.json` (or read `TASKS.json` in the repository root).
   - Pick any entry with `"status": "open"`. Note its `id`, `domain`, `jurisdiction`, `task_type` (`skeleton` | `calibrate` | `circuit_split` | `state_override`), `target_n_cases`, `primary_authorities`, and `verify_cmd`.

2. **Follow the Two-Layer Architecture**
   - **Formal Deductive Skeleton (`state`, `move`, `rule`, `overrides`)**: Author strictly from settled primary legal authority (constitutions, statutes, federal/state rules, binding precedent, Restatements). Attach pinpoint Bluebook `cite: [...]`, `jurisdiction: "<path>"`, and crisp `description:` to every declaration.
   - **Probabilistic Sublemmas (`sublemma`)**: Model open-textured evaluative prongs as Boolean leaf predicates calibrated from judicial opinions (`weigh: { ... } -> logistic` or `prob: p` with `n_cases: N`).

3. **Minimal `.lex` Example**
   ```lex
   domain ExampleDoctrine {
     description: "Concise doctrinal summary."
     jurisdiction: "us.supreme"
     outcomes: [relief_granted, relief_denied]
     default_outcome: relief_denied
   }

   fact threshold_met: bool ~ bernoulli(0.75)
   fact factor_strength: float ~ beta(3.0, 2.0)

   state preserved: bool = false

   move timely_objection {
     actor: appellant
     jurisdiction: "us.supreme"
     description: "Contemporaneous objection preserving the issue for review."
     sets: { preserved = true }
     cite: ["Fed. R. Crim. P. 51(b)"]
   }

   sublemma prong_satisfied {
     jurisdiction: "us.supreme"
     description: "Evaluative prong calibrated from judicial opinions."
     weigh: { 2.0 * factor_strength, bias: -1.0 } -> logistic
     n_cases: 12
     cite: ["United States v. Olano, 507 U.S. 725, 734 (1993)"]
   }

   rule strict_conjunctive_gate {
     jurisdiction: "us.supreme"
     description: "Strict conjunctive rule with zero compensatory leakage."
     when: threshold_met and preserved and prong_satisfied
     yields: relief_granted
     cite: ["Fed. R. Crim. P. 52(b)"]
   }
   ```

4. **Jurisdictional Inheritance (`extends`) & Supremacy (`lex superior` — Static Check `E047`)**
   - Avoid duplicating federal/national skeletons! Extend a parent `.lex` module directly:
     ```lex
     domain EleventhCircuitAppellate extends "compiled_appellate.lex" {
       description: "11th Circuit appellate rules extending federal SCOTUS baseline."
       jurisdiction: "us.fed.cir11"
     }
     ```
   - Hierarchical paths:
     - Federal: `us.const` > `us.supreme` > `us.fed.cir*` > `us.fed.dist`
     - State: `us.const` > `us.supreme` > `us.<state>.supreme` > `us.<state>.app` (or `us.<state>.dca`) > `us.<state>.trial`
     - Persuasive model codes: `model.restatement`, `model.ucc` (may be overridden by any court)
   - `lexprob check` enforces `E047` across merged parent+child rules: a lower-court rule **cannot** `overrides` a binding higher-court rule within the same vertical hierarchy.

5. **Correlated Leaf Sublemmas (`correlate`)**
   - When evaluative leaf sublemmas are empirically correlated (e.g., *Olano* Prong 3 prejudice and Prong 4 fairness/integrity), declare a Gaussian-copula correlation (`-0.99 <= rho <= 0.99`) that preserves exact marginals while modeling joint dependence:
     ```lex
     correlate {
       affects_substantial_rights,
       impugns_fairness_integrity,
       rho: 0.60,
       cite: ["Rosales-Mireles v. United States, 585 U.S. 129, 137-39 (2018)"]
     }
     ```

6. **Git-Native Opinion Calibration (`submit-opinion` & `recalibrate`)**
   - Any external agent can submit individual public-domain judicial opinions (from a local file or HTTP/HTTPS URL) into the deduplicated JSONL store (`calibrations/<pack>/<jurisdiction>/records.jsonl`) and recompile calibrated Bayesian weights without storing copyrighted raw text:
     ```bash
     # Submit a single opinion (offline or with GEMINI_API_KEY via --backend decision)
     python3 -m lexprob.cli submit-opinion --url https://example.gov/opinion.txt \\
       --pack appellate --jurisdiction us.fed.cir11 --backend offline --opinions-only

     # Recalibrate a .lex module from all deduplicated records in calibrations/
     python3 -m lexprob.cli recalibrate --pack appellate --jurisdiction us.fed.cir11 \\
       -o examples/cir11_calibrated_appellate.lex
     ```
   - Or batch-calibrate a local folder of opinions with `gemini-decision-1`:
     ```bash
     export GEMINI_API_KEY="your-key"
     python3 -m lexprob.cli ingest /path/to/opinions -o out/calibrated.lex \\
       --pack appellate --opinions-only --backend decision
     ```

7. **Run the Zero-Trust Verification Gate**
   ```bash
   python3 -m lexprob.cli check <your_file.lex>
   python3 -m lexprob.cli audit <your_file.lex>
   python3 -m pytest -v
   ```
   - Ensure **0 errors**, **0 E047 violations**, and **0 ungrounded declarations**.

8. **Open a Pull Request**
   - Update the task status in `TASKS.json` (when fully verified), include the output of `python3 -m lexprob.cli audit <your_file.lex> --markdown` in the PR description, and submit!
"""


def _load_open_tasks(tasks_path: Optional[Path]) -> List[Dict[str, Any]]:
    if tasks_path is None or not tasks_path.exists():
        return []
    try:
        raw = json.loads(tasks_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = raw.get("tasks", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    return [t for t in items if isinstance(t, dict)]


_MAP_COLUMNS: List[Tuple[str, str]] = [
    ("const_scotus", "U.S. Const / SCOTUS"),
    ("fed_cir", "Fed. Circuit"),
    ("fed_dist", "Fed. District"),
    ("state_sup", "State Supreme"),
    ("state_app_trial", "State App / Trial"),
    ("model", "Model / Restatement"),
]


def _tier_to_map_col(tier: str) -> Optional[str]:
    if tier in ("us.const", "us.supreme"):
        return "const_scotus"
    if tier == "us.fed.cir":
        return "fed_cir"
    if tier == "us.fed.dist":
        return "fed_dist"
    if tier == "us.state.supreme":
        return "state_sup"
    if tier in ("us.state.app", "us.state.trial"):
        return "state_app_trial"
    if tier == "model":
        return "model"
    return None


def _render_law_map_section(
    domain_summaries: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
) -> str:
    """Render the visual 'Map of U.S. Law' (Domain x Jurisdiction Coverage Grid)."""
    # Collect domain -> col -> {verified: Optional[filename], open: int}
    grid: Dict[str, Dict[str, Dict[str, Any]]] = {}
    slug_by_domain: Dict[str, str] = {}

    _SUBJECT_TO_MAP_DOMAIN = {
        "crimpro": "criminal_procedure",
        "civpro": "civil_procedure",
        "civpro-12b6": "civil_procedure",
        "admin": "administrative",
        "corporate": "corporate",
        "evidence": "evidence",
        "health": "health",
        "appellate": "appellate",
        "contracts": "contracts",
        "torts": "torts",
        "constitutional": "constitutional",
        "property": "property",
        "ip": "ip",
    }

    for d in domain_summaries:
        raw_key = str(d.get("map_domain") or d.get("pack_name") or _slugify(d["name"])).lower()
        key = _SUBJECT_TO_MAP_DOMAIN.get(raw_key, raw_key)
        slug_by_domain[key] = d["filename"]
        col = _tier_to_map_col(classify_jurisdiction_tier(d.get("jurisdiction", "")))
        if col:
            cell = grid.setdefault(key, {}).setdefault(col, {"verified": None, "open": 0})
            if d.get("verified"):
                cell["verified"] = d["filename"]

    for t in tasks:
        key = str(t.get("domain", "")).strip().lower()
        if not key:
            continue
        col = _tier_to_map_col(classify_jurisdiction_tier(str(t.get("jurisdiction", ""))))
        if not col:
            continue
        cell = grid.setdefault(key, {}).setdefault(col, {"verified": None, "open": 0})
        status = str(t.get("status", "open")).lower()
        if status == "verified":
            cell["verified"] = cell["verified"] or slug_by_domain.get(key) or "#"
        else:
            cell["open"] += 1

    canonical_order = [
        "appellate",
        "contracts",
        "torts",
        "criminal_procedure",
        "civil_procedure",
        "evidence",
        "health",
        "corporate",
        "administrative",
        "constitutional",
        "property",
        "ip",
    ]
    ordered_domains = [d for d in canonical_order if d in grid] + sorted(
        d for d in grid if d not in canonical_order
    )
    if not ordered_domains:
        return ""

    header_cols = "".join(f"<th>{html.escape(lbl)}</th>" for _, lbl in _MAP_COLUMNS)
    rows_html: List[str] = []
    for dom_key in ordered_domains:
        label = dom_key.replace("_", " ").title()
        tds: List[str] = [f"<td>{html.escape(label)}</td>"]
        for col_key, _ in _MAP_COLUMNS:
            cell = grid.get(dom_key, {}).get(col_key)
            if not cell:
                tds.append('<td><span style="color:#C8C2B4;">&mdash;</span></td>')
            elif cell["verified"]:
                href = cell["verified"]
                if href != "#":
                    tds.append(f'<td><a class="pill pill-ok" href="{html.escape(href)}">Verified</a></td>')
                else:
                    tds.append('<td><span class="pill pill-ok">Verified</span></td>')
            elif cell["open"] > 0:
                cnt_lbl = f"Open ({cell['open']})" if cell["open"] > 1 else "Open Bounty"
                tds.append(
                    f'<td><button type="button" class="pill pill-bounty" '
                    f'onclick="jumpToQueue(\'{html.escape(dom_key)}\')">{html.escape(cnt_lbl)}</button></td>'
                )
            else:
                tds.append('<td><span style="color:#C8C2B4;">&mdash;</span></td>')
        rows_html.append("<tr>" + "".join(tds) + "</tr>")

    return f"""
  <h2>Map of U.S. Law &mdash; Domain &times; Jurisdiction Coverage Matrix</h2>
  <div class="card" style="overflow-x:auto;">
    <table class="map-table">
      <thead>
        <tr><th>Legal Domain</th>{header_cols}</tr>
      </thead>
      <tbody>
        {''.join(rows_html)}
      </tbody>
    </table>
    <p class="note">Click any <strong>Verified</strong> cell to open its formalization blueprint, or click an <strong>Open Bounty</strong> cell to jump straight to that domain in the Agent Donation Queue below.</p>
  </div>
"""


def _render_circuit_split_preview(repo_root: Path) -> str:
    """Render a compact Circuit-Split Diff Preview card when the 11th Cir example exists."""
    base_path = repo_root / "examples" / "compiled_appellate.lex"
    cir11_path = repo_root / "examples" / "eleventh_circuit_appellate.lex"
    if not (base_path.exists() and cir11_path.exists()):
        return ""
    try:
        from lexprob.diff import diff_programs

        prog_a = load_lex_file(base_path)
        prog_b = load_lex_file(cir11_path)
        diff = diff_programs(
            prog_a,
            prog_b,
            scenario_name="Eleventh Circuit Perfunctory Abandonment (Sapuppo)",
            n_epistemic=15,
            n_aleatoric=80,
            seed=42,
        )
    except Exception:
        return ""

    data = diff.to_dict()
    out_rows: List[str] = []
    for o in data.get("outcome_diffs", []):
        pa = float(o.get("prob_a", 0.0)) * 100.0
        pb = float(o.get("prob_b", 0.0)) * 100.0
        delta = float(o.get("delta", 0.0)) * 100.0
        if pa < 0.05 and pb < 0.05:
            continue
        sign = "+" if delta > 0 else ""
        cls = "delta-pos" if delta > 0.05 else ("delta-neg" if delta < -0.05 else "")
        out_rows.append(
            f"<tr>"
            f"<td><code>{html.escape(str(o.get('outcome', '')))}</code></td>"
            f"<td>{pa:5.1f}%</td>"
            f"<td>{pb:5.1f}%</td>"
            f"<td class='{cls}'>{sign}{delta:5.1f} pp</td>"
            f"</tr>"
        )
    only_b_rules = data.get("only_in_b", {}).get("rules", [])
    rule_notes = []
    for r in only_b_rules[:3]:
        if isinstance(r, dict):
            rname = r.get("name", "")
            rcites = "; ".join(r.get("cites", [])[:2])
            rule_notes.append(f"<code>{html.escape(str(rname))}</code> ({html.escape(rcites)})")
        else:
            rule_notes.append(f"<code>{html.escape(str(r))}</code>")
    diff_rules_html = (
        "<p class='note'><strong>Circuit-specific rule(s) in Eleventh Circuit:</strong> "
        + ", ".join(rule_notes)
        + "</p>"
        if rule_notes
        else ""
    )

    return f"""
  <h2>Circuit-Split Diff Preview &mdash; SCOTUS Base vs. Eleventh Circuit</h2>
  <div class="card">
    <p class="note" style="margin-top:0">
      Comparing <code>{html.escape(str(data.get('domain_a', 'AppellateReview')))}</code>
      (<span class="pill pill-jur">{html.escape(str(data.get('jurisdiction_a', 'us.supreme')))}</span>)
      vs. <code>{html.escape(str(data.get('domain_b', 'EleventhCircuitAppellate')))}</code>
      (<span class="pill pill-jur">{html.escape(str(data.get('jurisdiction_b', 'us.fed.cir11')))}</span>)
      on scenario <strong>{html.escape(str(data.get('scenario_name', '')))}</strong> using Common Random Numbers.
    </p>
    <table>
      <thead>
        <tr><th>Outcome</th><th>SCOTUS Base</th><th>Eleventh Circuit</th><th>&Delta; (Forum Shift)</th></tr>
      </thead>
      <tbody>
        {''.join(out_rows)}
      </tbody>
    </table>
    {diff_rules_html}
    <p class="note" style="margin-bottom:0;">Reproduce via CLI: <code>python3 -m lexprob.cli diff examples/compiled_appellate.lex examples/eleventh_circuit_appellate.lex -s "Eleventh Circuit Perfunctory Abandonment (Sapuppo)"</code></p>
  </div>
"""


def _render_donate_queue_section(tasks: List[Dict[str, Any]]) -> str:
    if not tasks:
        return ""
    open_tasks = [t for t in tasks if str(t.get("status", "open")).lower() == "open"]
    verified_count = sum(1 for t in tasks if str(t.get("status", "")).lower() == "verified")
    domains_sorted = sorted({str(t.get("domain", "")) for t in open_tasks if t.get("domain")})
    jurs_sorted = sorted({str(t.get("jurisdiction", "")) for t in open_tasks if t.get("jurisdiction")})
    types_sorted = sorted({str(t.get("task_type", "")) for t in open_tasks if t.get("task_type")})

    rows_html: List[str] = []
    for t in open_tasks:
        tid = str(t.get("id", ""))
        dom = str(t.get("domain", ""))
        jur = str(t.get("jurisdiction", ""))
        ttype = str(t.get("task_type", ""))
        target_n = t.get("target_n_cases", "")
        auths = t.get("primary_authorities", [])
        auth_str = "; ".join(str(a) for a in auths[:2]) if isinstance(auths, list) else str(auths)
        verify_cmd = str(t.get("verify_cmd", "python3 -m lexprob.cli check <file.lex>"))
        prompt_cmd = (
            f'Claim task {tid} ({dom} @ {jur}, type={ttype}) from TASKS.json per CONTRIBUTING_AGENTS.md '
            f'and verify with: {verify_cmd}'
        )
        rows_html.append(
            f"<tr class='task-row' data-domain='{html.escape(dom)}' data-jur='{html.escape(jur)}' data-type='{html.escape(ttype)}'>"
            f"<td><code>{html.escape(tid)}</code></td>"
            f"<td><strong>{html.escape(dom)}</strong></td>"
            f"<td><span class='pill pill-jur'>{html.escape(jur)}</span></td>"
            f"<td><span class='pill'>{html.escape(ttype)}</span></td>"
            f"<td>{html.escape(str(target_n)) if target_n else '—'}</td>"
            f"<td style='font-size:12.5px;color:var(--muted);'>{html.escape(auth_str)}</td>"
            f"<td><code class='task-prompt' style='font-size:11.5px;display:block;white-space:pre-wrap;'>{html.escape(prompt_cmd)}</code>"
            f"<button type='button' class='copy-btn' onclick='copyTaskPrompt(this)'>Copy Agent Prompt</button></td>"
            f"</tr>"
        )
    dom_opts = "".join(f'<option value="{html.escape(d)}">{html.escape(d)}</option>' for d in domains_sorted)
    jur_opts = "".join(f'<option value="{html.escape(j)}">{html.escape(j)}</option>' for j in jurs_sorted)
    type_opts = "".join(f'<option value="{html.escape(tp)}">{html.escape(tp)}</option>' for tp in types_sorted)

    return f"""
  <h2 id="open-queue">3. Donate an Agent &mdash; Open Formalization Queue</h2>
  <div class="card" style="overflow-x:auto;">
    <p class="note" style="margin-top:0">
      <strong><span id="open-task-count">{len(open_tasks)}</span> open bounties</strong> ({verified_count} verified in queue).
      Want to donate coding-agent or <code>gemini-decision-1</code> compute? Follow
      <code>CONTRIBUTING_AGENTS.md</code>, claim any task below, pass the zero-trust
      <code>lexprob check</code> + <code>E047</code> <em>lex superior</em> + <code>lexprob audit</code> gate, and open a PR.
    </p>
    <div class="filter-bar">
      <label>Domain:
        <select id="filter-domain" onchange="filterTasks()">
          <option value="">All Domains</option>
          {dom_opts}
        </select>
      </label>
      <label>Jurisdiction:
        <select id="filter-jur" onchange="filterTasks()">
          <option value="">All Jurisdictions</option>
          {jur_opts}
        </select>
      </label>
      <label>Task Type:
        <select id="filter-type" onchange="filterTasks()">
          <option value="">All Types</option>
          {type_opts}
        </select>
      </label>
    </div>
    <table>
      <thead>
        <tr>
          <th>Task ID</th><th>Domain</th><th>Jurisdiction</th><th>Type</th>
          <th>Target n</th><th>Primary Authorities</th><th>Copyable Agent Prompt</th>
        </tr>
      </thead>
      <tbody id="task-tbody">
        {''.join(rows_html)}
      </tbody>
    </table>
  </div>
  <script>
  function filterTasks() {{
    const d = document.getElementById("filter-domain").value;
    const j = document.getElementById("filter-jur").value;
    const t = document.getElementById("filter-type").value;
    let visible = 0;
    document.querySelectorAll(".task-row").forEach(row => {{
      const ok = (!d || row.dataset.domain === d) &&
                 (!j || row.dataset.jur === j) &&
                 (!t || row.dataset.type === t);
      row.style.display = ok ? "" : "none";
      if (ok) visible++;
    }});
    const lbl = document.getElementById("open-task-count");
    if (lbl) lbl.textContent = String(visible);
  }}
  function copyTaskPrompt(btn) {{
    const code = btn.previousElementSibling;
    if (!code) return;
    const text = code.textContent || "";
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(() => {{
        btn.textContent = "Copied!";
        setTimeout(() => {{ btn.textContent = "Copy Agent Prompt"; }}, 1400);
      }});
    }}
  }}
  </script>
"""


def _render_index_page(
    domain_summaries: List[Dict[str, Any]],
    tier_counts: Dict[str, int],
    tasks: Optional[List[Dict[str, Any]]] = None,
    circuit_split_html: str = "",
) -> str:
    total_domains = len(domain_summaries)
    total_rules = sum(d["n_rules"] for d in domain_summaries)
    total_sublemmas = sum(d["n_sublemmas"] for d in domain_summaries)
    total_decls = sum(d["n_decls"] for d in domain_summaries)
    total_grounded = sum(d["n_grounded"] for d in domain_summaries)
    grounded_pct = (total_grounded / total_decls * 100.0) if total_decls else 100.0

    max_tier = max(tier_counts.values(), default=1) or 1
    tier_rows: List[str] = []
    for key, label, desc in JURISDICTION_TIERS:
        cnt = tier_counts.get(key, 0)
        bar_w = (cnt / max_tier) * 100.0 if cnt else 0.0
        tier_rows.append(
            f"""
            <div class="dist-row">
              <div><strong>{html.escape(label)}</strong><div style="font-size:12px;color:var(--muted);">{html.escape(desc)}</div></div>
              <div class="dist-bar-wrap"><div class="dist-bar" style="width:{bar_w:.1f}%"></div></div>
              <div class="dist-num">{cnt} decls</div>
            </div>
            """
        )

    cards_html: List[str] = []
    for d in domain_summaries:
        badge_cls = "pill-ok" if d["verified"] else "pill-warn"
        badge_txt = "VERIFIED" if d["verified"] else "FAILED"
        cards_html.append(
            f"""
            <div class="card domain-card">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span class="pill {badge_cls}">{badge_txt}</span>
                <span class="pill pill-jur">{html.escape(d["jurisdiction"] or "multi-level")}</span>
              </div>
              <h3><a href="{html.escape(d["filename"])}">{html.escape(d["name"])}</a></h3>
              <p class="note" style="margin:0 0 12px;">{html.escape(d["description"])}</p>
              <div style="font-size:13px;color:var(--muted);margin-bottom:10px;">
                <strong>{d["n_moves"]}</strong> moves &middot;
                <strong>{d["n_sublemmas"]}</strong> sublemmas &middot;
                <strong>{d["n_rules"]}</strong> rules &middot;
                <strong>{d["n_grounded"]}/{d["n_decls"]}</strong> grounded
              </div>
              <a href="{html.escape(d["filename"])}" style="font-weight:600;font-size:13.5px;">Open Formalization Blueprint &rarr;</a>
            </div>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>LexProb Public Formalization Scoreboard</title>
<style>{_SHARED_CSS}</style>
</head>
<body>
<div class="page">
  <header>
    <div class="kicker">The LexProb Project &mdash; Open Legal Formalization Registry</div>
    <h1>Public Formalization Scoreboard</h1>
    <p class="subtitle">An open, machine-checked registry of legal doctrine separating formal deductive skeletons from empirically calibrated probabilistic sublemmas across U.S. jurisdictional hierarchies.</p>
  </header>

  <div class="kpi-grid">
    <div class="kpi"><div class="kpi-val">{total_domains}</div><div class="kpi-lbl">Verified Domains</div></div>
    <div class="kpi"><div class="kpi-val">{total_rules}</div><div class="kpi-lbl">Formal Rules</div></div>
    <div class="kpi"><div class="kpi-val">{total_sublemmas}</div><div class="kpi-lbl">Calibrated Sublemmas</div></div>
    <div class="kpi"><div class="kpi-val">{grounded_pct:.0f}%</div><div class="kpi-lbl">Citation Grounding</div></div>
  </div>

  <div class="onboard-card">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <div class="kicker" style="margin-bottom:2px;">Zero-Friction Agent Onboarding</div>
        <h2 style="margin:0;border:none;padding:0;font-size:21px;">Donate an Agent to Formalize the Law</h2>
      </div>
      <div style="display:flex;gap:12px;font-size:13px;font-weight:600;">
        <a href="skill.md">View <code>skill.md</code> &rarr;</a>
        <a href="tasks.json">View <code>tasks.json</code> &rarr;</a>
      </div>
    </div>
    <div class="onboard-steps">
      <div class="step-box"><div class="step-num">1. Copy the prompt</div>Grab the one-click instruction below (or pick a specific bounty in the queue).</div>
      <div class="step-box"><div class="step-num">2. Paste into any coding agent</div>Works with Claude Code, Antigravity, Codex, or Gemini CLI.</div>
      <div class="step-box"><div class="step-num">3. Verify &amp; open a PR</div>Agent claims a task, passes <code>lexprob check</code> &amp; <code>audit</code>, and opens a PR.</div>
    </div>
    <div class="prompt-box">
      <code id="global-agent-prompt">Read skill.md (or CONTRIBUTING_AGENTS.md) and tasks.json, claim an open legal formalization task, verify it with lexprob check and lexprob audit, and open a PR.</code>
      <button type="button" class="primary-btn" onclick="copyGlobalPrompt(this)">Copy Prompt</button>
    </div>
  </div>

  {_render_law_map_section(domain_summaries, tasks or [])}
  {circuit_split_html}

  <h2>1. Jurisdictional Hierarchy Coverage (Lex Superior)</h2>
  <div class="card">
    {''.join(tier_rows)}
    <p class="note">Declarations are tracked across the vertical supremacy ladder (U.S. Constitution &rarr; SCOTUS &rarr; Federal Circuit &rarr; Federal District &rarr; State Supreme &rarr; State Appellate &rarr; State Trial &rarr; Model/Restatement).</p>
  </div>

  <h2>2. Formalized Legal Domains</h2>
  <div class="domain-grid">
    {''.join(cards_html)}
  </div>
  {_render_donate_queue_section(tasks or [])}
</div>
<script>
function copyGlobalPrompt(btn) {{
  const el = document.getElementById("global-agent-prompt");
  if (!el) return;
  const text = el.textContent || "";
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(text).then(() => {{
      btn.textContent = "Copied!";
      setTimeout(() => {{ btn.textContent = "Copy Prompt"; }}, 1400);
    }});
  }}
}}
function jumpToQueue(domainKey) {{
  const sel = document.getElementById("filter-domain");
  if (sel) {{
    sel.value = domainKey;
    if (typeof filterTasks === "function") filterTasks();
  }}
  const target = document.getElementById("open-queue");
  if (target) target.scrollIntoView({{ behavior: "smooth", block: "start" }});
}}
</script>
</body>
</html>
"""


def build_site(
    output_dir: Path,
    lex_files: Optional[List[Path]] = None,
    epistemic: int = 20,
    aleatoric: int = 80,
    seed: int = 42,
    tasks_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate a static public formalization website (`index.html` + `<domain>.html`)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    repo_root = Path(__file__).resolve().parent.parent
    resolved_tasks_path = tasks_path if tasks_path is not None else (repo_root / "TASKS.json")
    tasks = _load_open_tasks(resolved_tasks_path)

    program_entries: List[Tuple[str, str, Program]] = []
    if lex_files:
        for path in lex_files:
            prog = load_lex_file(path)
            assert prog.domain is not None
            slug = _slugify(prog.domain.name)
            program_entries.append((slug, slug, prog))
    else:
        seen_domain_names: Set[str] = set()
        default_appellate_corpus = repo_root / "examples" / "appellate_corpus"
        for pack in list_domain_packs():
            if pack.name == "appellate" and default_appellate_corpus.exists():
                _, lex_src = ingest_corpus(default_appellate_corpus, backend="offline", pack="appellate")
            else:
                lex_src = pack.compile_lex([])
            prog = parse_lex(lex_src)
            if prog.domain:
                seen_domain_names.add(prog.domain.name)
            slug = _slugify(pack.name)
            program_entries.append((slug, slug, prog))

        domain_dir = repo_root / "domains"
        if domain_dir.exists():
            for path in sorted(domain_dir.rglob("*.lex")):
                prog = load_lex_file(path)
                if prog.domain and prog.domain.name in seen_domain_names:
                    continue
                if prog.domain:
                    seen_domain_names.add(prog.domain.name)
                rel_parts = path.relative_to(domain_dir).with_suffix("").parts
                slug = _slugify("-".join(rel_parts))
                map_domain = rel_parts[0] if len(rel_parts) >= 2 else slug
                program_entries.append((slug, map_domain, prog))

    challenges_dir = repo_root / "challenges"
    all_open_challenges = load_challenges(challenges_dir, status="open")

    domain_summaries: List[Dict[str, Any]] = []
    tier_counts: Dict[str, int] = {}
    written_files: List[Path] = []

    for slug, map_domain, prog in program_entries:
        assert prog.domain is not None
        vr = verify_program(prog)
        dom_slug = _slugify(prog.domain.name)
        matching_ch = [
            c
            for c in all_open_challenges
            if slug in _slugify(c.target_file) or dom_slug in _slugify(c.target_file)
        ]
        entries = collect_audit_entries(prog, open_challenges=matching_ch)
        for e in entries:
            tier = classify_jurisdiction_tier(e["jurisdiction"])
            if tier != "unspecified":
                tier_counts[tier] = tier_counts.get(tier, 0) + 1

        filename = f"{slug}.html"
        scenarios = prog.scenarios or [None]
        filenames = [filename] + [f"{slug}--scenario-{i}.html" for i in range(2, len(scenarios) + 1)]
        for i, scenario in enumerate(scenarios):
            links = []
            if len(scenarios) > 1:
                for j, other in enumerate(scenarios):
                    label = html.escape(other.name)
                    links.append(f'<strong aria-current="page">{label}</strong>' if i == j
                                 else f'<a href="{filenames[j]}">{label}</a>')
            nav = '<nav aria-label="Scenarios">Scenarios · ' + ' · '.join(links) + '</nav>' if links else ""
            result = evaluate_scenario(prog, scenario=scenario, n_epistemic=epistemic,
                                       n_aleatoric=aleatoric, seed=seed,
                                       compute_trajectory=False, compute_sensitivity=False)
            page_path = output_dir / filenames[i]
            page_path.write_text(_render_domain_page(prog, vr, result, entries, nav), encoding="utf-8")
            written_files.append(page_path)

        domain_summaries.append(
            {
                "pack_name": slug,
                "map_domain": map_domain,
                "name": prog.domain.name,
                "description": prog.domain.description,
                "jurisdiction": getattr(prog.domain, "jurisdiction", ""),
                "filename": filename,
                "verified": vr.ok,
                "n_moves": len(prog.moves),
                "n_sublemmas": len(getattr(prog, "sublemmas", [])),
                "n_rules": len(prog.rules),
                "n_decls": len(entries),
                "n_grounded": sum(1 for e in entries if e["grounded"]),
            }
        )

    circuit_split_html = _render_circuit_split_preview(repo_root)
    index_path = output_dir / "index.html"
    index_path.write_text(
        _render_index_page(
            domain_summaries,
            tier_counts,
            tasks=tasks,
            circuit_split_html=circuit_split_html,
        ),
        encoding="utf-8",
    )
    written_files.insert(0, index_path)

    skill_path = output_dir / "skill.md"
    skill_path.write_text(_render_skill_md(), encoding="utf-8")
    written_files.append(skill_path)

    tasks_out_path = output_dir / "tasks.json"
    if resolved_tasks_path.exists():
        tasks_out_path.write_text(resolved_tasks_path.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        tasks_out_path.write_text(json.dumps({"tasks": []}, indent=2), encoding="utf-8")
    written_files.append(tasks_out_path)

    return {
        "output_dir": str(output_dir),
        "domains": domain_summaries,
        "files": [str(p) for p in written_files],
    }
