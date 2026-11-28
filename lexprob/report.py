"""Standalone interactive HTML report generator (editorial worksinprogress.co aesthetic)."""

from __future__ import annotations

import html
import json
from typing import Any, Dict, List

from lexprob.ast_nodes import BinaryExpr, Expr, IdentExpr, LiteralExpr, Program, UnaryExpr
from lexprob.engine import EvaluationResult, _topological_rules, condition_text
from lexprob.sandbox_events import EVENT_CONTROLS_JS


def _expr_to_json(expr: Expr) -> Dict[str, Any]:
    if isinstance(expr, LiteralExpr):
        return {"t": "lit", "v": expr.value}
    if isinstance(expr, IdentExpr):
        return {"t": "id", "n": expr.name}
    if isinstance(expr, UnaryExpr):
        return {"t": "un", "op": expr.op, "a": _expr_to_json(expr.operand)}
    if isinstance(expr, BinaryExpr):
        return {"t": "bin", "op": expr.op, "l": _expr_to_json(expr.left), "r": _expr_to_json(expr.right)}
    return {"t": "lit", "v": True}


def _serialize_program_for_js(program: Program, result: EvaluationResult) -> Dict[str, Any]:
    assert program.domain is not None
    ordered_rules = _topological_rules(program.rules)
    sublemmas = getattr(program, "sublemmas", []) or []
    state_observations = {}
    for state in program.states:
        value = result.observations_summary.get(state.name)
        if value is not None and not value.startswith("~ "):
            if state.var_type == "bool":
                state_observations[state.name] = value.lower() == "true"
            elif state.var_type == "float":
                state_observations[state.name] = float(value)
            else:
                state_observations[state.name] = value
    return {
        "domain": program.domain.name,
        "outcomes": program.domain.outcomes,
        "default_outcome": program.domain.default_outcome or program.domain.outcomes[-1],
        "facts": [
            {
                "name": f.name,
                "type": f.var_type,
                "prior_kind": f.prior.kind,
                "prior_params": list(f.prior.params),
                "description": f.description,
            }
            for f in program.facts
        ],
        "states": [
            {"name": s.name, "type": s.var_type, "initial": s.initial,
             "observed": state_observations.get(s.name)}
            for s in program.states
        ],
        "moves": [
            {
                "name": m.name,
                "actor": m.actor,
                "condition": condition_text(m.precondition),
                "description": m.description,
                "precondition": _expr_to_json(m.precondition) if m.precondition else None,
                "sets": {k: _expr_to_json(v) for k, v in m.sets.items()},
            }
            for m in program.moves
        ],
        "sublemmas": [
            {
                "name": sl.name,
                "description": sl.description,
                "prob": sl.prob,
                "weigh": {
                    "bias": sl.weigh.bias,
                    "terms": [{"w": t.weight, "expr": _expr_to_json(t.expr)} for t in sl.weigh.terms],
                }
                if sl.weigh
                else None,
                "expr": _expr_to_json(sl.expr) if sl.expr else None,
                "n_cases": sl.n_cases,
                "cites": sl.cites,
            }
            for sl in sublemmas
        ],
        "rules": [
            {
                "name": r.name,
                "description": r.description,
                "when": _expr_to_json(r.when),
                "overrides": r.overrides,
                "sets": {k: _expr_to_json(v) for k, v in r.sets.items()},
                "yields": r.yields,
                "else_yields": r.else_yields,
                "prob": r.prob,
                "weigh": {
                    "bias": r.weigh.bias,
                    "terms": [{"w": t.weight, "expr": _expr_to_json(t.expr)} for t in r.weigh.terms],
                }
                if r.weigh
                else None,
                "n_cases": r.n_cases,
                "cites": r.cites,
            }
            for r in ordered_rules
        ],
        "initial_moves": result.moves_executed,
        "initial_obs": result.observations_summary,
    }


def render_html_report(program: Program, result: EvaluationResult) -> str:
    """Render a self-contained interactive HTML report with editorial typography and live what-if sandbox."""
    res_json = json.dumps(result.to_dict())
    prog_json = json.dumps(_serialize_program_for_js(program, result))
    title = html.escape(f"{result.domain_name} — {result.scenario_name}")
    desc = html.escape(program.domain.description if program.domain else "")

    outcome_rows = []
    for o in result.outcomes:
        pct = o.mean * 100
        lo = o.ci_low * 100
        hi = o.ci_high * 100
        is_target = " target-row" if o.outcome == result.target_outcome else ""
        outcome_rows.append(
            f"""
            <div class="dist-row{is_target}">
              <div class="dist-label"><code>{html.escape(o.outcome)}</code></div>
              <div class="dist-bar-wrap">
                <div class="dist-bar" style="width:{pct:.1f}%"></div>
                <div class="ci-whisker" style="left:{lo:.1f}%; width:{max(0.4, hi - lo):.1f}%" title="90% Credible Interval: {lo:.1f}% – {hi:.1f}%"></div>
              </div>
              <div class="dist-num">{pct:5.1f}% <span class="ci-text">[{lo:.0f}–{hi:.0f}%]</span></div>
            </div>
            """
        )

    sublemma_stats = getattr(result, "sublemma_stats", None) or []
    sl_decls = {sl.name: sl for sl in (getattr(program, "sublemmas", []) or [])}
    sublemma_section_html = ""
    sec_num = 2
    if sublemma_stats:
        sl_rows = []
        for sl in sublemma_stats:
            pct = sl.pass_rate * 100
            lo = sl.ci_low * 100
            hi = sl.ci_high * 100
            decl = sl_decls.get(sl.name)
            cal_status = getattr(sl, "calibration_status", "")
            is_prior_only = cal_status == "prior_only" or (decl is not None and decl.expr is None and decl.n_cases == 0)
            ci_block = (
                '<span class="pill pill-prior">prior_only (n=0)</span>'
                if is_prior_only
                else f'<span class="ci-text">[{lo:.0f}–{hi:.0f}%]</span>'
            )
            whisker_html = (
                ""
                if is_prior_only
                else f'<div class="ci-whisker" style="left:{lo:.1f}%; width:{max(0.4, hi - lo):.1f}%" title="90% Credible Interval: {lo:.1f}% – {hi:.1f}%"></div>'
            )
            cites_html = (
                "<div class=\"sl-cites\">"
                + " &middot; ".join(html.escape(c) for c in sl.cites[:3])
                + "</div>"
                if sl.cites
                else ""
            )
            sl_rows.append(
                f"""
                <div class="sl-item">
                  <div class="dist-row sublemma-row">
                    <div class="dist-label"><code>{html.escape(sl.name)}</code></div>
                    <div class="dist-bar-wrap">
                      <div class="dist-bar sublemma-bar" style="width:{pct:.1f}%"></div>
                      {whisker_html}
                    </div>
                    <div class="dist-num">{pct:5.1f}% {ci_block}</div>
                  </div>
                  {cites_html}
                </div>
                """
            )
        sublemma_section_html = f"""
  <h2>{sec_num}. Formal Skeleton &mdash; Sublemma Pass Rates</h2>
  <div class="card">
    {''.join(sl_rows)}
    <p class="note">Each probabilistic sublemma evaluates an open-textured legal prong as a Boolean leaf inside the strict formal deductive skeleton. Dark whiskers show the 90% epistemic credible interval.</p>
  </div>
"""
        sec_num += 1

    traj_sec = sec_num
    sens_sec = sec_num + 1
    prov_sec = sec_num + 2
    sand_sec = sec_num + 3

    traj_rows = []
    for step in result.trajectory:
        label = "Baseline (no moves)" if step.move_name is None else f"{step.step_index}. {step.move_name}"
        target_p = step.distribution.get(result.target_outcome, 0.0) * 100
        top_out, top_p = max(step.distribution.items(), key=lambda kv: kv[1])
        traj_rows.append(
            f"""
            <tr>
              <td><strong>{html.escape(label)}</strong></td>
              <td><span class="pill">{html.escape(step.actor)}</span></td>
              <td class="num">{target_p:.1f}%</td>
              <td><code>{html.escape(top_out)}</code> ({top_p*100:.1f}%)</td>
            </tr>
            """
        )

    sens_rows = []
    for s in result.sensitivity[:10]:
        sign = "+" if s.delta >= 0 else ""
        cls = "pos" if s.delta >= 0 else "neg"
        bar_w = min(100.0, abs(s.delta) * 100.0)
        sens_rows.append(
            f"""
            <tr>
              <td><span class="pill pill-{html.escape(s.kind)}">{html.escape(s.kind)}</span> <code>{html.escape(s.name)}</code></td>
              <td>{html.escape(s.description)}</td>
              <td class="num {cls}">{sign}{s.delta*100:.1f} pp</td>
              <td><div class="mini-bar-track"><div class="mini-bar {cls}" style="width:{bar_w:.1f}%"></div></div></td>
            </tr>
            """
        )

    prov_rows = []
    for p in result.provenance[:12]:
        cites_html = "<br>".join(html.escape(c) for c in p.cites) if p.cites else "<em>(default / prior)</em>"
        prov_rows.append(
            f"""
            <tr>
              <td><code>{html.escape(p.outcome)}</code></td>
              <td><code>{html.escape(p.rule_name)}</code></td>
              <td class="num">{p.share_of_total*100:.1f}%</td>
              <td class="cite-cell">{cites_html}</td>
            </tr>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title} | LexProb Report</title>
<style>
  :root {{
    --bg: #FAF8F4;
    --surface: #FFFFFF;
    --ink: #1C1B18;
    --muted: #625E55;
    --border: #E5E0D5;
    --accent: #9B3B2E;
    --slate: #2E5266;
    --sage: #3B6E5C;
    --bar-bg: #EFECE4;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    line-height: 1.6;
  }}
  .page {{
    max-width: 960px;
    margin: 0 auto;
    padding: 48px 24px 80px;
  }}
  header {{
    border-bottom: 2px solid var(--ink);
    padding-bottom: 20px;
    margin-bottom: 36px;
  }}
  .kicker {{
    text-transform: uppercase;
    letter-spacing: 0.12em;
    font-size: 12px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 8px;
  }}
  h1 {{
    font-family: Georgia, "Iowan Old Style", "Times New Roman", serif;
    font-size: 34px;
    line-height: 1.2;
    margin: 0 0 10px;
    font-weight: 600;
  }}
  .subtitle {{
    color: var(--muted);
    font-size: 16px;
    margin: 0;
  }}
  .meta-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 20px;
    margin-top: 16px;
    font-size: 13px;
    color: var(--muted);
  }}
  h2 {{
    font-family: Georgia, "Iowan Old Style", serif;
    font-size: 22px;
    margin: 40px 0 14px;
    padding-bottom: 6px;
    border-bottom: 1px solid var(--border);
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 20px 24px;
    margin-bottom: 24px;
  }}
  code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.88em;
    background: #F3EFE6;
    padding: 2px 5px;
    border-radius: 3px;
  }}
  .dist-row {{
    display: grid;
    grid-template-columns: 230px 1fr 150px;
    gap: 14px;
    align-items: center;
    margin: 12px 0;
  }}
  .dist-bar-wrap {{
    position: relative;
    height: 18px;
    background: var(--bar-bg);
    border-radius: 3px;
    overflow: hidden;
  }}
  .dist-bar {{
    height: 100%;
    background: var(--slate);
    transition: width 0.2s ease;
  }}
  .target-row .dist-bar {{ background: var(--accent); }}
  .sublemma-bar {{ background: var(--sage); }}
  .sl-item {{
    padding-bottom: 8px;
    margin-bottom: 8px;
    border-bottom: 1px dashed var(--border);
  }}
  .sl-item:last-of-type {{ border-bottom: none; margin-bottom: 0; padding-bottom: 0; }}
  .sl-cites {{
    font-size: 12.5px;
    color: var(--muted);
    margin: -4px 0 4px 2px;
  }}
  .ci-whisker {{
    position: absolute;
    top: 7px;
    height: 4px;
    background: rgba(28, 27, 24, 0.72);
    border-radius: 2px;
  }}
  .dist-num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    font-size: 14px;
  }}
  .ci-text {{
    font-weight: 400;
    color: var(--muted);
    font-size: 12px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }}
  th, td {{
    text-align: left;
    padding: 10px 10px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }}
  th {{
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .pos {{ color: var(--sage); font-weight: 600; }}
  .neg {{ color: var(--accent); font-weight: 600; }}
  .pill {{
    display: inline-block;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    padding: 2px 7px;
    border-radius: 99px;
    background: #EFECE4;
    color: var(--muted);
    font-weight: 600;
  }}
  .pill-fact {{ background: #E4EEF2; color: var(--slate); }}
  .pill-move {{ background: #F5E6E3; color: var(--accent); }}
  .pill-sublemma {{ background: #E4F0EB; color: var(--sage); }}
  .pill-prior {{ background: #FBF3E0; color: #8A5D12; }}
  .mini-bar-track {{
    width: 110px;
    height: 8px;
    background: var(--bar-bg);
    border-radius: 4px;
    overflow: hidden;
  }}
  .mini-bar {{ height: 100%; }}
  .mini-bar.pos {{ background: var(--sage); }}
  .mini-bar.neg {{ background: var(--accent); }}
  .cite-cell {{ font-size: 13px; color: var(--muted); }}
  .sandbox-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
  }}
  @media (max-width: 720px) {{
    .sandbox-grid {{ grid-template-columns: 1fr; }}
    .dist-row {{ grid-template-columns: 1fr; gap: 4px; }}
  }}
  .ctrl {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 6px 0;
    border-bottom: 1px dashed var(--border);
    font-size: 13.5px;
  }}
  .ctrl label {{ cursor: pointer; }}
  .ctrl select {{
    font-size: 12.5px;
    padding: 2px 6px;
    border: 1px solid var(--border);
    border-radius: 4px;
    background: var(--bg);
    color: var(--ink);
  }}
  .note {{
    font-size: 13px;
    color: var(--muted);
    margin-top: 8px;
  }}
</style>
</head>
<body>
<div class="page">
  <header>
    <div class="kicker">The LexProb Project &mdash; LexProb Probabilistic Legal Verification Report</div>
    <h1>{title}</h1>
    <p>{html.escape(result.scenario_description)}</p>
    <p class="subtitle">{desc}</p>
    <div class="meta-strip">
      <span><strong>Target Outcome:</strong> <code>{html.escape(result.target_outcome)}</code></span>
      <span><strong>Draws:</strong> {result.n_epistemic_draws} epistemic &times; {result.n_aleatoric_draws} aleatoric</span>
      <span><strong>Moves Attempted:</strong> {html.escape(", ".join(result.moves_executed) or "(none)")}</span>
    </div>
  </header>

  <h2>1. Posterior Outcome Distribution (with 90% Credible Intervals)</h2>
  <div class="card">
    {''.join(outcome_rows)}
    <p class="note">Dark inner whiskers indicate the 90% epistemic credible interval reflecting corpus sample size (<code>n_cases</code>) on each calibrated rule or sublemma.</p>
  </div>
{sublemma_section_html}
  <h2>{traj_sec}. Move-by-Move Probability Trajectory</h2>
  <div class="card">
    <table>
      <thead>
        <tr><th>Step / Move</th><th>Actor</th><th class="num">P({html.escape(result.target_outcome)})</th><th>Leading Outcome</th></tr>
      </thead>
      <tbody>
        {''.join(traj_rows)}
      </tbody>
    </table>
  </div>

  <h2>{sens_sec}. Counterfactual Sensitivity Analysis</h2>
  <div class="card">
    <table>
      <thead>
        <tr><th>Input</th><th>Counterfactual Perturbation</th><th class="num">&Delta; P({html.escape(result.target_outcome)})</th><th>Magnitude</th></tr>
      </thead>
      <tbody>
        {''.join(sens_rows)}
      </tbody>
    </table>
  </div>

  <h2>{prov_sec}. Rule Provenance &amp; Legal Authorities</h2>
  <div class="card">
    <table>
      <thead>
        <tr><th>Outcome</th><th>Rule Triggered</th><th class="num">Share</th><th>Supporting Citations</th></tr>
      </thead>
      <tbody>
        {''.join(prov_rows)}
      </tbody>
    </table>
  </div>

  <h2>{sand_sec}. Interactive &ldquo;What-If&rdquo; Sandbox</h2>
  <div class="card">
    <p class="note" style="margin-top:0">Toggle facts, adjust continuous factor sliders, override formal-skeleton sublemmas, or add/remove procedural moves to recompute the outcome distribution live in your browser (1,500 Monte Carlo draws per update).</p>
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
const INITIAL_RESULT = {res_json};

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
      row.querySelector("input").addEventListener("change", e => {{
        factState[f.name] = e.target.checked;
        runSandbox();
      }});
    }} else if (f.type === "float") {{
      const val = factState[f.name];
      row.innerHTML = `<label><code>${{f.name}}</code></label><span><input type="range" min="0" max="1" step="0.05" value="${{val.toFixed(2)}}" /> <strong class="val-lbl">${{val.toFixed(2)}}</strong></span>`;
      const inp = row.querySelector("input");
      const lbl = row.querySelector(".val-lbl");
      inp.addEventListener("input", e => {{
        factState[f.name] = parseFloat(e.target.value);
        lbl.textContent = factState[f.name].toFixed(2);
        runSandbox();
      }});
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
      row.querySelector("select").addEventListener("change", e => {{
        sublemmaOverride[sl.name] = e.target.value;
        runSandbox();
      }});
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
      if (ov === "true") {{
        val = true;
      }} else if (ov === "false") {{
        val = false;
      }} else if (sl.expr) {{
        val = Boolean(evalExpr(sl.expr, env));
      }} else if (sl.weigh) {{
        let z = sl.weigh.bias;
        for (const t of sl.weigh.terms) {{
          const v = evalExpr(t.expr, env);
          z += t.w * (v === true ? 1 : v === false ? 0 : Number(v));
        }}
        val = Math.random() < sigmoid(z);
      }} else if (sl.prob !== null && sl.prob !== undefined) {{
        val = Math.random() < sl.prob;
      }}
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
          const p = sigmoid(z);
          if (Math.random() < p) chosen = r.yields;
          else if (r.else_yields) chosen = r.else_yields;
        }} else if (r.prob !== null) {{
          if (Math.random() < r.prob) chosen = r.yields;
          else if (r.else_yields) chosen = r.else_yields;
        }} else {{
          chosen = r.yields;
        }}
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
  const container = document.getElementById("live-results");
  container.innerHTML = PROGRAM.outcomes.map(o => {{
    const pct = (counts[o] / N) * 100;
    return `
      <div class="dist-row" style="grid-template-columns:175px 1fr 56px;">
        <div><code>${{o}}</code></div>
        <div class="dist-bar-wrap"><div class="dist-bar" style="width:${{pct.toFixed(1)}}%"></div></div>
        <div class="dist-num">${{pct.toFixed(1)}}%</div>
      </div>`;
  }}).join("");

  if (sublemmas.length > 0) {{
    const slContainer = document.getElementById("live-sublemmas");
    slContainer.innerHTML = sublemmas.map(sl => {{
      const pct = (slCounts[sl.name] / N) * 100;
      return `
        <div class="dist-row" style="grid-template-columns:175px 1fr 56px;">
          <div><code>${{sl.name}}</code></div>
          <div class="dist-bar-wrap"><div class="dist-bar sublemma-bar" style="width:${{pct.toFixed(1)}}%"></div></div>
          <div class="dist-num">${{pct.toFixed(1)}}%</div>
        </div>`;
    }}).join("");
  }}
}}

renderControls();
runSandbox();
</script>
</body>
</html>
"""
