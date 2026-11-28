"""Ordered procedural event controls shared by the site and standalone reports."""

EVENT_CONTROLS_JS = """
function renderMoveControls() {
  const host = document.getElementById("move-controls");
  host.replaceChildren();
  if (!PROGRAM.moves.length) return;
  const available = document.createElement("select");
  available.setAttribute("aria-label", "Event to add");
  for (const move of PROGRAM.moves) available.add(new Option(move.name + " (" + move.actor + ")", move.name));
  host.append(available);
  function button(parent, label, action) {
    const control = document.createElement("button");
    control.type = "button";
    control.textContent = label;
    control.onclick = () => { action(); renderMoveControls(); runSandbox(); };
    parent.append(control);
  }
  button(host, "Add event", () => activeMoves.push(available.value));
  const list = document.createElement("ol");
  activeMoves.forEach((name, i) => {
    const item = document.createElement("li");
    item.append(document.createTextNode(name + " "));
    if (i > 0) button(item, "Move earlier", () => {
      [activeMoves[i - 1], activeMoves[i]] = [activeMoves[i], activeMoves[i - 1]];
    });
    button(item, "Remove", () => activeMoves.splice(i, 1));
    list.append(item);
  });
  host.append(list);
}

function applyEvents(env, trace) {
  const snapshot = () => Object.fromEntries(PROGRAM.states.map(s => [s.name, env[s.name]]));
  for (const mvName of activeMoves) {
    const move = movesByName[mvName];
    const before = trace && snapshot();
    const applied = Boolean(evalExpr(move.precondition, env));
    if (applied) {
      for (const [key, expr] of Object.entries(move.sets)) env[key] = evalExpr(expr, env);
    }
    if (trace) trace.push({
      move: mvName, condition: move.condition, applied, before, after: snapshot()
    });
  }
}

function showEventTrace(trace) {
  document.getElementById("event-trace").textContent = trace.map((e, i) =>
    (i + 1) + ". " + e.move + " — " + (e.applied ? "applied" : "skipped") +
    " (condition: " + e.condition + ") " + JSON.stringify(e.before) + " → " + JSON.stringify(e.after)
  ).join("\\n");
}
"""
