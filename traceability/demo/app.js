"use strict";
// Demo workbench. No framework and no build step: one file of plain DOM code.

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function h(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "html") node.innerHTML = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

const STATUS = {
  supported: "Supported",
  partially_supported: "Partially supported",
  not_found_in_supplied_sap: "Not found in the SAP",
  needs_review: "Needs review",
};
const FINDING = {
  established: ["yes", "Established"],
  partly_established: ["part", "Partly established"],
  not_established: ["no", "Not established"],
  conflicting: ["clash", "Conflicting"],
  undetermined: ["clash", "Undetermined"],
  not_applicable: ["", "Not applicable"],
};
const DECISION = { accept: "Accepted", correct: "Corrected", reject: "Rejected", pending: "Pending" };
const SYSTEM = { agent: "Agent", llm_baseline: "One-pass LLM", llm_two_pass: "Two-pass LLM", keyword_search: "Keyword search" };
// The results file names two systems at greater length. Every table of the Results view shows the short names.
const SYSTEM_NAMES = { "Traceability agent": "Agent", "General-purpose LLM": "One-pass LLM" };
const systemName = label => SYSTEM_NAMES[label] || label;
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const dateText = iso => { const [year, month, day] = String(iso).split("-").map(Number); return `${MONTHS[month - 1]} ${day}, ${year}`; };
// Why a difference the conflict check reported did not count, in the order code tests them.
const SET_ASIDE = {
  label_value_in_label: "the value is not in the component's own label",
  quote_verified: "the quotation of the rule is not on the page it cites",
  sap_value_in_quote: "the quotation does not carry the value said to be prescribed",
  governs_this_component: "the rule is stated for another population, endpoint, visit, or analysis, or its scope could not be told",
  scope_quote_verified: "the words that say what the rule applies to could not be located",
};
// A reported difference counts when every check passed. Runs saved before the checks were recorded carry two of them.
const counts = slot => slot.relation === "different" && (Array.isArray(slot.set_aside_because)
  ? slot.set_aside_because.length === 0 : slot.quote_verified !== false && slot.label_value_in_label !== false);
const reasons = slot => (slot.set_aside_because || []).map(name => SET_ASIDE[name] || name).join("; ") || "code could not verify it";

const state = {
  overview: null, trial: null, family: null, shell: null, selected: null,
  tab: "finding", source: "page", page: 1, quote: null, correcting: null,
  run: null, keyword: {}, found: [], batch: null, resultsFor: null,
};

const squash = text => String(text || "").split(/\s+/).filter(Boolean).join(" ");
const words = text => String(text || "").replace(/_/g, " ");
const badge = status => h("span", { class: "badge " + (status || "none") }, status ? STATUS[status] : "Not run");

let toastTimer;
// The same rule as traceability/quotes.py: a quotation is whole words and whole numbers of the text, and not one tiny word.
const JOINERS = ".,-'\u2019_/";
const alnum = char => /[\p{L}\p{N}]/u.test(char || " ");
function insideWord(text, at, edge, step) {
  const near = text[at + step] || " ", far = text[at + 2 * step] || " ";
  if (alnum(near)) return alnum(edge) || JOINERS.includes(edge);
  return alnum(edge) && JOINERS.includes(near) && alnum(far);
}
function wholeWords(quote, text) {
  if (!quote || (quote.split(" ").length < 2 && quote.length < 5)) return false;
  for (let start = text.indexOf(quote); start >= 0; start = text.indexOf(quote, start + 1)) {
    if (!insideWord(text, start, quote[0], -1) && !insideWord(text, start + quote.length - 1, quote[quote.length - 1], 1)) return true;
  }
  return false;
}

function toast(message) {
  const node = $("#toast");
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.hidden = true; }, 5000);
}

// A hosted copy is a folder of files written by traceability/demo_export.py. Every request below is answered
// from those files, and nothing is saved on the host. A copy exported with --live also has one server function,
// api/run. It runs the agent on one component, checks a review decision, and writes the matrix. Live results
// and decisions are kept on this page until it is reloaded.
const STATIC = window.TRACEABILITY_STATIC === true;
const liveLocated = {};
// SAPs a visitor uploaded, by the trial ID this page gave them: the pages as text, the passages, and the trial.
// They exist only here. Every request about one carries its pages, because the function keeps nothing.
const uploads = {};
const uploadPart = family => uploads[family] ? { sap: uploads[family].sap } : {};
// What to say beside "Not found in the SAP" on an uploaded SAP with pages that could not be read: the agent
// was not given those pages, so the answer does not show that the label is absent.
function unreadNote(family, assessment) {
  const unread = uploads[family] && uploads[family].sap && uploads[family].sap.unread_pages || [];
  if (!unread.length || !assessment || assessment.status !== "not_found_in_supplied_sap") return null;
  return `SAP page${unread.length === 1 ? "" : "s"} ${unread.join(", ")} could not be read, so absence is not established. Check ${unread.length === 1 ? "that page" : "those pages"} before accepting.`;
}
const KINDS = ["table_row", "table_column", "footnote", "figure_axis", "figure_legend", "figure_error_bar", "listing_column", "listing_selection_note", "population_label", "title"];
// True on a hosted copy that has the function. False on a read-only copy and in the local demo.
const hosted = () => STATIC && !!(state.overview && state.overview.live.enabled);

// One request to the function. When the host has set a passcode, the function answers 401 and says so:
// the visitor is asked for it once, and it is kept for this tab only.
async function hostedFetch(query, type, body) {
  for (let attempt = 0; ; attempt += 1) {
    const headers = { "Content-Type": type };
    let passcode = null;
    try { passcode = sessionStorage.getItem("live-passcode"); } catch (error) { /* storage is off */ }
    if (passcode) headers["X-Live-Passcode"] = passcode;
    const response = await fetch("api/run?do=" + query, { method: "POST", headers, body });
    if (response.ok) return response;
    let answer = {};
    try { answer = await response.json(); } catch (error) { /* not JSON */ }
    if (response.status === 401 && answer.passcode && attempt === 0) {
      const given = window.prompt("This copy asks for a passcode before a live run or an upload.");
      if (given) { try { sessionStorage.setItem("live-passcode", given.trim()); } catch (error) { /* storage is off */ } continue; }
    }
    if (response.status === 401) { try { sessionStorage.removeItem("live-passcode"); } catch (error) { /* storage is off */ } }
    throw new Error(answer.error || "The request failed");
  }
}

const hostedPost = (action, body) => hostedFetch(action, "application/json", JSON.stringify(body));

// The agent's proposal for a row in the form the function checks: the passage and the words of each quotation.
function proposalOf(row) {
  const agent = row.systems.agent, assessment = agent.assessment;
  return { component_id: row.component.component_id, mapping_id: agent.mapping_id, candidates: agent.candidates,
    ...(uploads[state.family] ? { component: row.component } : {}),
    assessment: { status: assessment.status, rationale: assessment.rationale, open_questions: assessment.open_questions,
      convention_ids: assessment.convention_ids, evidence: assessment.evidence.map(item => ({ passage_id: item.passage_id, quote: item.quote })) } };
}

// Passages a reviewer found by search and cited, which the agent's own candidates do not hold.
function citedFound(row, evidence) {
  const known = new Set(row.systems.agent.candidates.map(passage => passage.passage_id));
  const pool = new Map([...(row.reviewer_passages || []), ...state.found].map(passage => [passage.passage_id, passage]));
  return [...new Set((evidence || []).map(item => item.passage_id))].filter(id => !known.has(id) && pool.has(id)).map(id => pool.get(id));
}

function countDecisions() {
  const counts = { pending: 0, accept: 0, correct: 0, reject: 0 };
  for (const row of rows()) if (row.systems.agent) counts[decisionOf(row)] += 1;
  return counts;
}

async function hostedExport(kind) {
  const items = rows().filter(row => row.systems.agent).map(row => ({ proposal: proposalOf(row), review: row.review || null,
    passages: row.review && row.review.action === "correct" ? citedFound(row, row.review.corrected_assessment.evidence) : [] }));
  const response = await hostedPost("export", { family: state.family, ...uploadPart(state.family), kind, items });
  const link = h("a", { href: URL.createObjectURL(await response.blob()), download: `traceability-matrix-${safe(state.family)}.${kind}` });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
const safe = name => name.replace(/[^A-Za-z0-9._-]/g, "_");
const files = {};
function file(path) {
  if (!files[path]) {
    files[path] = fetch(path).then(response => {
      if (!response.ok) throw new Error("This part of the hosted copy is missing.");
      return response.json();
    });
    files[path].catch(() => { delete files[path]; });  // a failed load is tried again next time
  }
  return files[path];
}
const SEARCH_STOP = new Set("a an and as at be by for from in is of on or that the to using was will with".split(" "));
const terms = text => (text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).filter(term => !SEARCH_STOP.has(term));
function searchPassages(passages, query, limit = 8) {
  // Keyword ranking in the browser: rarer words count more, repeats count less.
  const wanted = [...new Set(terms(query))];
  if (!wanted.length) return [];
  const counted = passages.map(passage => {
    const counts = new Map();
    for (const term of terms(`${passage.section || ""} ${passage.text}`)) counts.set(term, (counts.get(term) || 0) + 1);
    return counts;
  });
  const weight = new Map(wanted.map(term => {
    const containing = counted.filter(counts => counts.has(term)).length;
    return [term, Math.log(1 + (passages.length - containing + 0.5) / (containing + 0.5))];
  }));
  return passages.map((passage, index) => {
    let score = 0;
    for (const term of wanted) { const count = counted[index].get(term) || 0; score += weight.get(term) * count / (count + 1.2); }
    return { ...passage, score };
  }).filter(passage => passage.score > 0).sort((a, b) => b.score - a.score).slice(0, limit);
}
async function staticApi(url) {
  const parsed = new URL(url, "http://hosted.invalid"), query = parsed.searchParams;
  const folder = "data/" + safe(query.get("family") || "");
  const own = uploads[query.get("family")];
  if (own) {  // an uploaded SAP is answered from what this page holds
    switch (parsed.pathname) {
      case "/api/trial": return own.trial;
      case "/api/keyword": return { passages: [] };
      case "/api/locate": return { boxes: [] };
      case "/api/search": return { passages: searchPassages(own.passages, query.get("q") || "") };
      default: throw new Error("Unknown request");
    }
  }
  switch (parsed.pathname) {
    case "/api/overview": return file("data/overview.json");
    case "/api/trial": return file(folder + "/trial.json");
    case "/api/keyword": return { passages: (await file(folder + "/keyword.json"))[query.get("component")] || [] };
    case "/api/locate": {
      const key = query.get("page") + "|" + query.get("quote");
      return { boxes: (liveLocated[query.get("family")] || {})[key] || (await file(folder + "/locate.json"))[key] || [] };
    }
    case "/api/search": return { passages: searchPassages(await file(folder + "/passages.json"), query.get("q") || "") };
    default: throw new Error("This hosted copy saves no review decisions. Review works in the local demo.");
  }
}
const sapImage = (family, page) => STATIC ? "pages/" + safe(family) + "/sap-" + page + ".png"
  : "/sap-page.png?family=" + encodeURIComponent(family) + "&page=" + page;
const shellImage = (family, shell) => STATIC ? "pages/" + safe(family) + "/shell-" + safe(shell) + ".png"
  : "/shell-page.png?family=" + encodeURIComponent(family) + "&shell=" + encodeURIComponent(shell);
const exportLink = (family, kind) => STATIC ? "data/" + safe(family) + "/matrix." + kind
  : "/export." + kind + "?family=" + encodeURIComponent(family);

async function api(url, body) {
  if (STATIC) return staticApi(url);
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

// ---- data helpers ---------------------------------------------------------------------------------

const rows = () => state.trial ? state.trial.rows : [];
const rowOf = id => rows().find(row => row.component.component_id === id);
const current = () => rowOf(state.selected);
const decisionOf = row => row.review ? row.review.action : "pending";

// The assessment that stands for a row: the reviewer's correction when there is one, else the agent's proposal.
function standing(row) {
  const agent = row.systems.agent;
  if (!agent) return null;
  if (row.review && row.review.action === "correct") return row.review.corrected_assessment;
  return agent.assessment;
}

function visibleRows() {
  const status = $("#filter-status").value, decision = $("#filter-decision").value;
  return rows().filter(row => row.component.shell_id === state.shell
    && (!status || (standing(row) || {}).status === status)
    && (!decision || decisionOf(row) === decision));
}

function passagesFor(row) {
  const agent = row.systems.agent;
  const seen = new Map();
  for (const passage of [...(agent ? agent.candidates : []), ...(row.reviewer_passages || []), ...state.found]) {
    if (!seen.has(passage.passage_id)) seen.set(passage.passage_id, passage);
  }
  return [...seen.values()];
}

// ---- start ----------------------------------------------------------------------------------------

async function start() {
  state.overview = await api("/api/overview");
  const pick = $("#trial");
  for (const trial of state.overview.trials) {
    pick.append(h("option", { value: trial.family_id }, `${trial.name} · ${trial.components} components`));
  }
  pick.addEventListener("change", () => loadTrial(pick.value).catch(error => { pick.value = state.family; toast(error.message); }));
  if (STATIC && !hosted()) {  // a read-only copy holds no review decisions
    $("#filter-decision").hidden = true;
    const keys = $(".keys");
    keys.textContent = "Keys: j k";
    keys.title = "Keyboard: j and k move through the list";
  }
  $("#upload-open").hidden = !(hosted() && state.overview.live.uploads);
  renderMode();
  renderResults();
  renderMethod();
  if (state.overview.trials.length) await loadTrial(state.overview.trials[0].family_id);
}

function renderMode() {
  const live = state.overview.live, node = $("#mode");
  node.className = "mode" + (live.enabled ? " live" : "");
  node.textContent = live.enabled && STATIC ? `Hosted copy · live runs on · ${live.hybrid ? "Hybrid + Haiku · " : ""}${live.model}`
    : live.enabled
    ? `Live runs on · ${live.hybrid ? "Hybrid + Haiku · " : ""}${live.model} · $${(live.estimated_usd || 0).toFixed(2)} of a $${live.max_usd.toFixed(2)} soft limit`
    : STATIC ? (state.overview.access === "restricted" ? "Restricted copy · read-only · do not share" : "Hosted copy · read-only") : "Replay only";
  node.title = live.enabled && STATIC ? "The agent can be run on a component from the Trace tab. Each run calls the model now. Live results and review decisions are kept on this page until it is reloaded. Export the matrix to keep them."
    : live.enabled ? "The agent can be run on a component from the Trace tab. The limit is checked before every model call, so spend can pass it by one call."
    : STATIC ? (state.overview.access === "restricted" ? "This copy holds documents whose redistribution has not been approved. It is for the team only. " : "")
      + "Saved runs are shown. Review and live runs work in the local demo." : "No API key was set, so saved runs are replayed.";
  if (state.overview.reviewer) {
    node.textContent += ` · reviewer ${state.overview.reviewer}`;
    node.title += " Decisions are saved in this reviewer's own folder, and the Results view is off.";
  }
}

async function loadTrial(family, keep) {
  state.trial = await api(`/api/trial?family=${encodeURIComponent(family)}`);
  state.family = family;
  state.found = [];
  $("#trial").value = family;
  const shells = Object.keys(state.trial.shells).filter(id => rows().some(row => row.component.shell_id === id));
  if (!keep || !shells.includes(state.shell)) state.shell = shells[0];
  $("#page-count").textContent = state.trial.sap_pages.length;
  $("#page-number").max = state.trial.sap_pages.length;
  for (const kind of ["csv", "json"]) {
    const link = $("#export-" + kind);
    link.href = exportLink(family, kind);
    if (STATIC) link.download = `traceability-matrix-${safe(family)}.${kind}`;  // a static host sends no file name
    // With the function, the matrix is written from what this page holds now: live results and decisions included.
    link.onclick = hosted() ? event => { event.preventDefault(); hostedExport(kind).catch(error => toast(error.message)); } : null;
  }
  const images = state.trial.page_images !== false;
  $("#page-image").hidden = !images;
  $("#page-note").dataset.none = images ? "" : state.trial.uploaded ? "An uploaded SAP has no page images here. Open the Passages tab for its text."
    : "Page images are not part of this hosted copy. Open the Passages tab for the SAP text.";
  $("#shell-note").textContent = state.trial.uploaded ? "The shell labels of an uploaded SAP are the ones you wrote."
    : images ? "This shell is not a page of the SAP file, so no image is available." : "Page images are not part of this hosted copy.";
  if (!images && state.source !== "shell") { state.source = "passages"; renderSourceTabs(); }
  renderShells();
  renderList();
  if (!keep || !current()) {
    const first = visibleRows()[0];
    select(first ? first.component.component_id : null);
  } else {
    renderDetail();
  }
  if (!keep) showPage(1, null);
}

// ---- left pane ------------------------------------------------------------------------------------

function renderShells() {
  const pick = $("#shell");
  pick.replaceChildren();
  for (const [id, shell] of Object.entries(state.trial.shells)) {
    const count = rows().filter(row => row.component.shell_id === id).length;
    if (!count) continue;
    const kind = shell.type.charAt(0).toUpperCase() + shell.type.slice(1);
    pick.append(h("option", { value: id, selected: id === state.shell },
      `${kind}: ${shell.label}${shell.authenticity === "constructed" ? " (constructed)" : ""} · ${count}`));
  }
}

function renderList() {
  const list = $("#components");
  list.replaceChildren();
  for (const row of visibleRows()) {
    const component = row.component, assessment = standing(row), decision = decisionOf(row);
    list.append(h("li", {
      class: component.component_id === state.selected ? "on" : "", "data-id": component.component_id,
      onclick: () => select(component.component_id),
    },
      h("div", { class: "where" }, words(component.kind)),
      h("div", { class: "text" }, component.label),
      h("div", { class: "tags" }, badge(assessment && assessment.status),
        decision !== "pending" ? h("span", { class: "decision " + decision }, DECISION[decision]) : null)));
  }
  if (!list.children.length) list.append(h("li", { class: "empty" }, "No component matches the filters."));
  const summary = hosted() && rows().some(row => row.systems.agent) ? countDecisions() : state.trial.summary;
  $("#progress").textContent = summary
    ? `${summary.accept} accepted · ${summary.correct} corrected · ${summary.reject} rejected · ${summary.pending} pending`
    : state.trial.uploaded ? `${rows().length} labels · none run yet. Open one and press Run the agent now on the Trace tab.`
    : STATIC ? (rows().some(row => row.systems.agent) ? `${rows().length} components · proposals shown as the agent made them`
        : "No saved agent run is part of this hosted copy for this trial.")
      : "No agent run is loaded for this trial.";
  // The Results view follows the trial. An uploaded SAP shows its own runs, which change as labels are run and decided.
  if (state.trial.uploaded || state.resultsFor !== state.family) renderResults();
}

function select(id) {
  state.selected = id;
  state.correcting = null;
  state.run = null;
  $$("#components li").forEach(node => node.classList.toggle("on", node.dataset.id === id));
  const active = $("#components li.on");
  if (active) active.scrollIntoView({ block: "nearest" });
  renderDetail();
  const row = current();
  const assessment = row && standing(row);
  if (assessment && assessment.evidence.length) showEvidence(assessment.evidence[0]);
  else { state.quote = null; drawMarks([]); }
  renderShellImage();
  renderPassages();
}

// ---- centre pane ----------------------------------------------------------------------------------

function renderDetail() {
  const row = current();
  $("#detail").hidden = !row;
  $("#detail-empty").hidden = !!row;
  if (!row) return;
  const component = row.component, context = component.context, shell = state.trial.shells[component.shell_id] || {};
  $("#kind").textContent = `${words(component.kind)} · ${shell.type || "shell"}${shell.authenticity === "constructed" ? " (constructed)" : ""}`;
  $("#label").textContent = component.label;
  const facts = [
    ["Population", context.population], ["Endpoint", context.endpoint], ["Visit", context.visit],
    ["Treatment groups", (context.treatment_groups || []).join("; ")],
    ["Nearby labels", (context.surrounding_labels || []).join("; ")], ["Location", component.locator],
  ];
  $("#context").replaceChildren(...facts.filter(([, value]) => value).flatMap(([name, value]) => [h("dt", {}, name), h("dd", {}, value)]));
  renderFinding();
  renderTrace();
  renderCompare();
}

function findingRow(name, text, value) {
  const [dot, labelText] = FINDING[value] || ["", value || ""];
  return h("tr", {}, h("th", {}, name), h("td", {}, text || ""),
    h("td", { class: "state" }, h("span", { class: "dot " + dot }), labelText));
}

function conflictRow(check) {
  if (!check) return null;
  if (check.usable_answer === false) {
    return h("tr", {}, h("th", {}, "Conflict check"), h("td", {}, "The check returned no usable answer, so this status was not checked for a conflict."),
      h("td", { class: "state" }, h("span", { class: "dot part" }), "Not checked"));
  }
  const clashes = (check.slots || []).filter(counts);
  const unproven = (check.slots || []).filter(slot => slot.relation === "different" && !clashes.includes(slot));
  if (!clashes.length && unproven.length) {
    return h("tr", {}, h("th", {}, "Conflict check"),
      h("td", {}, "The check reported a difference that did not pass every test, so the status stands. ",
        unproven.map(slot => h("div", { class: "scope" }, `${slot.slot}: '${slot.label_value}' against '${slot.sap_value}'. Set aside because ${reasons(slot)}.`))),
      h("td", { class: "state" }, h("span", { class: "dot part" }), "Difference set aside"));
  }
  const before = check.checks_before;
  const text = clashes.length
    ? clashes.map(slot => h("div", {}, `${slot.slot}: the label says '${slot.label_value}', SAP page ${slot.page} prescribes '${slot.sap_value}'.`,
        slot.scope_quote ? h("div", { class: "scope" }, `What the rule applies to, SAP page ${slot.scope_page}: "${slot.scope_quote}"`) : null))
    : `Checked ${(check.slots || []).length} value${(check.slots || []).length === 1 ? "" : "s"} the label states against the SAP's rules.`;
  return h("tr", {}, h("th", {}, "Conflict check"),
    h("td", {}, text, clashes.length && before ? h("div", { class: "scope" },
      `Before this check the claim was recorded as ${words(before.claim_finding)} and the status was ${STATUS[check.status_before] || check.status_before}. `
      + "The check changed the claim finding, and the status follows from the findings.") : null),
    h("td", { class: "state" }, h("span", { class: "dot " + (clashes.length ? "clash" : "yes") }), clashes.length ? "Conflict found" : "No conflict"));
}

// The findings that give the status on record. A run saved before a conflict was written into the findings
// still carries the assessor's own claim finding, so the conflict is applied here for display.
function standingChecks(agent) {
  const checks = agent.checks, check = agent.conflict_check;
  if (checks && check && check.conflicts > 0 && checks.claim_finding !== "conflicting") return { ...checks, claim_finding: "conflicting" };
  return checks;
}

function evidenceList(assessment, row, editable) {
  if (!assessment.evidence.length) {
    return h("p", { class: "none-note" }, assessment.status === "not_found_in_supplied_sap"
      ? "No SAP passage is cited. The status records an absence." : "No SAP passage is cited.");
  }
  const texts = new Map(passagesFor(row).map(passage => [passage.passage_id, passage.text]));
  return h("ol", { class: "evidence" }, assessment.evidence.map((item, index) => {
    const unverified = texts.has(item.passage_id) && !wholeWords(squash(item.quote), texts.get(item.passage_id));
    return h("li", { class: state.quote === item.quote ? "on" : "" },
      h("button", { class: "quote", onclick: () => showEvidence(item), title: "Show on the SAP page" },
        h("div", { class: "ref" }, h("b", {}, `SAP p. ${item.page}`), ` · ${item.section || "section not identified"}`,
          item.extraction === "ocr" ? " · scanned page" : "", unverified ? h("span", { class: "flag" }, "quotation not verified") : null),
        h("q", {}, item.quote)),
      editable ? h("button", { class: "remove", onclick: () => { state.correcting.evidence.splice(index, 1); renderFinding(); } }, "Remove") : null);
  }));
}

function renderFinding() {
  const row = current(), box = $("#tab-finding");
  const agent = row.systems.agent;
  if (!agent) {
    box.replaceChildren(h("p", { class: "none-note" }, state.trial.uploaded ? "No run yet. Open the Trace tab and press Run the agent now." : STATIC ? "No saved agent run is part of this hosted copy for this component." : "No agent run is loaded for this component. Open the Trace tab to run it."));
    return;
  }
  if (state.correcting) { renderCorrection(row, box); return; }
  const assessment = standing(row), corrected = row.review && row.review.action === "correct";
  const checks = standingChecks(agent), decision = decisionOf(row);
  const parts = [
    h("div", { class: "section" },
      h("div", { class: "verdict" }, badge(assessment.status),
        h("span", { class: "by" }, corrected ? "Corrected by the reviewer" : agent.handed_off ? "Handed to a reviewer by the agent" : "Proposed by the agent")),
      h("p", { class: "rationale" }, assessment.rationale)),
  ];
  const unread = unreadNote(state.family, assessment);
  if (unread) parts.push(h("div", { class: "section unread-note" }, h("h3", {}, "Needs a check"), h("p", {}, unread)));
  if (checks && !corrected) {
    parts.push(h("div", { class: "section" }, h("h3", {}, "How the status was reached"),
      h("table", { class: "findings" },
        findingRow("Claim", checks.claim, checks.claim_finding),
        findingRow("Applies to", checks.applies_to, checks.applies_to_finding),
        conflictRow(agent.conflict_check))));
  }
  if (assessment.open_questions.length) {
    parts.push(h("div", { class: "section" }, h("h3", {}, "Open questions"),
      h("ul", { class: "questions" }, assessment.open_questions.map(question => h("li", {}, question)))));
  }
  if ((assessment.convention_ids || []).length) {
    const rules = new Map((state.trial.conventions || []).map(rule => [rule.convention_id, rule.rule]));
    parts.push(h("div", { class: "section" }, h("h3", {}, "Display convention, not SAP evidence"),
      h("ul", { class: "questions" }, assessment.convention_ids.map(id => h("li", {}, h("code", {}, id), rules.get(id) ? ` ${rules.get(id)}` : "")))));
  }
  parts.push(h("div", { class: "section" }, h("h3", {}, "SAP evidence"), evidenceList(assessment, row, false)));
  if (STATIC && !hosted()) {
    parts.push(h("div", { class: "review" }, h("h3", { class: "kind" }, "Reviewer decision"),
      h("p", { class: "none-note" }, "This hosted copy is read-only. Accept, correct, and reject work in the local demo, which saves each decision to a file.")));
    box.replaceChildren(...parts);
    return;
  }
  const note = h("textarea", { id: "note", placeholder: "Reviewer note (optional)", rows: 1 }, row.review && row.review.note || "");
  parts.push(h("div", { class: "review" },
    h("h3", { class: "kind" }, "Reviewer decision"), note,
    h("div", { class: "actions" },
      h("button", { class: "btn primary", onclick: () => decide("accept") }, "Accept"),
      h("button", { class: "btn", onclick: () => beginCorrection(row) }, "Correct"),
      h("button", { class: "btn danger", onclick: () => decide("reject") }, "Reject"),
      decision !== "pending" ? h("button", { class: "btn", onclick: () => decide("pending") }, "Back to pending") : null,
      h("span", { class: "state-line" }, `Decision: ${DECISION[decision].toLowerCase()}`)),
    hosted() ? h("p", { class: "none-note", id: "review-kept" }, "Each decision is checked by the server and kept on this page until it is reloaded. Export the matrix to keep your decisions.") : null));
  box.replaceChildren(...parts);
}

// The conventions that can apply to this component's shell: one written for constructed shells is not offered elsewhere.
function conventionsFor(row) {
  const shell = state.trial.shells[row.component.shell_id] || {};
  return (state.trial.conventions || []).filter(rule => shell.authenticity === "constructed" || rule.applies_to === "all_shells");
}

function beginCorrection(row) {
  const assessment = standing(row);
  state.correcting = {
    status: assessment.status, rationale: assessment.rationale, questions: assessment.open_questions.join("\n"),
    evidence: assessment.evidence.map(item => ({ ...item })), conventions: new Set(assessment.convention_ids || []),
  };
  state.source = "passages";
  renderSourceTabs();
  renderFinding();
  renderPassages();
}

function renderCorrection(row, box) {
  const draft = state.correcting;
  const status = h("select", { onchange: event => { draft.status = event.target.value; } },
    Object.entries(STATUS).map(([value, name]) => h("option", { value, selected: value === draft.status }, name)));
  const rationale = h("textarea", { rows: 4, oninput: event => { draft.rationale = event.target.value; } }, draft.rationale);
  const questions = h("textarea", { rows: 2, placeholder: "One question per line. Needed for partially supported and needs review.",
    oninput: event => { draft.questions = event.target.value; } }, draft.questions);
  box.replaceChildren(
    h("div", { class: "section" }, h("h3", {}, "Correction"),
      h("div", { class: "form-row" }, h("label", {}, "Status"), status),
      h("div", { class: "form-row" }, h("label", {}, "Rationale"), rationale),
      h("div", { class: "form-row" }, h("label", {}, "Open questions"), questions),
      conventionsFor(row).length ? h("div", { class: "form-row" }, h("label", {}, "Display convention that covers this label (kept separate from SAP evidence, and recorded only with the not found status)"),
        conventionsFor(row).map(rule => h("label", { class: "check", title: rule.scope || "" },
          h("input", { type: "checkbox", checked: draft.conventions.has(rule.convention_id),
            onchange: event => { event.target.checked ? draft.conventions.add(rule.convention_id) : draft.conventions.delete(rule.convention_id); } }),
          h("span", {}, rule.rule)))) : null),
    h("div", { class: "section" }, h("h3", {}, "SAP evidence in the correction"),
      evidenceList({ ...draft, evidence: draft.evidence, status: draft.status }, row, true),
      h("p", { class: "hint" }, "To add evidence, select the exact words in a passage on the right and press Cite selection. Search finds passages anywhere in the SAP.")),
    h("div", { class: "review" },
      h("textarea", { id: "note", placeholder: "Reviewer note (optional)", rows: 1 }),
      h("div", { class: "actions" },
        h("button", { class: "btn primary", onclick: () => decide("correct") }, "Save correction"),
        h("button", { class: "btn", onclick: () => { state.correcting = null; renderFinding(); renderPassages(); } }, "Cancel"))));
}

async function decide(action) {
  const row = current();
  if ((STATIC && !hosted()) || !row || !row.systems.agent) return;
  const body = { family: state.family, mapping_id: row.systems.agent.mapping_id, action, note: ($("#note") || {}).value || "" };
  if (action === "correct") {
    const draft = state.correcting;
    body.correction = {
      status: draft.status, rationale: draft.rationale,
      evidence: draft.evidence.map(item => ({ passage_id: item.passage_id, quote: item.quote })),
      open_questions: draft.questions.split("\n").map(line => line.trim()).filter(Boolean), convention_ids: [...draft.conventions],
    };
  }
  try {
    if (hosted()) {
      // No store is behind a hosted copy. The function checks the decision, and this page keeps it.
      const passages = action === "correct" ? citedFound(row, body.correction.evidence) : [];
      const answer = await (await hostedPost("review", { family: state.family, ...uploadPart(state.family), proposal: proposalOf(row), action, note: body.note,
        correction: body.correction || null, passages })).json();
      row.review = answer.review;
      row.reviewer_passages = passages;
      state.correcting = null;
      renderList();
      renderDetail();
      renderPassages();
      return;
    }
    await api("/api/review", body);
    state.correcting = null;
    await loadTrial(state.family, true);
    renderList();
    renderPassages();
  } catch (error) { toast(error.message); }
}

// ---- trace ----------------------------------------------------------------------------------------

function stepNode(step, pending, record) {
  let cls = "", title, sub = null;
  switch (step.type) {
    case "hybrid":
      title = "Retrieving passages with BM25 and BGE for Haiku reranking";
      break;
    case "started":
      title = h("span", {}, step.hybrid ? "Hybrid search ranked " : "Keyword search ranked ", h("b", {}, `${step.candidates.length} candidate passages`));
      sub = step.context === "full" ? "The whole SAP is in the model's context. The candidates are pointers." : "The model sees these passages and what its lookups return.";
      break;
    case "model_call":
      title = h("span", {}, h("b", {}, `Model call ${step.number}`), step.tool_calls.length ? " asked for " : " ended without a tool call",
        step.tool_calls.map((name, index) => [index ? ", " : "", h("code", {}, name)]));
      sub = `${step.output_tokens || 0} output tokens · served by ${step.served_model}`;
      break;
    case "lookup": {
      cls = "tool";
      const input = Object.values(step.input)[0];
      const pages = [...new Set(step.returned.map(item => item.page))].sort((a, b) => a - b);
      title = h("span", {}, h("b", {}, words(step.tool)), " ", h("code", {}, String(input)));
      sub = step.returned.length ? `Returned ${step.returned.length} passages on SAP page${pages.length === 1 ? "" : "s"} ${pages.join(", ")}` : "Returned nothing";
      break;
    }
    case "search_requested":
      cls = "bad";
      title = h("span", {}, h("b", {}, "Code sent the answer back"), ": not found needs a documented search");
      break;
    case "answer_rejected":
      cls = "bad";
      title = h("span", {}, h("b", {}, `Code rejected the answer`), ` (attempt ${step.attempt})`);
      sub = h("span", {}, step.reasons.join(" "));
      break;
    case "answer_accepted": {
      cls = "ok";
      const checks = step.checks || {};
      title = h("span", {}, h("b", {}, "Code accepted the answer "), badge(step.status));
      sub = `Claim ${words(checks.claim_finding)} · applies to ${words(checks.applies_to_finding)} · ${step.citations || 0} quotation${step.citations === 1 ? "" : "s"} located on the cited pages`;
      break;
    }
    case "conflict_check": {
      // Runs saved before the step carried these fields fall back to the run's own conflict record.
      const clash = step.conflicts.length > 0;
      const unusable = step.usable === false || (step.usable === undefined && record && record.usable_answer === false);
      const unproven = !clash && (step.differences_not_verified > 0 || (step.differences_not_verified === undefined
        && (step.slots || []).some(slot => slot.relation === "different")));
      cls = clash ? "bad" : unusable || unproven ? "warn" : "ok";
      title = h("span", {}, h("b", {}, "Conflict check"), clash ? " found a different rule in the SAP "
        : unusable ? " returned no usable answer, so the status was not checked "
        : unproven ? " reported a difference that code could not verify, so the status stands " : " found no conflict ", clash ? badge(step.status) : null);
      const slots = step.slots || [];
      const outcome = slot => slot.relation !== "different" ? slot.relation
        : counts(slot) || (slot.set_aside_because === undefined && clash) ? "different: counts as a conflict" : `different: set aside, ${reasons(slot)}`;
      sub = slots.length ? h("table", { class: "slots" },
        h("tr", {}, h("th", {}, "Value the label states"), h("th", {}, "SAP prescribes"), h("th", {}, "Outcome")),
        slots.map(slot => h("tr", { class: counts(slot) ? "different" : "" }, h("td", {}, `${slot.slot}: ${slot.label_value}`),
          h("td", {}, slot.sap_value || "", slot.scope_quote ? h("div", { class: "scope" }, `Applies to (p. ${slot.scope_page}): "${slot.scope_quote}"`) : null),
          h("td", {}, outcome(slot))))) : null;
      break;
    }
    case "handed_off":
      cls = "bad";
      title = h("span", {}, h("b", {}, "Handed to a reviewer "), badge("needs_review"));
      sub = (step.reasons || []).join(" ");
      break;
    default:
      title = h("span", {}, step.type);
  }
  return h("li", { class: cls + (pending ? " pending" : "") },
    h("div", { class: "t" }, step.seconds !== undefined ? `${step.seconds.toFixed(1)}s` : ""),
    h("div", {}, h("div", { class: "pin" })),
    h("div", { class: "what" }, title, sub ? h("div", { class: "sub" }, sub) : null));
}

function costOf(usage) {
  const prices = state.overview.live.prices;
  if (!prices || !usage) return null;
  const [input, output, read] = prices;
  return ((usage.input_tokens || 0) * input + (usage.cache_creation_input_tokens || 0) * input * 2
    + (usage.cache_read_input_tokens || 0) * read + (usage.output_tokens || 0) * output) / 1e6;
}

function renderTrace() {
  const row = current(), box = $("#tab-trace");
  const agent = row.systems.agent, live = state.overview.live, run = state.run;
  const steps = run ? run.steps : (agent && agent.steps) || [];
  const shown = run && run.mode === "replay" ? run.shown : steps.length;
  const busy = run && !run.finished;
  const head = h("div", { class: "trace-head" },
    live.enabled ? h("button", { class: "btn primary", disabled: busy || live.exhausted || !!batch(), onclick: runLive }, busy && run.mode === "live" ? "Running..." : "Run the agent now") : null,
    agent && agent.steps ? h("button", { class: "btn", disabled: busy, onclick: replay }, wasLive(agent) ? "Replay this run" : "Replay the saved run") : null,
    agent ? h("span", { class: "meta" }, [
      `${agent.model_calls || 0} model call${agent.model_calls === 1 ? "" : "s"}`,
      `${(agent.lookups || []).length} lookup${(agent.lookups || []).length === 1 ? "" : "s"}`,
      steps.length ? `${steps[steps.length - 1].seconds.toFixed(1)} s` : null,
      costOf(agent.usage) !== null ? `about $${costOf(agent.usage).toFixed(3)}` : null,
    ].filter(Boolean).join(" · ")) : null);
  const body = steps.length
    ? h("ol", { class: "steps" }, steps.map((step, index) => stepNode(step, index >= shown, !run || run.mode === "replay" ? agent && agent.conflict_check : null)))
    : h("p", { class: "none-note" }, agent ? "This saved run has no step record. It was made before steps were recorded."
        : live.enabled ? "No run yet. Press Run the agent now." : "No run is loaded for this component.");
  box.replaceChildren(head, h("p", { class: "none-note", id: "trace-kind" }, traceKind(agent, run, live)), body);
}

const wasLive = agent => !!(agent && agent.settings && agent.settings.source === "demo live run");

// One sentence saying what the steps below are, so a replay is never taken for a live run.
function traceKind(agent, run, live) {
  if (run && run.mode === "live") {
    return run.finished ? "This live run ended without a result."
      : "Live run in progress. The agent is calling the model now, and each step appears when the server reports it.";
  }
  if (wasLive(agent)) {
    const at = agent.settings.ran_at ? new Date(agent.settings.ran_at) : null;
    return `Live run made ${at && !isNaN(at) ? "at " + at.toLocaleTimeString() : "in this session"}.`
      + (run && run.mode === "replay" ? " Its steps are being replayed at the speed they happened." : "")
      + (STATIC ? " It is kept until the page is reloaded." : "");
  }
  if (!agent || !agent.steps) return "";
  return "Saved run, made before this page was opened. Replay shows its steps at the speed they were recorded and calls no model."
    + (live.enabled ? " Press Run the agent now for a live run." : STATIC ? " Live runs work in the local demo." : "");
}

function replay() {
  const agent = current().systems.agent;
  const run = { mode: "replay", steps: agent.steps, shown: 0, finished: false, id: state.selected };
  state.run = run;
  const next = () => {
    if (state.run !== run) return;
    run.shown += 1;
    run.finished = run.shown >= run.steps.length;
    renderTrace();
    if (run.finished) return;
    // The recorded gap between two steps, unchanged: a replay takes as long as the run took.
    const gap = (run.steps[run.shown].seconds - run.steps[run.shown - 1].seconds) * 1000;
    setTimeout(next, Math.max(60, gap));
  };
  renderTrace();
  setTimeout(next, Math.max(60, (run.steps.length ? run.steps[0].seconds : 0) * 1000));
}

function runLive() {
  const id = state.selected;
  const run = { mode: "live", steps: [], finished: false, id };
  state.run = run;
  renderTrace();
  if (STATIC) return runHosted(run, id);
  const target = `family=${encodeURIComponent(state.family)}&component=${encodeURIComponent(id)}`;
  const source = new EventSource(`/api/run?${target}&token=${encodeURIComponent(state.overview.live.token)}`);
  source.addEventListener("step", event => {
    run.steps.push(JSON.parse(event.data));
    if (state.run === run) renderTrace();
  });
  source.addEventListener("done", async event => {
    source.close();
    run.finished = true;
    const done = JSON.parse(event.data);
    state.overview.live = done.live;
    renderMode();
    if (done.replaced_decision) toast(`The earlier decision (${done.replaced_decision}) was on the previous proposal. This new proposal is pending.`);
    const stay = state.selected === id, tab = state.tab;
    await loadTrial(state.family, true);
    renderList();
    if (stay) { state.run = null; state.tab = tab; renderDetail(); const assessment = standing(current()); if (assessment.evidence.length) showEvidence(assessment.evidence[0]); renderPassages(); }
  });
  source.addEventListener("failed", event => {
    source.close();
    run.finished = true;
    const failed = JSON.parse(event.data);
    if (failed.live) { state.overview.live = failed.live; renderMode(); }
    toast(failed.error);
    if (state.run === run) renderTrace();
  });
  source.onerror = () => {
    if (run.finished) return;
    source.close();
    run.finished = true;
    if (run.steps.length) {
      toast("The connection to the demo server was lost during the run.");
    } else {
      // Nothing arrived, so the run never started. A restarted server has a new session token: fetch it and say so.
      api("/api/overview").then(overview => { state.overview = overview; renderMode(); if (state.run === run) renderTrace(); },
        () => {});
      toast("The run could not start. If the demo server was restarted, press Run the agent now again.");
    }
    if (state.run === run) renderTrace();
  };
}

// A live run on a hosted copy. For a trial of the copy the request names the component. For an uploaded SAP it
// carries the SAP pages and the label. The reply is the stream of steps either way.
// It resolves to true when the run gave a result. A run that gave none leaves its reason in run.error.
async function runHosted(run, id, own) {
  const trial = own || state.trial, family = trial.family_id || state.family;
  const row = trial.rows.find(item => item.component.component_id === id), shell = trial.shells[row.component.shell_id];
  const finish = message => { run.finished = true; run.error = message; if (message) toast(message); if (state.run === run) renderTrace(); };
  let result = false;
  try {
    const response = uploads[family]
      ? await hostedPost("trace", { ...uploadPart(family), component: row.component, output_type: shell.type })
      : await hostedPost("run", { family, component: id });
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = "", ended = false;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let at;
      while ((at = buffer.indexOf("\n\n")) >= 0) {
        const block = buffer.slice(0, at);
        buffer = buffer.slice(at + 2);
        const kind = (block.match(/^event: (.*)$/m) || [])[1], data = (block.match(/^data: (.*)$/m) || [])[1];
        if (!kind || !data) continue;
        const payload = JSON.parse(data);
        if (kind === "step") { run.steps.push(payload); if (state.run === run) renderTrace(); if (run.onStep) run.onStep(); continue; }
        ended = true;
        if (kind === "failed") { finish(payload.error); continue; }
        run.finished = true;
        result = true;
        if (row.review && row.review.action !== "pending") toast(`The earlier decision (${row.review.action}) was on the previous proposal. This new proposal is pending.`);
        row.systems.agent = payload.agent;
        row.review = null;
        row.reviewer_passages = [];
        Object.assign(liveLocated[family] || (liveLocated[family] = {}), payload.located || {});
        if (state.family !== family) continue;
        const tab = state.tab;
        renderList();
        if (state.selected === id) { state.run = null; state.tab = tab; renderDetail(); const assessment = standing(current()); if (assessment.evidence.length) showEvidence(assessment.evidence[0]); renderPassages(); }
      }
    }
    if (!ended) finish("The live run ended before its result arrived. Try again.");
  } catch (error) { finish(error.message); }
  return result;
}

// ---- results of your own SAP ----------------------------------------------------------------------

const batch = () => state.batch && !state.batch.finished ? state.batch : null;

function batchText() {
  const job = batch();
  if (!job) return "";
  const row = uploads[job.family].trial.rows.find(item => item.component.component_id === job.current);
  return `Label ${job.done + 1} of ${job.total}${row ? `: ${row.component.label}` : ""} · ${job.steps} step${job.steps === 1 ? "" : "s"} so far`;
}

// Runs the agent on every label of the uploaded SAP that has no proposal yet. One label at a time, because the
// function takes one run at a time. It stops at the first run that gives no result, so a limit is not hit over and over.
async function runRemaining() {
  const trial = state.trial;
  if (batch() || !trial || !trial.uploaded) return;
  const ids = trial.rows.filter(row => !row.systems.agent).map(row => row.component.component_id);
  if (!ids.length) return;
  const job = { family: trial.family_id, total: ids.length, done: 0, current: null, steps: 0, stop: false, finished: false, error: null };
  const show = () => { if (state.family === job.family) { renderResults(); if (current()) renderTrace(); } };
  state.batch = job;
  for (const id of ids) {
    if (job.stop) break;
    const run = { mode: "live", steps: [], finished: false, id };
    run.onStep = () => { job.steps = run.steps.length; const line = $("#batch-line"); if (line) line.textContent = batchText(); };
    job.current = id;
    job.steps = 0;
    if (state.family === job.family && state.selected === id) state.run = run;
    show();
    if (!await runHosted(run, id, trial)) { job.error = run.error || "The run ended without a result."; break; }
    job.done += 1;
  }
  job.finished = true;
  job.current = null;
  show();
}

// The second pass runs only after a first pass that found support. Without it, the first pass's own findings say why.
function conflictText(check, checks) {
  if (!check) {
    const found = checks && [checks.claim_finding, checks.applies_to_finding].includes("conflicting");
    return found ? "The first pass found a conflict, so no second call was made" : "Not run";
  }
  if (check.usable_answer === false) return "Not checked";
  const clashes = (check.slots || []).filter(counts);
  if (clashes.length) return clashes.map(slot => `The label says '${slot.label_value}', SAP page ${slot.page} prescribes '${slot.sap_value}'`).join("; ");
  return (check.slots || []).some(slot => slot.relation === "different") ? "A difference was set aside" : "No conflict";
}

// The Results view when the trial is a SAP the visitor uploaded: what the agent did on it in this session.
function renderUploadResults(box) {
  const trial = state.trial, own = uploads[trial.family_id], list = trial.rows, live = state.overview.live;
  const job = batch() && state.batch.family === trial.family_id ? state.batch : null;
  const last = state.batch && state.batch.finished && state.batch.family === trial.family_id ? state.batch : null;
  const ran = list.filter(row => row.systems.agent), left = list.length - ran.length, plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;
  const tally = {};
  for (const row of ran) tally[row.systems.agent.assessment.status] = (tally[row.systems.agent.assessment.status] || 0) + 1;
  const proposed = Object.keys(STATUS).filter(key => tally[key]).map(key => `${tally[key]} ${STATUS[key].toLowerCase()}`).join(" · ");
  const evidenceSummary = assessment => {
    const pages = [...new Set(assessment.evidence.map(item => item.page).filter(Boolean))].sort((a, b) => a - b);
    return assessment.evidence.length ? plural(assessment.evidence.length, "quotation")
      + (pages.length ? ` · SAP page${pages.length === 1 ? "" : "s"} ${pages.join(", ")}` : "") : "None cited";
  };
  const seconds = agent => { const steps = agent.steps || []; return steps.length ? steps[steps.length - 1].seconds : 0; };
  const decisions = countDecisions();
  const open = id => {
    $('.views button[data-view="workbench"]').click();
    const shell = rowOf(id).component.shell_id;
    if (state.shell !== shell) { state.shell = shell; $("#shell").value = shell; renderList(); }
    select(id);
  };
  const save = kind => h("button", { class: "btn", onclick: () => hostedExport(kind).catch(error => toast(error.message)) }, `Export matrix: ${kind.toUpperCase()}`);
  const table = h("table", { class: "table left own" },
    h("thead", {}, h("tr", {}, ["Label", "Agent proposal", "Agent evidence", "Agent conflict check", "Your decision", "Final assessment", "Run"].map(name => h("th", {}, name)))),
    h("tbody", {}, list.map(row => {
      const agent = row.systems.agent, id = row.component.component_id, assessment = agent && agent.assessment;
      const decision = decisionOf(row), final = agent && ["accept", "correct"].includes(decision) ? standing(row) : null;
      return h("tr", { title: "Open this label in the Workbench", onclick: () => open(id) },
        h("td", {}, h("b", {}, row.component.label), h("div", { class: "of" }, words(row.component.kind))),
        h("td", { class: "proposal-status" }, agent ? [badge(assessment.status), unreadNote(trial.family_id, assessment) ? h("div", { class: "of unread-note" }, unreadNote(trial.family_id, assessment)) : null] : h("span", { class: "of" }, job && job.current === id ? "Running now" : "Not run yet")),
        h("td", { class: "proposal-evidence" }, agent ? evidenceSummary(assessment) : ""),
        h("td", { class: "proposal-conflict" }, agent ? conflictText(agent.conflict_check, agent.checks) : ""),
        h("td", {}, agent ? DECISION[decision] : ""),
        h("td", { class: "final-assessment" }, final
          ? [badge(final.status), h("div", { class: "of final-evidence" }, evidenceSummary(final)),
            unreadNote(trial.family_id, final) ? h("div", { class: "of unread-note" }, unreadNote(trial.family_id, final)) : null]
          : h("span", { class: "of" }, !agent ? "Not run yet" : decision === "reject" ? "No final assessment" : "Pending review")),
        h("td", {}, agent ? [plural(agent.model_calls || 0, "model call"), seconds(agent) ? `${seconds(agent).toFixed(1)} s` : null,
          costOf(agent.usage) !== null ? `about $${costOf(agent.usage).toFixed(2)}` : null].filter(Boolean).join(" · ") : ""));
    })));
  box.replaceChildren(...[
    h("h1", {}, "Results for your SAP"),
    h("p", { class: "lede" }, `${own.name}: the agent has run on ${ran.length} of ${plural(list.length, "label")}.` + (proposed ? ` Proposed: ${proposed}.` : "")),
    h("div", { class: "trace-head" },
      h("button", { class: "btn primary", id: "run-remaining", disabled: !left || !!batch() || live.exhausted, onclick: runRemaining },
        job ? "Running..." : left ? `Run the agent on the ${plural(left, "label")} not yet run` : "Every label has been run"),
      job ? h("button", { class: "btn", disabled: job.stop, onclick: () => { job.stop = true; renderResults(); } }, job.stop ? "Stopping after this label" : "Stop after this label") : null,
      ran.length ? save("csv") : null, ran.length ? save("json") : null,
      h("span", { class: "meta", id: "batch-line" }, batchText())),
    last && last.error ? h("p", { class: "none-note" }, `The runs stopped after ${plural(last.done, "label")}: ${last.error}`) : null,
    table,
    ran.length ? h("p", {}, `${decisions.accept} accepted · ${decisions.correct} corrected · ${decisions.reject} rejected · ${decisions.pending} pending${left ? ` · ${left} not run` : ""}. `
      + `The runs took ${ran.reduce((sum, row) => sum + seconds(row.systems.agent), 0).toFixed(0)} s and cost about $${ran.reduce((sum, row) => sum + (costOf(row.systems.agent.usage) || 0), 0).toFixed(2)}.`) : null,
    h("p", { class: "footnote" }, "Each row is a run the agent made on your SAP in this session, and code checked every quotation against the page it cites. "
      + "The agent's proposal, evidence, and conflict check describe its original run. A final assessment appears only after you accept or correct it; a correction's evidence is shown with that final assessment. "
      + "An uploaded SAP has no reference answers, so nothing here is scored: the agent's status is a proposal for a person to check. "
      + "The agent has not been evaluated on uploaded SAPs. These results stay on this page until it is reloaded, so export the matrix to keep them."),
    h("p", { class: "footnote" }, "The project's development results are shown here when a trial of this copy is selected in the Workbench."),
  ].filter(Boolean));  // replaceChildren would write an absent part as the word "null"
}

// ---- your own SAP ---------------------------------------------------------------------------------

function labelRow(kind, text) {
  const row = h("div", { class: "label-row" },
    h("select", { "aria-label": "Kind of label" }, KINDS.map(value => h("option", { value, selected: value === kind }, words(value)))),
    h("input", { type: "text", placeholder: "The label as the shell shows it", value: text || "", "aria-label": "Label" }),
    h("button", { type: "button", class: "btn", onclick: () => row.remove() }, "Remove"));
  return row;
}

// One output of the shell as the visitor checks it: its type and title, the context the agent is given with every
// label of the output (population, visit, endpoint, treatment groups), and the labels on it. Nothing that was read
// from the file is kept out of sight: what the agent will be told is what these fields say when the trial is made.
function outputBlock(output) {
  const field = (name, label, control) => h("div", {}, h("label", {}, label), control);
  const labels = h("div", { class: "output-labels" }, (output.labels || []).map(item => labelRow(item.kind, item.label)));
  const block = h("fieldset", { class: "output-block" },
    h("legend", {}, output.number ? `${words(output.type)} ${output.number}` : "Output"),
    h("div", { class: "form-row pair" },
      field("type", "The output is a", h("select", { class: "output-type" }, ["table", "figure", "listing"].map(value =>
        h("option", { value, selected: value === output.type }, value[0].toUpperCase() + value.slice(1))))),
      field("title", "Its title", h("input", { type: "text", class: "output-title", value: output.title || "", placeholder: "Change from Baseline in Pain Score at Week 12" }))),
    h("div", { class: "form-row pair" },
      field("population", "Population shown on it (optional)", h("input", { type: "text", class: "output-population", value: output.population || "", placeholder: "Full Analysis Set" })),
      field("visit", "Visit (optional)", h("input", { type: "text", class: "output-visit", value: output.visit || "", placeholder: "Week 12" }))),
    h("div", { class: "form-row pair" },
      field("endpoint", "Endpoint or parameter (optional)", h("input", { type: "text", class: "output-endpoint", value: output.endpoint || "", placeholder: "Pain score" })),
      field("groups", "Treatment groups (optional)", h("input", { type: "text", class: "output-groups",
        value: (output.treatment_groups || []).join("; "), placeholder: "Low dose; High dose; Placebo" }))),
    h("p", { class: "hint output-context-note" }, "The agent is told the population, visit, endpoint, and treatment groups with every label of this output. Correct them, or leave a field empty. Put a semicolon between treatment groups."),
    h("div", { class: "form-row" }, h("label", {}, "Labels to check: rows, columns, axes, footnotes"), labels,
      h("div", { class: "actions" },
        h("button", { type: "button", class: "btn", onclick: () => labels.append(labelRow(block.querySelector(".output-type").value === "listing" ? "listing_column" : "table_row")) }, "Add a label"),
        h("button", { type: "button", class: "btn", onclick: () => block.remove() }, "Remove this output"))));
  if (output.page) block.querySelector("legend").append(` · Page ${output.page}`);
  if (output.suggestions?.length) {
    const review = h("div", { class: "hint" }, "Image suggestions without a text match. Check each against the figure before adding it.");
    for (const item of output.suggestions) {
      const add = h("button", { type: "button", class: "btn", onclick: () => {
        labels.append(labelRow(item.kind, item.label));
        add.remove();
      } }, `Add ${words(item.kind)} “${item.label}”`);
      review.append(add);
    }
    block.append(review);
  }
  return block;
}

// The SAP that was read, held while its labels are being checked. The trial is made only when they are confirmed.
let pendingUpload = null;

function uploadStep(checking) {
  $("#upload-files").hidden = checking;
  $("#upload-check").hidden = !checking;
  $("#upload-typed").hidden = checking;
  $("#upload-back").hidden = !checking;
  $("#upload-go").textContent = checking ? "Use these labels" : "Read the files";
  $("#upload-file").required = !checking;
}

function openUpload() {
  $("#upload-error").hidden = true;
  pendingUpload = null;
  uploadStep(false);
  $("#upload").showModal();
}

const pageRange = prefix => ["first", "last"].map(name => $(`#${prefix}${name}`).value ? `&${name}=${encodeURIComponent($(`#${prefix}${name}`).value)}` : "").join("");

async function sameDocument(left, right) {
  if (left === right) return true;
  if (left.size !== right.size) return false;
  const a = new Uint8Array(await left.arrayBuffer()), b = new Uint8Array(await right.arrayBuffer());
  return a.every((byte, index) => byte === b[index]);
}

// Step one: the server reads the SAP, then the shell. With `typed`, only the SAP is read and the labels are written by hand.
async function readUpload(typed) {
  const error = $("#upload-error"), go = $("#upload-go");
  const fail = message => { error.textContent = message; error.hidden = false; };
  error.hidden = true;
  const file = $("#upload-file").files[0], shellFile = $("#upload-shell-file").files[0] || file;
  const limit = state.overview.live.upload_bytes || 4400000;
  if (!file) return fail("Choose the SAP file.");
  for (const chosen of [file, shellFile]) {
    if (chosen.size > limit) return fail(`${chosen.name} is larger than ${(limit / 1e6).toFixed(1)} MB. Save the pages you need alone as a PDF, or upload the text.`);
  }
  if (!typed && shellFile === file && !$("#upload-shell-first").value) return fail("Choose the shell file, or give the first and last page of the shells in the SAP file.");
  go.disabled = $("#upload-typed").disabled = true;
  try {
    go.textContent = "Reading the SAP...";
    const sapRange = pageRange("upload-"), shellRange = pageRange("upload-shell-");
    let combined = "";
    if ((!typed || shellRange) && await sameDocument(file, shellFile)) {
      if (![sapRange, shellRange].every(range => range.includes("&first=") && range.includes("&last="))) {
        return fail("For a combined file, enter the first and last pages of both the SAP and the shells.");
      }
      combined = shellRange.replaceAll("&", "&shell_");
    }
    const answer = await (await hostedFetch("read" + sapRange + combined, "application/octet-stream", file)).json();
    let found = { outputs: [{ type: "table", labels: [{ kind: "table_row", label: "" }, { kind: "footnote", label: "" }] }], dropped: [], unread_pages: [], typed: true };
    if (!typed) {
      go.textContent = "Reading the shell...";
      found = await (await hostedFetch("shell" + shellRange, "application/octet-stream", shellFile)).json();
    }
    const duplicate = Object.keys(found.digests || {}).find(key => answer.digests?.[key]);
    if (duplicate) return fail(`SAP page ${answer.digests[duplicate]} matches shell page ${found.digests[duplicate]}. Exclude the shell pages from the SAP range.`);
    pendingUpload = { answer, name: file.name };
    const count = found.outputs.reduce((sum, output) => sum + output.labels.length, 0), plural = (number, word) => `${number} ${word}${number === 1 ? "" : "s"}`;
    $("#upload-read").textContent = found.typed
      ? `${plural(answer.sap.pages.length, "SAP page")} read. Write the title and the labels of each output to check.`
      : `${plural(answer.sap.pages.length, "SAP page")} and ${plural(found.pages, "shell page")} read. The model listed ${plural(found.outputs.length, "output")} and ${plural(count, "label")}`
        + ` in ${found.run.seconds.toFixed(0)} s for about $${found.run.estimated_usd.toFixed(2)}. Check them against your shell, and remove or correct what is wrong. No one has measured how well this reading works.`
        + (found.dropped.length ? ` Could not verify on the selected output: ${found.dropped.map(item =>
          `"${item.label}"` + (["endpoint", "visit", "treatment_group", "number"].includes(item.kind) ? ` (${words(item.kind)})` : "")).join(", ")}.` : "")
        + ((found.uncertain || []).length ? ` Confirm against the original: ${found.uncertain.map(item =>
          `"${item.label}" (${item.why === "ocr" ? "in the OCR text only" : "its words are near each other, not together"})`).join(", ")}.` : "")
        + (found.unread_pages.length ? ` ${plural(found.unread_pages.length, "shell page")} had no text layer and could not be read.` : "");
    if (answer.ocr_pages?.length) $("#upload-read").textContent += ` Check OCR on SAP pages ${answer.ocr_pages.join(", ")}.`;
    if (answer.unread_pages.length) $("#upload-read").textContent += ` Missing SAP pages ${answer.unread_pages.join(", ")}. Evidence may be incomplete, and "Not found in the SAP" will not show that a label is absent.`;
    if (found.visual_pages?.length) $("#upload-read").textContent += ` Check the images on shell pages ${found.visual_pages.join(", ")} against the original.`;
    $("#upload-outputs").replaceChildren(...found.outputs.map(outputBlock));
    uploadStep(true);
  } catch (problem) {
    fail(problem.message || "The upload failed.");
  } finally {
    go.disabled = $("#upload-typed").disabled = false;
    if ($("#upload-check").hidden) go.textContent = "Read the files";
  }
}

// Step two: the checked labels become a trial of this page.
async function finishUpload() {
  const error = $("#upload-error");
  const fail = message => { error.textContent = message; error.hidden = false; };
  error.hidden = true;
  const { answer, name } = pendingUpload, family = "UPLOAD-" + (Object.keys(uploads).length + 1);
  const shells = {}, rows = [];
  $$("#upload-outputs .output-block").forEach((block, at) => {
    const value = selector => block.querySelector(selector).value.trim();
    const type = value(".output-type"), title = value(".output-title"), population = value(".output-population"), visit = value(".output-visit");
    const endpoint = value(".output-endpoint"), groups = [...new Set(value(".output-groups").split(";").map(group => group.trim()).filter(Boolean))];
    const written = [...(title ? [["title", title]] : []), ...(population ? [["population_label", population]] : []),
      ...[...block.querySelectorAll(".label-row")].map(row => [row.querySelector("select").value, row.querySelector("input").value.trim()]).filter(item => item[1])];
    if (!written.length) return;
    const shell = `${family}-${type.toUpperCase()}-${at + 1}`;
    shells[shell] = { type, label: title || `Your ${type}`, authenticity: "authentic", has_image: false };
    const context = { population: population || null, endpoint: endpoint || null, visit: visit || null,
      treatment_groups: groups, surrounding_labels: title ? [title] : [] };
    written.forEach(([kind, label], index) => rows.push({ component: { record_type: "component", component_id: `${shell}:label-${index + 1}`,
      family_id: family, shell_id: shell, shell_version: "as uploaded by the visitor", locator: `Label ${index + 1} of the uploaded shell`,
      kind, label, context }, systems: {}, review: null, reviewer_passages: [] }));
  });
  if (!rows.length) return fail("Write the title or at least one label to check.");
  if (rows.length > 200) return fail(`That is ${rows.length} labels. Remove some: one upload takes up to 200.`);
  uploads[family] = { sap: answer.sap, passages: answer.passages, name,
    trial: { family_id: family, uploaded: true, rows, shells,
      sap_pages: answer.sap.pages.map(page => ({ page: page[0], pdf_page: page[1], method: page[3] })),
      conventions: answer.conventions, summary: null, page_images: false } };
  const label = `Your SAP: ${name}`;
  state.overview.trials.push({ family_id: family, name: label, components: rows.length });
  $("#trial").append(h("option", { value: family }, `${label} · ${rows.length} labels`));
  $("#upload").close();
  pendingUpload = null;
  await loadTrial(family);
  toast(`${answer.sap.pages.length} SAP pages read (${answer.characters.toLocaleString()} characters)`
    + (answer.unread_pages.length ? `. ${answer.unread_pages.length} page${answer.unread_pages.length === 1 ? " has" : "s have"} no text layer and ${answer.unread_pages.length === 1 ? "was" : "were"} left out` : "") + ".");
}

function addUpload(event) {
  event.preventDefault();
  return pendingUpload ? finishUpload().catch(error => toast(error.message)) : readUpload(false);
}

// ---- compare --------------------------------------------------------------------------------------

function systemColumn(name, system) {
  if (!system) return h("div", { class: "col" }, h("h4", {}, SYSTEM[name]), h("p", { class: "small" }, "No saved run for this component."));
  const assessment = system.assessment, checks = system.checks;
  const texts = new Map(system.candidates.map(passage => [passage.passage_id, passage.text]));
  return h("div", { class: "col" }, h("h4", {}, SYSTEM[name]), badge(assessment.status),
    checks ? h("p", { class: "small" }, `Claim ${words(checks.claim_finding)}. Applies to: ${words(checks.applies_to_finding)}.`) : null,
    h("p", { class: "small" }, assessment.rationale.length > 260 ? assessment.rationale.slice(0, 260) + "..." : assessment.rationale),
    assessment.evidence.length ? h("ul", {}, assessment.evidence.map(item => {
      const verified = wholeWords(squash(item.quote), texts.get(item.passage_id) || "");
      return h("li", {}, h("a", { href: "#", onclick: event => { event.preventDefault(); showEvidence(item); } }, `p. ${item.page}`),
        ` "${item.quote.length > 90 ? item.quote.slice(0, 90) + "..." : item.quote}"`, verified ? "" : h("span", { class: "flag" }, " not verified"));
    })) : h("p", { class: "small" }, "No citation."));
}

async function renderCompare() {
  const row = current(), box = $("#tab-compare"), id = state.selected;
  const keyword = h("div", { class: "col" }, h("h4", {}, SYSTEM.keyword_search), h("p", { class: "small" }, "Loading..."));
  const twoPass = row.systems.llm_two_pass ? [systemColumn("llm_two_pass", row.systems.llm_two_pass)] : [];
  box.replaceChildren(h("div", { class: "compare" + (twoPass.length ? " four" : "") }, keyword, systemColumn("llm_baseline", row.systems.llm_baseline), ...twoPass, systemColumn("agent", row.systems.agent)),
    h("p", { class: "footnote" }, "Keyword search only ranks passages. The general-purpose LLM reads the whole SAP once, with no tools and no check of its quotations. The agent reads the whole SAP, can search, has every quotation located on its page by code, and runs the conflict check." + (twoPass.length ? " The two-pass LLM is the general-purpose LLM followed by the same conflict check, with no search and no second attempt." : "")));
  if (state.tab !== "compare") return;
  try {
    const key = `${state.family}:${id}`;
    if (!state.keyword[key]) state.keyword[key] = (await api(`/api/keyword?family=${encodeURIComponent(state.family)}&component=${encodeURIComponent(id)}`)).passages;
    if (state.selected !== id) return;
    keyword.replaceChildren(h("h4", {}, SYSTEM.keyword_search), h("p", { class: "small" }, "Top 10 passages by BM25. No judgment."),
      h("ul", {}, state.keyword[key].map(passage => h("li", {},
        h("a", { href: "#", onclick: event => { event.preventDefault(); showPage(passage.page, null); } }, `p. ${passage.page}`), ` ${passage.section || "section not identified"}`))));
  } catch (error) { keyword.replaceChildren(h("h4", {}, SYSTEM.keyword_search), h("p", { class: "small" }, error.message)); }
}

// ---- right pane -----------------------------------------------------------------------------------

function renderSourceTabs() {
  $$(".source-tabs button").forEach(button => button.classList.toggle("on", button.dataset.source === state.source));
  $$(".source-view").forEach(view => view.classList.toggle("on", view.id === "source-" + state.source));
}

function showPage(page, quote) {
  const total = state.trial.sap_pages.length;
  state.page = Math.max(1, Math.min(total, Math.round(page) || 1));
  state.quote = quote;
  $("#page-number").value = state.page;
  const info = state.trial.sap_pages[state.page - 1];
  const pageNote = $("#page-note");
  pageNote.textContent = pageNote.dataset.none || (info && info.method === "ocr" ? "Scanned page. Text was recognized." : "");
  const image = $("#page-image");
  if (image.hidden) { drawMarks([]); return; }
  const url = sapImage(state.family, state.page);
  if (image.getAttribute("src") !== url) { drawMarks([]); image.src = url; }
  if (quote) locate(state.page, quote); else drawMarks([]);
  $$(".evidence li").forEach(node => node.classList.remove("on"));
}

async function locate(page, quote) {
  try {
    const found = await api(`/api/locate?family=${encodeURIComponent(state.family)}&page=${page}&quote=${encodeURIComponent(quote)}`);
    if (state.page !== page || state.quote !== quote) return;
    drawMarks(found.boxes);
    if (found.boxes.length) {
      const scroll = $("#source-page .sheet-scroll"), sheet = $("#sheet");
      scroll.scrollTop = Math.max(0, found.boxes[0][1] * sheet.clientHeight - scroll.clientHeight / 3);
    }
  } catch (error) { drawMarks([]); }
}

function drawMarks(boxes) {
  $("#marks").replaceChildren(...boxes.map(([x0, top, x1, bottom]) => h("i", {
    style: `left:${(x0 * 100).toFixed(3)}%;top:${(top * 100).toFixed(3)}%;width:${((x1 - x0) * 100).toFixed(3)}%;height:${((bottom - top) * 100).toFixed(3)}%`,
  })));
}

function showEvidence(item) {
  if (state.trial.page_images !== false) state.source = "page";  // with no page images, stay on the SAP text
  renderSourceTabs();
  showPage(item.page, item.quote);
  renderFinding();
}

function markQuotes(text, quotes) {
  const parts = [];
  let rest = text;
  for (const quote of quotes.map(squash).filter(Boolean).sort((a, b) => text.indexOf(a) - text.indexOf(b))) {
    const at = rest.indexOf(quote);
    if (at === -1) continue;
    parts.push(rest.slice(0, at), h("mark", {}, quote));
    rest = rest.slice(at + quote.length);
  }
  parts.push(rest);
  return parts;
}

function renderPassages() {
  const row = current(), box = $("#passages");
  if (!row) { box.replaceChildren(); return; }
  const assessment = state.correcting ? { evidence: state.correcting.evidence } : standing(row) || { evidence: [] };
  const cited = new Map();
  for (const item of assessment.evidence) cited.set(item.passage_id, [...(cited.get(item.passage_id) || []), item.quote]);
  const found = new Set(state.found.map(passage => passage.passage_id));
  const list = passagesFor(row);
  box.replaceChildren(...list.map(passage => h("div", { class: "passage" },
    h("div", { class: "ref" }, h("span", {}, `${found.has(passage.passage_id) ? "Search result · " : ""}SAP p. ${passage.page} · ${passage.section || "section not identified"}${passage.extraction === "ocr" ? " · scanned" : ""}`),
      h("button", { onclick: () => { state.source = "page"; renderSourceTabs(); showPage(passage.page, null); } }, "View page")),
    h("p", { "data-id": passage.passage_id }, markQuotes(passage.text, cited.get(passage.passage_id) || [])),
    state.correcting ? h("div", { class: "cite" }, h("button", { class: "btn", onclick: () => citeSelection(passage) }, "Cite selection")) : null)));
  if (!list.length) box.append(h("p", { class: "empty" }, "No passages yet. Search the SAP above."));
}

function citeSelection(passage) {
  const quote = squash(window.getSelection().toString());
  if (!wholeWords(quote, passage.text)) { toast("Select whole words inside this passage: at least two words, or one word of five letters."); return; }
  if (state.correcting.evidence.some(item => item.passage_id === passage.passage_id && item.quote === quote)) return;
  state.correcting.evidence.push({ passage_id: passage.passage_id, page: passage.page, section: passage.section, quote, extraction: passage.extraction });
  renderFinding();
  renderPassages();
}

function renderShellImage() {
  const row = current(), image = $("#shell-image"), note = $("#shell-note");
  const shell = row && state.trial.shells[row.component.shell_id];
  const has = !!(shell && shell.has_image);
  image.parentElement.parentElement.hidden = !has;
  note.hidden = has;
  if (has) {
    const url = shellImage(state.family, row.component.shell_id);
    if (image.getAttribute("src") !== url) image.src = url;
  }
}

// ---- results and method ---------------------------------------------------------------------------

const share = (value, total) => total ? `${Math.round(100 * value / total)}%` : "";
const runsText = values => values && values.length > 1 ? ` (runs: ${values.join(", ")})` : "";

function rate(cell) {
  if (!cell) return h("td", {}, h("span", { class: "of" }, "no judgment"));
  const mean = cell.mean, shown = Number.isInteger(mean) ? mean : mean.toFixed(1);
  return h("td", { title: cell.runs ? `Runs: ${cell.runs.join(", ")}` : "" },
    h("div", { class: "barcell" }, h("span", {}, `${shown} `, h("span", { class: "of" }, `/ ${cell.total}`)),
      h("span", { class: "track" }, h("i", { style: `width:${Math.min(100, 100 * mean / cell.total)}%` }))));
}

// What the project's records say about who checked the reference answers. It comes from the source manifest.
function referencesNote() {
  const all = state.overview.references || {}, own = all.development, held = all.test;
  if (!own || !own.trials) return "";
  const who = own.reviewers === 1 ? "One person" : "A reviewer";
  const first = own.signed_off === own.trials
    ? `${who} then reviewed the development references against the plans and signed them off${own.signed_off_on ? " on " + dateText(own.signed_off_on) : ""}.`
    : own.signed_off ? `A person has signed off the references of ${own.signed_off} of the ${own.trials} development trials.`
    : "A person has not signed them off yet.";
  return first + (own.signed_off && held && held.trials && held.signed_off < held.trials ? " The held-out references are not signed off yet." : "");
}

// The final test on the trials kept back from development, once it has been run: counts only, from the runner's report.
function finalTestStory(test, results) {
  const order = ["agent", "llm_two_pass", "llm_baseline"], shown = order.map(key => test.systems.find(item => item.key === key)).filter(Boolean);
  if (!shown.length) return [];
  const right = shown.map(item => item.status_correct), spread = Math.max(...right) - Math.min(...right);
  const of = key => shown.find(item => item.key === key), two = of("llm_two_pass"), one = of("llm_baseline");
  const mean = key => { const found = results && results.headline.find(item => item.key === key && item.status); return found ? found.status.mean : null; };
  const before = mean("llm_two_pass") !== null && mean("llm_baseline") !== null ? Math.round(mean("llm_two_pass") - mean("llm_baseline")) : null;
  const group = name => shown.map(item => (item.groups[name] || [])[0]).join(", "), size = name => ((shown[0].groups[name] || [])[1]);
  const finding = `The three systems are within ${spread} component${spread === 1 ? "" : "s"} of each other.`
    + (two && one && before !== null ? ` On development the second call added about ${before} correct statuses. Here it adds ${two.status_correct - one.status_correct}.` : "");
  return [
    h("h2", {}, "Held-out test"),
    h("p", {}, `${test.components} components from ${test.trials} trials that were kept back from development. Each system was run once, with the systems frozen, on ${dateText(test.run_on)}.`),
    h("table", { class: "table story final" },
      h("thead", {}, h("tr", {}, h("th", {}, "System"), h("th", {}, `Support statuses correct, of ${test.components}`), h("th", {}, "Reference passages found"), h("th", {}, "Quotations verified on the cited page"))),
      h("tbody", {}, shown.map(item => h("tr", {}, h("td", {}, SYSTEM[item.key]), h("td", {}, item.status_correct),
        h("td", {}, `${item.anchors_found} of ${item.anchors}`), h("td", {}, item.quotations === null || item.quotations === undefined ? "" : `${item.quotations_verified} of ${item.quotations}`))))),
    h("p", {}, finding),
    h("p", { class: "footnote" }, (size("seen") ? `Development saw the answers to ${size("seen")} of these components before the systems were frozen. On those the systems have ${group("seen")} of ${size("seen")}, and on the other ${size("not_seen")} they have ${group("not_seen")}. ` : "")
      + (size("trial_with_none_seen") ? `On the one trial where no answer was seen they have ${group("trial_with_none_seen")} of ${size("trial_with_none_seen")}. ` : "")
      + "The order in each list is agent, two-pass LLM, one-pass LLM. Most of the other 64 components share trials with exposed answers, so the 64 are not an independent test set. "
      + "One run of each system gives no run-to-run range. The session that developed the systems also ran this test, on frozen code. "
      + "Human reviewer-time measurement and citation adjudication are deferred. Verified quotations establish that the words exist on the cited page; contextual correctness has not been measured by adjudication."),
  ];
}

// The same short account wherever results are shown: how many statuses each system gets right, what that supports, and its limits.
function resultsStory(results) {
  const system = key => results.headline.find(item => item.key === key && item.status);
  const agent = system("agent"), two = system("llm_two_pass"), one = system("llm_baseline"), shown = [agent, two, one].filter(Boolean);
  const mean = cell => Number.isInteger(cell.mean) ? `${cell.mean}` : cell.mean.toFixed(1);
  const total = shown.length ? shown[0].status.total : results.components;
  const finding = [];
  if (two && one) finding.push(`A second model call, which checks each answer for a conflict with the plan, ${two.status.mean > one.status.mean ? "helps" : "does not help here"}: `
    + `the two-pass LLM averages ${mean(two.status)} correct statuses of ${total}, and the one-pass LLM ${mean(one.status)}.`);
  if (agent && two) finding.push(agent.status.mean > two.status.mean ? `The agent averages ${mean(agent.status)}, ahead of the two-pass LLM.`
    : `The agent does not outperform the two-pass LLM on average: ${mean(agent.status)} against ${mean(two.status)}.`);
  const needs = item => { const found = item && ((results.by_reference_status || {}).systems || []).find(other => other.label === item.label); return found && found.cells.needs_review; };
  const gain = needs(two) && needs(one) && needs(two).mean > needs(one).mean
    ? `The gain is in the components whose reference answer is "needs review": ${mean(needs(two))} of ${needs(two).total} with the second call, ${mean(needs(one))} of ${needs(one).total} without it.` : null;
  const tests = (results.comparisons || []).map(item => item.sign_test_p).filter(value => typeof value === "number");
  return [
    h("h1", {}, state.overview.final_test ? "Results" : "Development results"),
    state.overview.final_test ? h("h2", {}, "Development results") : null,
    h("p", { class: "lede" }, finding.join(" ")),
    h("table", { class: "table story" },
      h("thead", {}, h("tr", {}, h("th", {}, "System"), h("th", {}, `Support statuses correct, of ${total}, in each run`), h("th", {}, "Mean"))),
      h("tbody", {}, shown.map(item => h("tr", {}, h("td", {}, systemName(item.label)), h("td", {}, item.status.runs.join(", ")), h("td", {}, mean(item.status)))))),
    gain ? h("p", {}, gain) : null,
    h("p", { class: "footnote" }, `These are development results. The systems were tuned on these same ${results.components} components from ${results.trials} trials, and ${state.overview.final_test ? "the held-out test is below" : "the held-out trials have not been run"}.`
      + (tests.length && Math.min(...tests) > 0.05 ? ` No difference between the systems is statistically significant (sign test, smallest p ${Math.min(...tests).toFixed(2)}).` : "")
      + ` The reference answers were written and cross-checked by AI. ${referencesNote()}`),
    ...(state.overview.final_test ? finalTestStory(state.overview.final_test, results) : []),
  ].filter(Boolean);
}

function renderResults() {
  const box = $("#results-body"), uploaded = !!(state.trial && state.trial.uploaded), results = state.overview.results;
  state.resultsFor = state.family;
  // A hosted copy with no results of its own has nothing to show here until a visitor's SAP is open.
  $('.views button[data-view="results"]').hidden = STATIC && !results && !uploaded;
  if (uploaded) return renderUploadResults(box);
  if (!results) {
    box.replaceChildren(h("h1", {}, "Development results"), h("p", {}, STATIC
      ? "The results are not part of this hosted copy."
      : "No results file was found. Run benchmark/development_report.py to write results/development-latest.json."));
    return;
  }
  if (results.scope === "summary") {
    box.replaceChildren(...resultsStory(results), h("p", { class: "footnote" },
      "This hosted copy holds no development trial, so only the pooled scores are shown. The results by trial and by component are in the local demo."));
    return;
  }
  const head = h("thead", {}, h("tr", {}, h("th", {}, "System"), h("th", {}, "Support statuses correct"), h("th", {}, "Reference passages found"),
    h("th", {}, "Components with all required evidence"), h("th", {}, "Quotations not verified")));
  const headline = h("table", { class: "table" }, head, h("tbody", {}, results.headline.map(system => h("tr", { class: system.key === "agent" ? "lead" : "" },
    h("td", {}, systemName(system.label), system.runs > 1 ? h("span", { class: "of" }, ` · mean of ${system.runs} runs`) : ""),
    rate(system.status), rate(system.anchors), rate(system.complete),
    h("td", {}, system.unverified ? (Number.isInteger(system.unverified.mean) ? system.unverified.mean : system.unverified.mean.toFixed(1)) : h("span", { class: "of" }, "none cited"))))));
  const statuses = results.by_reference_status.statuses;
  const byStatus = h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "Reference answer"), h("th", {}, "Components"), results.by_reference_status.systems.map(system => h("th", {}, systemName(system.label))))),
    h("tbody", {}, statuses.map(status => h("tr", {}, h("td", {}, STATUS[status.key]), h("td", {}, status.components),
      results.by_reference_status.systems.map(system => rate(system.cells[status.key]))))));
  const types = results.by_output_type;
  const byType = types && h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "Output type"), h("th", {}, "Components"),
      types.systems.map(system => [h("th", {}, `${systemName(system.label)}: status`), h("th", {}, `${systemName(system.label)}: passages`)]))),
    h("tbody", {}, types.types.map(kind => h("tr", {}, h("td", {}, kind.key[0].toUpperCase() + kind.key.slice(1) + "s"), h("td", {}, kind.components),
      types.systems.map(system => [rate(system.status[kind.key]), rate(system.anchors[kind.key])])))));
  const byTrial = h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "Trial"), h("th", {}, "Components"), results.by_trial.systems.map(system => h("th", {}, systemName(system.label))))),
    h("tbody", {}, results.by_trial.trials.map(trial => h("tr", {}, h("td", {}, trial.label), h("td", {}, trial.components),
      results.by_trial.systems.map(system => rate(system.cells[trial.key]))))));
  const ladder = h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "Configuration"), h("th", {}, "Support statuses correct"), h("th", {}, "Reference passages found"), h("th", {}, "What it shows"))),
    h("tbody", {}, results.ablations.map(item => h("tr", {}, h("td", {}, item.label.replace("General-purpose LLM", "One-pass LLM")), rate(item.status), rate(item.anchors), h("td", { style: "text-align:left" }, item.note)))));
  const history = h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "Step"), h("th", {}, "One-pass LLM"), h("th", {}, "Agent"), h("th", {}, "What changed"))),
    h("tbody", {}, results.history.map(item => h("tr", {}, h("td", {}, item.label), h("td", {}, item.llm_baseline), h("td", {}, item.agent), h("td", { style: "text-align:left" }, item.note)))));
  const failures = h("table", { class: "table left" },
    h("thead", {}, h("tr", {}, h("th", {}, "Component"), h("th", {}, "Trial"), h("th", {}, "Reference answer"), h("th", {}, "Agent answered"))),
    h("tbody", {}, results.failures.map(item => h("tr", {}, h("td", {}, h("b", {}, item.label), h("div", { class: "of" }, words(item.kind))),
      h("td", {}, item.trial), h("td", {}, badge(item.reference_status)), h("td", {}, item.agent.map((status, index) => [index ? " " : "", badge(status)]))))));
  const span = (low, high) => low === high ? `${low}` : `${low} to ${high}`, signed = value => (value > 0 ? "+" : "") + value;
  const ranges = Object.fromEntries(results.headline.filter(system => system.status_range).map(system => [system.label, system.status_range]));
  const trust = results.comparisons && results.comparisons.length ? h("table", { class: "table left" },
    h("thead", {}, h("tr", {}, h("th", {}, "Comparison"), h("th", {}, "Statuses correct, range over runs"), h("th", {}, "Difference, each run against each run"),
      h("th", {}, "Only the first gets right"), h("th", {}, "Only the second gets right"), h("th", {}, "Sign test p"), h("th", {}, "Mean difference by trial"))),
    h("tbody", {}, results.comparisons.map(item => h("tr", {}, h("td", {}, `${systemName(item.first)} against ${systemName(item.second)}`),
      h("td", {}, `${span(...ranges[item.first])} against ${span(...ranges[item.second])}`),
      h("td", {}, `${signed(item.difference_min)} to ${signed(item.difference_max)}, mean ${signed(item.difference_mean)}`,
        h("div", { class: "of" }, `first ahead in ${item.run_pairs_where_first_leads} of ${item.run_pairs} run pairs`)),
      h("td", {}, item.only_first_right.length), h("td", {}, item.only_second_right.length), h("td", {}, item.sign_test_p.toFixed(2)),
      h("td", {}, Object.entries(item.by_trial || {}).map(([family, value]) => `${(results.trial_labels || {})[family] || family} ${signed(value)}`).join(", ")))))) : null;
  const measured = results.headline.filter(system => system.quoted);
  const evidence = measured.length ? h("table", { class: "table" },
    h("thead", {}, h("tr", {}, h("th", {}, "System"), h("th", {}, "Reference passages found"), h("th", {}, "Reference passages a quotation overlaps"),
      h("th", {}, "All required evidence, quotation level"), h("th", {}, "Quotations verified on the cited page"), h("th", {}, "Verified quotations that overlap no reference passage"))),
    h("tbody", {}, measured.map(system => h("tr", { class: system.key === "agent" ? "lead" : "" }, h("td", {}, systemName(system.label)),
      rate(system.anchors), rate(system.quoted), rate(system.complete_quoted), h("td", {}, system.verified.runs.join(", ")),
      h("td", { title: `Runs: ${system.unaccounted.runs.join(", ")}` }, Number.isInteger(system.unaccounted.mean) ? system.unaccounted.mean : system.unaccounted.mean.toFixed(1)))))) : null;
  box.replaceChildren(
    ...resultsStory(results),
    h("p", { class: "footnote" }, `Generated ${results.generated_on}.`),
    h("h2", {}, "The systems, every measure"), headline, h("p", { class: "footnote" }, results.notes.headline),
    ...(trust ? [h("h2", {}, "How far the comparison can be trusted"), trust,
      h("p", { class: "footnote" }, "A component counts for a system when most of its runs get the status right. No confidence interval is given: repeated runs of one component are not independent, and components of one trial share a SAP. " + (results.notes.uncertainty || ""))] : []),
    ...(evidence ? [h("h2", {}, "Evidence, three measures kept apart"), evidence,
      h("p", { class: "footnote" }, "Found: the cited passage, on the reference page, contains the reference anchor. Overlaps: the quotation itself touches the anchor. Verified: the quotation is whole words of the page it cites. None of these says whether the quoted words carry the claim. A person has to judge the quotations that overlap no reference passage. " + (results.notes.evidence || ""))] : []),
    h("h2", {}, "Status correct, by reference answer"), byStatus, h("p", { class: "footnote" }, results.notes.by_reference_status),
    h("h2", {}, "Status correct, by trial"), byTrial, h("p", { class: "footnote" }, results.notes.by_trial),
    ...(byType ? [h("h2", {}, "By output type"), byType, h("p", { class: "footnote" }, results.notes.by_output_type || "")] : []),
    h("h2", {}, "What each part of the agent contributes"), ladder, h("p", { class: "footnote" }, results.notes.ablations),
    h("h2", {}, "How the numbers moved"), history, h("p", { class: "footnote" }, results.notes.history),
    h("h2", {}, `Components the agent still gets wrong (${results.failures.length})`), failures, h("p", { class: "footnote" }, results.notes.failures));
}

function renderMethod() {
  const hybrid = state.overview.live.hybrid;
  const flow = `<svg viewBox="0 0 940 250" role="img" aria-label="The agent's steps">
  <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#6d7987"/></marker></defs>
  <g font-family="-apple-system, Segoe UI, Arial, sans-serif" font-size="13" fill="#1b2430">
    <g fill="#fff" stroke="#17365d" stroke-width="1.2">
      <rect x="10" y="30" width="160" height="62" rx="4"/><rect x="200" y="30" width="160" height="62" rx="4"/>
      <rect x="390" y="30" width="160" height="62" rx="4"/><rect x="580" y="30" width="160" height="62" rx="4"/>
      <rect x="770" y="30" width="160" height="62" rx="4"/>
    </g>
    <g fill="#e9eff7" stroke="#d7dce3"><rect x="200" y="150" width="160" height="62" rx="4"/><rect x="390" y="150" width="160" height="62" rx="4"/><rect x="580" y="150" width="160" height="62" rx="4"/></g>
    <g text-anchor="middle">
      <text x="90" y="56" font-weight="600">Shell component</text><text x="90" y="76" fill="#485564" font-size="12">label and context</text>
      <text x="280" y="56" font-weight="600">${hybrid ? "Rank passages" : "Read the SAP"}</text><text x="280" y="76" fill="#485564" font-size="12">${hybrid ? "BM25, BGE and Haiku" : "whole plan, cached"}</text>
      <text x="470" y="56" font-weight="600">Two findings</text><text x="470" y="76" fill="#485564" font-size="12">claim, and its subject</text>
      <text x="660" y="56" font-weight="600">${hybrid ? "Assessment" : "Conflict check"}</text><text x="660" y="76" fill="#485564" font-size="12">${hybrid ? "status and rationale" : "does the SAP differ?"}</text>
      <text x="850" y="56" font-weight="600">Reviewer</text><text x="850" y="76" fill="#485564" font-size="12">accept, correct, reject</text>
      <text x="280" y="176" font-weight="600">Keyword search</text><text x="280" y="196" fill="#485564" font-size="12">up to 6 lookups</text>
      <text x="470" y="176" font-weight="600">Code checks quotes</text><text x="470" y="196" fill="#485564" font-size="12">exact words on the page</text>
      <text x="660" y="176" font-weight="600">Code derives status</text><text x="660" y="196" fill="#485564" font-size="12">from the two findings</text>
    </g>
    <g stroke="#6d7987" stroke-width="1.2" fill="none" marker-end="url(#arrow)">
      <path d="M170,61 H198"/><path d="M360,61 H388"/><path d="M550,61 H578"/><path d="M740,61 H768"/>
      <path d="M267,92 V148"/><path d="M293,150 V94"/><path d="M457,92 V148"/><path d="M483,150 V94"/><path d="M660,150 V94"/>
    </g>
    <text x="470" y="238" text-anchor="middle" fill="#6d7987" font-size="12">After two rejected answers the component goes to the reviewer as needs review.</text>
  </g></svg>`;
  $("#method-body").replaceChildren(
    h("h1", {}, "How the agent works"),
    h("p", { class: "lede" }, "For each label on a reporting shell, the agent finds the passages of the statistical analysis plan that support it, says how far they go, and hands a person the evidence to check."),
    h("div", { class: "flow", html: flow }),
    h("h2", {}, "What the model does, and what code does"),
    h("ul", { class: "method-list" },
      h("li", {}, h("b", {}, "The model reads and judges. "), hybrid
        ? "For live runs, BM25 searches with the component context and BGE embeds the label alone. Haiku reranks up to 50 passages. The agent starts with eight and can request more evidence."
        : "It has the whole plan in context and may search it. It records two findings: whether the label's own claim is established, and whether the plan provides for the item the claim applies to."),
      h("li", {}, h("b", {}, "Code checks every quotation. "), "A quotation counts only when its exact words are on the page it cites. A failed check goes back to the model once. After two failures the component goes to a reviewer."),
      h("li", {}, h("b", {}, "Code derives the status. "), "The same pair of findings always gives the same status, so a reviewer can see which finding drove it."),
      hybrid ? h("li", {}, h("b", {}, "Live runs use retrieved passages. "), "The agent checks the claim and its applicability in one assessment workflow. The separate whole-plan conflict check applies to the original evaluation shown under Results.")
        : h("li", {}, h("b", {}, "A second pass looks for conflicts. "), "When the first pass finds support, a separate call asks whether the plan prescribes something else for a value the label states. A difference counts only when every part code can test holds: the value is in the label, the rule is on the cited page and carries the prescribed value, the model records that the rule is stated for this component and not for another population, endpoint, visit, or analysis, and the words that say what the rule applies to are located in the plan. A conflict changes the claim finding to conflicting, and the status follows from the findings."),
      h("li", {}, h("b", {}, "A person decides. "), "The reviewer accepts, corrects, or rejects each proposal. " + (!STATIC ? "Decisions are appended to a file and never overwritten."
        : hosted() ? "On this hosted copy the decisions stay on the page and are lost when it is reloaded, so export the matrix to keep them. The local demo appends every decision to a file."
        : "This hosted copy is read-only. Decisions are made in the local demo, which appends each one to a file."))),
    h("h2", {}, "The four statuses"),
    h("table", { class: "table left" }, h("tbody", {},
      h("tr", {}, h("td", {}, badge("supported")), h("td", {}, "The claim is established and the plan provides for what it applies to.")),
      h("tr", {}, h("td", {}, badge("partially_supported")), h("td", {}, "The claim, or part of it, is established, and something the component states is not.")),
      h("tr", {}, h("td", {}, badge("not_found_in_supplied_sap")), h("td", {}, "No passage prescribes the claim. This records an absence. It is not a finding against the shell.")),
      h("tr", {}, h("td", {}, badge("needs_review")), h("td", {}, "The plan prescribes something incompatible, or the evidence could not be settled.")))),
    h("h2", {}, "Limits"),
    h("ul", { class: "method-list" },
      h("li", {}, "The reference answers the agent is scored against were written and cross-checked by AI. " + referencesNote()),
      h("li", {}, "Results come from three development trials, and one of them supplies 64 of the 82 components."),
      h("li", {}, "The agent was changed after reading its mistakes on these same components. " + (state.overview.final_test
        ? "The held-out test was run once for each system, and the development gain from the second call did not carry over in full: see Results."
        : state.overview.results ? "The held-out trials have not been run, and they will show whether the gains carry over."
        : "Performance results are omitted from this session.")),
      h("li", {}, "The agent is no more accurate than calling the model twice. The second call, which looks for a conflict, is what adds the correct statuses.")));
}

// ---- wiring ---------------------------------------------------------------------------------------

function wire() {
  $("#upload-open").addEventListener("click", openUpload);
  $("#upload-typed").addEventListener("click", () => readUpload(true));
  $("#upload-back").addEventListener("click", () => { pendingUpload = null; $("#upload-error").hidden = true; uploadStep(false); });
  $("#upload-add-output").addEventListener("click", () => $("#upload-outputs").append(outputBlock({ type: "table", labels: [{ kind: "table_row", label: "" }] })));
  $("#upload-cancel").addEventListener("click", () => $("#upload").close());
  $("#upload-form").addEventListener("submit", addUpload);
  $$(".views button").forEach(button => button.addEventListener("click", () => {
    $$(".views button").forEach(other => other.classList.toggle("on", other === button));
    $$(".view").forEach(view => view.classList.toggle("on", view.id === button.dataset.view));
    $(".trial-pick").hidden = button.dataset.view !== "workbench";
  }));
  $$(".pane.detail .tabs button").forEach(button => button.addEventListener("click", () => {
    state.tab = button.dataset.tab;
    $$(".pane.detail .tabs button").forEach(other => other.classList.toggle("on", other === button));
    $$(".tab").forEach(tab => tab.classList.toggle("on", tab.id === "tab-" + state.tab));
    if (state.tab === "compare") renderCompare();
  }));
  $$(".source-tabs button").forEach(button => button.addEventListener("click", () => { state.source = button.dataset.source; renderSourceTabs(); }));
  $("#shell").addEventListener("change", event => {
    state.shell = event.target.value;
    renderList();
    const first = visibleRows()[0];
    select(first ? first.component.component_id : null);
  });
  $("#filter-status").addEventListener("change", renderList);
  $("#filter-decision").addEventListener("change", renderList);
  $("#prev-page").addEventListener("click", () => showPage(state.page - 1, null));
  $("#next-page").addEventListener("click", () => showPage(state.page + 1, null));
  $("#page-number").addEventListener("change", event => showPage(Number(event.target.value), null));
  $("#search").addEventListener("submit", async event => {
    event.preventDefault();
    try {
      state.found = (await api(`/api/search?family=${encodeURIComponent(state.family)}&q=${encodeURIComponent($("#query").value)}`)).passages;
      renderPassages();
    } catch (error) { toast(error.message); }
  });
  document.addEventListener("keydown", event => {
    if (event.metaKey || event.ctrlKey || event.altKey || /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return;
    if (!$("#workbench").classList.contains("on")) return;
    const list = visibleRows(), index = list.findIndex(row => row.component.component_id === state.selected);
    if (event.key === "j" && index < list.length - 1) select(list[index + 1].component.component_id);
    else if (event.key === "k" && index > 0) select(list[index - 1].component.component_id);
    else if ((event.key === "a" || event.key === "x") && STATIC && !hosted()) toast("This hosted copy is read-only. Review works in the local demo.");
    else if (event.key === "a" && !state.correcting) decide("accept");
    else if (event.key === "x" && !state.correcting) decide("reject");
  });
}

wire();
start().catch(error => toast(error.message));
