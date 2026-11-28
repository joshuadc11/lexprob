// Exercise the generated page's real event handlers and simulation with a minimal DOM.
const fs = require("node:fs");
const vm = require("node:vm");
const [page, editOrder] = process.argv.slice(2);
const source = fs.readFileSync(page, "utf8").match(/<script>([\s\S]*?)<\/script>/)[1];

class Element {
  constructor() { this.children = []; this.style = {}; }
  append(child) { this.children.push(child); }
  appendChild(child) { this.append(child); }
  add(option) { if (!this.children.length) this.value = option.value; this.append(option); }
  replaceChildren() { this.children = []; }
  setAttribute() {}
  addEventListener() {}
  querySelector() { return new Element(); }
}

const ids = new Map();
const document = {
  createElement: () => new Element(),
  createTextNode: text => text,
  querySelectorAll: () => [],
  getElementById(id) {
    if (!ids.has(id)) ids.set(id, new Element());
    return ids.get(id);
  }
};
const context = vm.createContext({document, Option: class {constructor(label, value) {this.value = value;}}});
vm.runInContext(source, context);
const byId = id => document.getElementById(id);
if (editOrder) {
  // Start with file_motion_to_dismiss. Add accept, move it before filing, add it again.
  const controls = byId("move-controls");
  function addAccept() {
    controls.children[0].value = "accept_outside_material";
    controls.children[1].onclick();
  }
  addAccept();
  controls.children[2].children[1].children.find(b => b.textContent === "Move earlier").onclick();
  addAccept();
  if (editOrder === "reverse") {
    controls.children[2].children[2].children.find(b => b.textContent === "Remove").onclick();
  }
}
console.log(JSON.stringify({
  trace: byId("event-trace").textContent,
  reasons: byId("live-reasons").textContent,
  outcomes: byId("live-results").innerHTML
}));
