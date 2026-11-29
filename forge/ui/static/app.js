/* ForgeAI UI. No framework, no innerHTML: every string from the pipeline or a model goes in as text. */
"use strict";
const app = document.getElementById("app");
let RO = false;   // hosted read-only mode: no chat, no commissioning

function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    e.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return e;
}
const svgNS = "http://www.w3.org/2000/svg";
function s(tag, attrs, ...kids) {
  const e = document.createElementNS(svgNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  kids.flat().forEach(k => k != null && e.append(k.nodeType ? k : document.createTextNode(String(k))));
  return e;
}
async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  return r.json();
}
const pct = x => (x == null ? "–" : Math.round(x * 100));
const fmtSecs = t => (t == null ? "–" : t >= 90 ? Math.round(t / 60) + " min" : Math.round(t) + " s");
const titleCase = t => String(t).replace(/[_-]/g, " ");
const ci = sc => (sc && sc.ci95 && sc.ci95.length === 2 ? `${pct(sc.ci95[0])}–${pct(sc.ci95[1])}%` : "");

document.getElementById("today").textContent = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

function section(no, title, note, ...body) {
  return h("section", { class: "sec" },
    h("div", { class: "sec-h" }, h("span", { class: "no" }, no), h("h2", {}, title), note ? h("p", {}, note) : null), ...body);
}
function bigNum(sc) { return h("div", { class: "num" }, String(pct(sc)), h("small", {}, "%")); }

/* ------------------------------------------------------------------ newsstand */
async function viewHome() {
  const runs = await api("/api/runs");
  const cards = runs.map(r => {
    const lead = r.holdout || r.final || r.baseline;
    return h("a", { class: "card", href: `#/run/${r.name}` },
      r.complete ? bigNum(lead && lead.pass_rate) : h("div", { class: "num", style: "font-size:48px" }, r.aborted ? "ABORTED" : "…"),
      h("div", { class: "cap" }, r.holdout ? `held-out · ${r.holdout.passed} of ${r.holdout.n}` : "on its own test set"),
      h("h3", {}, r.name),
      h("p", {}, r.brief || "No brief recorded."),
      r.tools.length ? r.tools.map(t => h("span", { class: "chip" }, t)) : h("span", { class: "chip" }, "pure retrieval"),
      r.status && r.status !== "ok" ? h("span", { class: "chip red" }, `guard: ${r.status}`) : null);
  });
  if (!RO) cards.push(h("a", { class: "card new", href: "#/new" }, h("div", { class: "plus" }, "+"), h("h3", {}, "Commission a new edition"),
    h("p", { style: "color:inherit;opacity:.8" }, "Give it a brief and a folder of documents. It builds, tests and repairs an agent.")));
  app.replaceChildren(
    h("p", { class: "kicker" }, "Today's editions"),
    h("p", { class: "lede", style: "max-width:62ch;margin:6px 0 26px" },
      "Every edition is one agent the factory built from a brief and some documents. The big number is how it did on questions it never trained on."),
    h("div", { class: "stand" }, cards));
}

/* ------------------------------------------------------------------ an edition */
function loopChart(history, hold) {
  const W = 680, H = 300, L = 56, R = 24, T = 34, B = 44, PAD = 36;
  const n = history.length, X = i => L + PAD + (n === 1 ? 0 : i * (W - L - R - 2 * PAD) / (n - 1)), Y = v => T + (1 - v) * (H - T - B);
  const svg = s("svg", { class: "loop-svg", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Pass rate per optimizer round" });
  [0, .25, .5, .75, 1].forEach(v => {
    svg.append(s("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#151412", "stroke-width": v === 0 ? 2 : .5, opacity: v === 0 ? 1 : .35 }));
    svg.append(s("text", { x: L - 10, y: Y(v) + 4, "text-anchor": "end", "font-size": 11, "font-weight": 700 }, Math.round(v * 100) + "%"));
  });
  if (hold) {
    svg.append(s("line", { x1: L, x2: W - R, y1: Y(hold.pass_rate), y2: Y(hold.pass_rate), stroke: "#d4271a", "stroke-width": 2, "stroke-dasharray": "7 5" }));
    svg.append(s("text", { x: W - R, y: Y(hold.pass_rate) + 20, "text-anchor": "end", "font-size": 11, "font-weight": 800, fill: "#d4271a" }, `HELD-OUT ${pct(hold.pass_rate)}%`));
  }
  let prev = null;
  history.forEach((it, i) => {
    const v = it.score ? it.score.pass_rate : 0, x = X(i), y = Y(v);
    if (prev) svg.append(s("line", { x1: X(prev.i), y1: Y(prev.v), x2: x, y2: y, stroke: it.accepted ? "#151412" : "#d4271a", "stroke-width": 2.5, "stroke-dasharray": it.accepted ? "" : "5 5" }));
    svg.append(s("circle", { cx: x, cy: y, r: 8, fill: it.accepted ? "#151412" : "#f8f5ec", stroke: it.accepted ? "#151412" : "#d4271a", "stroke-width": 3 }));
    svg.append(s("text", { x, y: y - 16, "text-anchor": "middle", "font-size": 15, "font-weight": 800 }, `${pct(v)}%`));
    svg.append(s("text", { x, y: H - 16, "text-anchor": "middle", "font-size": 11, "font-weight": 700 }, i === 0 ? "BASELINE" : `ROUND ${it.iteration}`));
    if (it.accepted) prev = { i, v };
  });
  return svg;
}

function caseTable(cases, label) {
  const cats = [...new Set(cases.map(c => c.category))];
  let cat = "all", onlyFail = false;
  const body = h("tbody");
  const render = () => {
    body.replaceChildren();
    cases.filter(c => (cat === "all" || c.category === cat) && (!onlyFail || !c.passed)).forEach(c => {
      const detail = h("tr", { class: "detail", hidden: true }, h("td", { colspan: 4 }, h("dl", { class: "kv" },
        h("dt", {}, "Question"), h("dd", {}, c.question),
        h("dt", {}, "Agent said"), h("dd", {}, c.answer || "(no answer)"),
        h("dt", {}, c.expected_refusal ? "Should" : "Should state"), h("dd", {}, c.expected_refusal ? "refuse (the documents cannot answer this)" : (c.expected_facts || []).join(" · ") || "(checked against live tool output)"),
        h("dt", {}, "Cited"), h("dd", {}, (c.sources || []).join(", ") || "–"),
        c.tool_calls && c.tool_calls.length ? [h("dt", {}, "Tools"), h("dd", { class: "mono" }, c.tool_calls.map(t => `${t.tool}(${JSON.stringify(t.args)})`).join("  ·  "))] : null,
        !c.passed ? [h("dt", {}, "Why it failed"), h("dd", { class: "flag" }, `${titleCase(c.failure_category || "failure")}: ${(c.problems || []).join("; ")}`)] : null)));
      const row = h("tr", { class: "case", onclick: () => { detail.hidden = !detail.hidden; } },
        h("td", { class: "mono" }, c.id), h("td", {}, titleCase(c.category)), h("td", {}, c.question),
        h("td", {}, h("span", { class: "mark sq " + (c.passed ? "full" : "none") }), c.passed ? "pass" : h("span", { class: "flag" }, "fail")));
      body.append(row, detail);
    });
  };
  const filters = h("div", { class: "filters" });
  const refresh = () => {
    filters.replaceChildren(
      ...["all", ...cats].map(c => h("button", { class: cat === c ? "on" : "", onclick: () => { cat = c; refresh(); render(); } }, titleCase(c))),
      h("button", { class: onlyFail ? "on" : "", onclick: () => { onlyFail = !onlyFail; refresh(); render(); } }, "failures only"));
  };
  refresh(); render();
  return h("div", {}, h("p", { class: "mute", style: "margin:0 0 10px" }, `${label} · ${cases.length} cases · click a row to see the answer and the evidence`),
    filters, h("table", { class: "ledger" }, h("thead", {}, h("tr", {}, h("th", {}, "ID"), h("th", {}, "Kind"), h("th", {}, "Question"), h("th", {}, "Result"))), body));
}

const TABS = [["brief", "Brief"], ["guard", "Guard"], ["tools", "Instruments"], ["loop", "Repair loop"], ["exam", "Examination"], ["fixes", "Corrections"], ["colophon", "Colophon"]];
let runView = null;   // {name, bundle, panel, tabbar}: lets a tab switch happen without refetching or re-rendering the page

const chips = (a, red) => (a || []).map(x => h("span", { class: "chip" + (red ? " red" : "") }, x));
const noData = txt => h("p", { class: "empty" }, txt);

function tabBrief(b) {
  const req = b.requirements || {};
  return section("01", "The brief and what it became", "A one-paragraph request, turned into requirements before anything was built.",
    h("div", { class: "cols" },
      h("div", { class: "c-5" }, h("p", { class: "lede" }, b.brief), h("p", { class: "mute" }, "Documents: " + b.documents.join(", "))),
      h("div", { class: "c-7 rule-l" },
        h("dl", { class: "kv" },
          h("dt", {}, "Scope"), h("dd", {}, req.scope || "–"), h("dt", {}, "Audience"), h("dd", {}, req.audience || "–"), h("dt", {}, "Tone"), h("dd", {}, req.tone || "–"),
          h("dt", {}, "Must answer"), h("dd", {}, chips(req.must_answer_topics)),
          h("dt", {}, "Must refuse"), h("dd", {}, chips(req.must_refuse_topics, true)),
          req.assumptions && req.assumptions.length ? [h("dt", {}, "Assumed"), h("dd", {}, h("ul", { style: "margin:0;padding-left:18px" }, req.assumptions.map(a => h("li", {}, a))))] : null,
          (req.clarifications || []).length ? [h("dt", {}, "Interview"), h("dd", {}, req.clarifications.map(c => h("details", { class: "diff" }, h("summary", {}, c.question), h("pre", {}, c.answer || "(assumed)"))))] : null))));
}

function tabGuard(b) {
  const g = b.groundability || {}, verdict = { full: "Covered", partial: "Partly covered", none: "Refused" };
  if (!(g.topics || []).length) return section("02", "The groundability guard", "", noData("No guard report for this run."));
  return section("02", "The groundability guard", `Verdict: ${g.status}. Before building, each topic is checked against the documents. What they cannot support becomes a refusal.`,
    h("table", { class: "ledger" }, h("thead", {}, h("tr", {}, h("th", {}, "Topic"), h("th", {}, "Verdict"), h("th", {}, "Decided by"))),
      h("tbody", {}, g.topics.map(t => h("tr", {}, h("td", {}, t.topic), h("td", {}, h("span", { class: "mark " + t.covered }), verdict[t.covered] || t.covered, t.missing && t.covered !== "full" ? h("div", { class: "mute", style: "font-size:12.5px" }, t.missing) : null), h("td", { class: "mute" }, t.decided_by))),
        (g.actions || []).filter(a => !a.supported).map(a => h("tr", {}, h("td", {}, a.action), h("td", {}, h("span", { class: "mark none" }), h("span", { class: "flag" }, "Unsupported action")), h("td", { class: "mute" }, "read-only assistants only"))))));
}

function tabTools(b) {
  if (!(b.tool_decisions || []).length) return section("03", "Instruments", "", noData("No tools were proposed for this brief: pure retrieval."));
  return section("03", "Instruments", "The generator proposes tools; deterministic guards decide which are kept.",
    h("table", { class: "ledger" }, h("thead", {}, h("tr", {}, h("th", {}, "Tool"), h("th", {}, "Decision"), h("th", {}, "Why"))),
      h("tbody", {}, b.tool_decisions.map(t => h("tr", {}, h("td", { class: "mono" }, t.tool), h("td", {}, h("span", { class: "mark sq " + (t.kept ? "full" : "none") }), t.kept ? "Attached" : "Dropped"), h("td", {}, t.kept ? t.justification : t.reason))))));
}

function tabLoop(b) {
  const hist = (b.iterations && b.iterations.history) || [], sm = b.summary;
  if (!hist.length) return section("04", "The repair loop", "", noData("No repair loop was recorded."));
  return section("04", "The repair loop", "A change is kept only if the pass count strictly improves. Otherwise it is reverted.",
    h("div", { class: "cols" },
      h("div", { class: "c-6" }, loopChart(hist, sm.holdout), h("p", { class: "mute", style: "font-size:13px" }, `Stopped: ${(b.iterations || {}).stop_reason || "–"}`)),
      h("div", { class: "c-6 rule-l" }, hist.slice(1).map(it => h("div", { class: "round" },
        h("div", {}, h("div", { class: "who" }, `Round ${it.iteration}`), h("div", { class: "sc" }, `${pct(it.score && it.score.pass_rate)}%`), h("span", { class: it.accepted ? "stamp ink" : "stamp" }, it.accepted ? "Kept" : "Reverted")),
        h("div", {}, (it.changes || []).map(c => h("p", { class: "chg" }, h("b", {}, `${c.type} · ${titleCase(c.category || "")} · ${c.target}`), h("br"), c.why || "",
          c.before !== c.after && c.type === "prompt" ? h("details", { class: "diff" }, h("summary", {}, "Show the wording change"), h("pre", {}, "BEFORE\n" + c.before + "\n\nAFTER\n" + c.after)) : null)),
          it.decision ? h("p", { class: "mute", style: "font-size:13px;margin:0" }, it.decision) : null))),
        hist.length < 2 ? h("p", { class: "mute" }, "No repair rounds were needed.") : null)));
}

function tabExam(b) {
  return section("05", "The examination", "Every generated question, what the agent said, and the evidence.",
    caseTable(b.cases, "The final agent on its own test set"),
    b.holdout_cases.length ? h("div", { style: "margin-top:30px" }, caseTable(b.holdout_cases, "Held-out: fresh questions, never used for fixing")) : null);
}

function failures(b) {
  return [...b.cases.filter(c => !c.passed).map(c => [c, "test set"]), ...b.holdout_cases.filter(c => !c.passed).map(c => [c, "held-out"])];
}

function tabFixes(b) {
  const bad = failures(b);
  return section("06", "Corrections", "What still goes wrong, in plain words. Nothing here is hidden.",
    bad.length ? h("table", { class: "ledger" }, h("thead", {}, h("tr", {}, h("th", {}, "Set"), h("th", {}, "Question"), h("th", {}, "What the agent did"), h("th", {}, "Diagnosis"))),
      h("tbody", {}, bad.map(([c, setName]) => h("tr", {}, h("td", { class: "mono" }, setName), h("td", {}, c.question), h("td", {}, (c.answer || "(no answer)").slice(0, 220)), h("td", { class: "flag" }, titleCase(c.failure_category || "failure"))))))
      : h("p", { class: "lede" }, "No failures on either set. With cases this few, read that as “no failures found”, not “perfect”."));
}

function tabColophon(b) {
  const m = b.meta || {}, u = m.usage || {}, roles = u.by_role || {};
  return section("07", "Colophon", "Models, cost and time.",
    h("div", { class: "cols" },
      h("div", { class: "c-5" }, h("dl", { class: "kv" },
        h("dt", {}, "Agent"), h("dd", {}, (m.models || {}).agent || "–"), h("dt", {}, "Factory"), h("dd", {}, (m.models || {}).factory || "–"), h("dt", {}, "Judge"), h("dd", {}, (m.models || {}).judge || "–"),
        h("dt", {}, "Wall time"), h("dd", {}, fmtSecs(m.seconds)), h("dt", {}, "Test seed"), h("dd", {}, String(m.seed ?? "–")),
        (m.fallbacks || []).length ? [h("dt", {}, "Failover"), h("dd", { class: "flag" }, m.fallbacks.join("; "))] : null)),
      h("div", { class: "c-7 rule-l" }, h("table", { class: "ledger" }, h("thead", {}, h("tr", {}, h("th", {}, "Role"), h("th", {}, "Calls"), h("th", {}, "Tokens"), h("th", {}, "Time"))),
        h("tbody", {}, Object.entries(roles).map(([r, v]) => h("tr", {}, h("td", {}, r), h("td", {}, v.calls), h("td", {}, (v.tokens || 0).toLocaleString()), h("td", {}, v.seconds != null ? fmtSecs(v.seconds) : "–"))))),
        h("p", { class: "mute", style: "font-size:13px" }, `${u.cache_hits || 0} calls were answered from the local cache and cost nothing.`))));
}

const TAB_VIEWS = { brief: tabBrief, guard: tabGuard, tools: tabTools, loop: tabLoop, exam: tabExam, fixes: tabFixes, colophon: tabColophon };

function setTab(tab, initial) {
  const { bundle, panel, tabbar } = runView;
  tabbar.querySelectorAll(".tab").forEach(a => { const on = a.dataset.tab === tab; a.classList.toggle("on", on); a.setAttribute("aria-selected", on); });
  panel.replaceChildren(TAB_VIEWS[tab](bundle));
  if (!initial && window.scrollY > tabbar.offsetTop) window.scrollTo({ top: tabbar.offsetTop - 4 });
}

async function viewRun(name, tab) {
  tab = TAB_VIEWS[tab] ? tab : "brief";
  const b = await api("/api/runs/" + encodeURIComponent(name));
  if (b.error) { app.replaceChildren(h("p", { class: "empty" }, "No such edition.")); return; }
  const sm = b.summary, lead = sm.holdout || sm.final || sm.baseline;
  const parts = [];
  if (b.aborted) parts.push(h("div", { class: "aborted" }, "This run was stopped before it finished: " + b.aborted));
  const fixedUp = sm.baseline && sm.final && sm.final.pass_rate > sm.baseline.pass_rate;
  parts.push(h("div", { class: "front" },
    h("div", {}, h("div", { class: "giant" }, String(pct(lead && lead.pass_rate)), h("small", {}, "%")),
      h("div", { class: "giant-cap" }, sm.holdout ? `Held-out · ${sm.holdout.passed} of ${sm.holdout.n} unseen questions · 95% CI ${ci(sm.holdout)}` : "On its own test set (no held-out check was run)")),
    h("div", {}, h("p", { class: "kicker" }, `Edition · ${sm.name}`),
      h("h1", { class: "headline" }, lead ? `Agent answers ${lead.passed} of ${lead.n} ${sm.holdout ? "unseen" : "test"} questions correctly.` : "No scores yet."),
      h("p", { class: "deck" }, `Built from ${b.documents.length} document${b.documents.length === 1 ? "" : "s"} with ${sm.tools.length ? sm.tools.join(", ") : "no tools"}. ` +
        (fixedUp ? `The repair loop lifted its own test score from ${pct(sm.baseline.pass_rate)}% to ${pct(sm.final.pass_rate)}%, but trust the big number: those questions were never used for fixing.` : `The repair loop made no change that improved the score, so the first draft stands.`)),
      RO ? h("p", { class: "mute", style: "font-size:13px;margin:0" }, "Chat is disabled on this hosted copy: the agents run on a local model. See the demo video, or run ForgeAI locally.")
         : h("a", { class: "btn", href: `#/run/${name}/chat` }, b.has_agent ? "Interview this agent →" : "No agent was produced"))));
  parts.push(h("div", { class: "trio" },
    h("div", {}, h("div", { class: "v" }, pct(sm.baseline && sm.baseline.pass_rate) + "%"), h("div", { class: "l" }, "First draft"), h("div", { class: "s" }, sm.baseline ? `${sm.baseline.passed} of ${sm.baseline.n} on its test set` : "")),
    h("div", {}, h("div", { class: "v" }, pct(sm.final && sm.final.pass_rate) + "%"), h("div", { class: "l" }, "After repair"), h("div", { class: "s" }, sm.final ? `${sm.final.passed} of ${sm.final.n} on the same set (tuned on it)` : "")),
    h("div", {}, h("div", { class: "v red" }, pct(sm.holdout && sm.holdout.pass_rate) + "%"), h("div", { class: "l" }, "Held-out"), h("div", { class: "s" }, sm.holdout ? `${sm.holdout.passed} of ${sm.holdout.n}, fresh questions` : "not run"))));
  const nFail = failures(b).length;
  const tabbar = h("nav", { class: "tabs", role: "tablist", "aria-label": "Sections of this edition" }, TABS.map(([id, label], i) =>
    h("a", { class: "tab", href: `#/run/${name}/${id}`, "data-tab": id, role: "tab" }, h("span", { class: "no" }, String(i + 1).padStart(2, "0")), label,
      id === "fixes" && nFail ? h("span", { class: "badge" }, nFail) : null)));
  const panel = h("div", { class: "panel", role: "tabpanel" });
  runView = { name, bundle: b, panel, tabbar };
  app.replaceChildren(...parts, tabbar, panel);
  setTab(tab, true);
}

/* ------------------------------------------------------------------ chat */
async function viewChat(name) {
  if (RO) { app.replaceChildren(h("p", { class: "empty" }, "Chat is disabled on this hosted copy. The agents run on a local model; run ForgeAI locally to talk to them.")); return; }
  const b = await api("/api/runs/" + encodeURIComponent(name));
  if (b.error || !b.has_agent) { app.replaceChildren(h("p", { class: "empty" }, "This edition has no agent to talk to.")); return; }
  const pick = (cats, n) => b.cases.filter(c => cats.includes(c.category) && c.passed).slice(0, n).map(c => c.question);
  const starters = [...pick(["answerable"], 2), ...pick(["csv_lookup", "tool_data", "csv_compute"], 2),
    ...b.cases.filter(c => ["out_of_scope", "unsupported"].includes(c.category)).slice(0, 1).map(c => c.question)];
  const history = [], thread = h("div", { class: "thread" }), marg = h("div", { class: "margin" });
  const input = h("input", { type: "text", placeholder: "Ask the agent something the documents should answer…", autofocus: true, "aria-label": "Your question" });
  const sendBtn = h("button", { class: "btn", type: "submit" }, "Send");
  const say = (who, text, extra) => thread.append(h("div", { class: "msg " + who }, h("div", { class: "by" }, who === "you" ? "You" : "Agent"), h("div", { class: "tx" }, text, extra)));
  const margin = r => marg.replaceChildren(
    h("section", {}, h("h4", {}, "Retrieved passages"), (r.retrieved || []).length ? r.retrieved.map(x => h("div", { class: "item" }, x)) : h("div", { class: "item mute" }, "none")),
    h("section", {}, h("h4", {}, "Cited"), (r.sources || []).length ? r.sources.map(x => h("div", { class: "item" }, x)) : h("div", { class: "item mute" }, "nothing cited")),
    h("section", {}, h("h4", {}, "Tools called"), (r.tool_calls || []).length ? r.tool_calls.map(t => h("div", { class: "item" }, `${t.tool}(${JSON.stringify(t.args)})\n→ ${t.result}`)) : h("div", { class: "item mute" }, "none")),
    h("section", {}, h("h4", {}, "Timing"), h("div", { class: "item" }, `${r.seconds}s on the local model${r.contract_ok ? "" : " · reply format broken"}`)));
  async function ask(q) {
    q = q.trim(); if (!q) return;
    input.value = ""; say("you", q); sendBtn.disabled = true;
    const wait = h("div", { class: "msg agent" }, h("div", { class: "by" }, "Agent"), h("div", { class: "typing" }, "reading the documents…"));
    thread.append(wait);
    let r; try { r = await api("/api/chat", { run: name, question: q, history }); } catch (e) { r = { error: String(e) }; }
    wait.remove(); sendBtn.disabled = false; input.focus();
    if (r.error && !r.answer) { say("agent", "No answer: " + r.error); return; }
    say("agent", r.answer || "(empty answer)", r.refused ? [" ", h("span", { class: "stamp" }, "Refused")] : null);
    history.push([q, r.answer || ""]); margin(r);
  }
  marg.append(h("section", {}, h("h4", {}, "Marginalia"), h("div", { class: "item mute" }, "Retrieved passages, citations and tool calls for each answer appear here.")));
  app.replaceChildren(
    h("p", { class: "kicker" }, `Edition · ${name}`),
    h("h1", { class: "headline", style: "margin-bottom:6px" }, "Interview the agent"),
    h("p", { class: "mute", style: "margin:0 0 22px" }, "This is the real generated agent, running on the local model. Try something it should refuse, too."),
    h("div", { class: "chat" },
      h("div", {}, thread, h("form", { class: "ask", onsubmit: e => { e.preventDefault(); ask(input.value); } }, input, sendBtn),
        starters.length ? h("div", { class: "suggest" }, h("p", { class: "kicker", style: "margin:20px 0 4px" }, "Try one of the test questions"), starters.map(q => h("button", { type: "button", onclick: () => ask(q) }, q))) : null,
        h("p", {}, h("a", { href: `#/run/${name}` }, "← Back to the edition"))),
      h("aside", { class: "rule-l" }, marg)));
  input.focus();
}

/* ------------------------------------------------------------------ commission */
function viewNew() {
  if (RO) { app.replaceChildren(h("p", { class: "empty" }, "Commissioning is disabled on this hosted copy. Clone the repository and run it locally.")); return; }
  const files = [];
  const list = h("div", { class: "files mono" });
  const drop = h("label", { class: "drop", for: "fileinput" }, "Drop PDFs, text files or a CSV here, or click to choose");
  const fin = h("input", { id: "fileinput", type: "file", multiple: true, accept: ".pdf,.txt,.md,.csv", style: "display:none" });
  const renderFiles = () => list.replaceChildren(...files.map((f, i) => h("div", {}, `${f.name} · ${Math.round(f.size / 1024)} KB `, h("a", { href: "#", onclick: e => { e.preventDefault(); files.splice(i, 1); renderFiles(); } }, "remove"))));
  const addFiles = fl => { [...fl].forEach(f => files.push(f)); renderFiles(); };
  fin.addEventListener("change", () => addFiles(fin.files));
  ["dragover", "dragenter"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => addFiles(e.dataTransfer.files));
  const name = h("input", { type: "text", placeholder: "e.g. onboarding-faq", maxlength: 40 });
  const brief = h("textarea", { placeholder: "One paragraph: who is the assistant for, and what should it help with?" });
  const cases = h("input", { type: "number", value: 24, min: 8, max: 40 });
  const hold = h("input", { type: "number", value: 12, min: 0, max: 20 });
  const interview = h("input", { type: "checkbox", checked: true });
  const err = h("p", { class: "flag" });
  const go = h("button", { class: "btn", type: "submit" }, "Start building");
  const stage = h("div");
  const toB64 = f => new Promise(res => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.readAsDataURL(f); });

  async function submit(e) {
    e.preventDefault(); err.textContent = ""; go.disabled = true;
    const payload = { name: name.value.trim(), brief: brief.value.trim(), cases: +cases.value, holdout: +hold.value, interview: interview.checked,
      files: await Promise.all(files.map(async f => ({ name: f.name, b64: await toB64(f) }))) };
    const r = await api("/api/start", payload);
    if (r.error) { err.textContent = r.error; go.disabled = false; return; }
    try { sessionStorage.setItem("forgejob", JSON.stringify({ job: r.job, name: payload.name })); } catch (e) { /* storage may be blocked */ }
    watch(r.job, payload.name);
  }
  const labels = ["Interview", "Guard", "Agent", "Eval set", "Repair loop", "Held-out", "Report"];
  async function watch(job, runName) {
    const pips = h("div", { class: "pips" }, labels.map(() => h("i"))), pipl = h("div", { class: "pipl" }, labels.map(l => h("span", {}, l)));
    const wire = h("div", { class: "wire" }), qbox = h("div"), done = h("div");
    stage.replaceChildren(h("h2", { class: "headline", style: "font-size:30px" }, "On the wire"), pips, pipl, wire, qbox, done);
    let shown = 0, asked = null;
    const tick = async () => {
      const j = await api("/api/jobs/" + job);
      j.log.slice(shown).forEach(l => {
        const cls = l.msg.startsWith("?") ? "q" : l.msg.startsWith(">") ? "a" : /ABORTED|error/i.test(l.msg) ? "err" : "";
        wire.append(h("div", { class: cls }, h("span", { class: "t" }, `${String(Math.round(l.t)).padStart(4, " ")}s`), l.msg));
      });
      shown = j.log.length; wire.scrollTop = wire.scrollHeight;
      let cur = 0; j.log.forEach(l => { const m = l.msg.match(/^\[(\d)(?:-\d)?\/7\]/); if (m) cur = Math.max(cur, +m[1]); });
      if (j.log.some(l => l.msg.startsWith("[holdout]"))) cur = Math.max(cur, 6);
      [...pips.children].forEach((p, i) => { p.className = i + 1 < cur ? "on" : i + 1 === cur ? "cur" : ""; });
      if (j.question && j.question !== asked) {
        asked = j.question; const a = h("input", { type: "text", placeholder: "Your answer", autofocus: true });
        qbox.replaceChildren(h("form", { class: "qbox", onsubmit: async ev => { ev.preventDefault(); const v = a.value; qbox.replaceChildren(); await api(`/api/jobs/${job}/answer`, { answer: v }); } },
          h("p", {}, j.question), a, h("p", { style: "margin:10px 0 0" }, h("button", { class: "btn", type: "submit" }, "Answer"))));
        a.focus();
      }
      if (!j.question && asked) { qbox.replaceChildren(); }
      if (j.status === "running") return setTimeout(tick, 1200);
      try { sessionStorage.removeItem("forgejob"); } catch (e) { /* ignore */ }
      [...pips.children].forEach(p => { p.className = j.status === "error" ? p.className : "on"; });
      done.replaceChildren(j.status === "error" ? h("p", { class: "flag" }, j.error) : h("a", { class: "btn", href: `#/run/${runName}` }, "Read the new edition →"));
    };
    tick();
  }

  app.replaceChildren(
    h("p", { class: "kicker" }, "Commission"),
    h("h1", { class: "headline" }, "Give the factory a brief and some documents."),
    h("div", { class: "cols" },
      h("form", { class: "form c-7", onsubmit: submit },
        h("label", {}, "Name this edition"), name, h("label", {}, "The brief"), brief,
        h("label", {}, "Documents"), drop, fin, list,
        h("div", { class: "row" }, h("div", {}, h("label", {}, "Test cases"), cases), h("div", {}, h("label", {}, "Held-out cases (0 = skip)"), hold)),
        h("label", { class: "check" }, interview, "Interview me (up to five questions) instead of assuming answers"),
        h("p", { style: "margin-top:22px" }, go), err),
      h("aside", { class: "c-5 rule-l" }, h("p", { class: "kicker" }, "What happens next"),
        h("p", { class: "lede" }, "The factory interviews you, checks that your documents can support the brief, builds the agent, writes its own exam, and repairs the agent until it stops improving."),
        h("p", { class: "mute" }, "A full run takes roughly 8–15 minutes on a laptop with a small local model. Fewer test cases make it faster."))),
    stage);
  try {                                          // a reload mid-run resumes the live ticker instead of losing it
    const saved = JSON.parse(sessionStorage.getItem("forgejob") || "null");
    if (saved) api("/api/jobs/" + saved.job).then(j => { if (j && !j.error) watch(saved.job, saved.name); else sessionStorage.removeItem("forgejob"); });
  } catch (e) { /* ignore */ }
}

/* ------------------------------------------------------------------ router */
async function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  document.querySelectorAll(".nav a").forEach(a => a.classList.toggle("on", (parts[0] === "new" && a.dataset.nav === "new") || (parts[0] !== "new" && a.dataset.nav === "home")));
  const sameRun = parts[0] === "run" && parts[2] !== "chat" && runView && runView.name === parts[1] && document.body.contains(runView.panel);
  if (sameRun) { setTab(TAB_VIEWS[parts[2]] ? parts[2] : "brief"); return; }       // tab switch: no refetch, no jump to top
  runView = null;
  window.scrollTo(0, 0);
  try {
    if (parts[0] === "new") viewNew();
    else if (parts[0] === "run" && parts[2] === "chat") await viewChat(parts[1]);
    else if (parts[0] === "run" && parts[1]) await viewRun(parts[1], parts[2]);
    else await viewHome();
  } catch (e) {
    app.replaceChildren(h("p", { class: "empty" }, "Something went wrong: " + e));
  }
}
window.addEventListener("hashchange", route);
api("/api/config").then(c => { RO = !!c.readonly; if (RO) document.querySelector('.nav a[data-nav="new"]').style.display = "none"; }).catch(() => {}).finally(route);
