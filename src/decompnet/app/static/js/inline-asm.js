"use strict";  // each script is strict on its own (see base.js)
/* Inline assembly (asm_allowance.py, asm_type.py): the switch and an agent's evidence on a function's page, the
   project's panel in Settings, and the drawer of the "Inline asm" functions, those that wait for you and those it is on
   for. Off until you turn it on; agents have no tool for it. Loaded after function.js and project-settings.js. */
const ASM_COLUMNS = [
  ["name", "Function", (r) => r.name],
  ["status", "Status", (r) => asmStatus(r)],
  ["asm", "Assembly", (r) => r.asm || r.needs || null, true],
  ["insns", "Instructions", (r) => r.insns, true],
  ["allowed", "Allowed by", (r) => asmAllowedBy(r)],
];
const asmAllowedBy = (r) => (r.allowed ? "this function" : r.whole ? "the project" : r.needs ? "nobody yet" : "nobody now");
let asmSort = {key: "status", descending: true};
const asmBusy = new Set();  // "slug" or "slug:function" while its switch is being saved

const asmStatus = (r) => (r.status === "matched" ? (r.asm ? "inline asm" : "matched") : r.needs ? `needs it, says ${r.by}` : r.status === "asm" ? "set aside" : r.best != null ? "tried" : "to do");
const asmMatches = (n) => `${plural(n, "Inline asm function")}`;
const asmCount = (n) => plural(n, "instruction");
/* The mark of a match that isn't all C, in lists of matches. */
function asmMark(n) {
  return n ? ` <span class="sdk-badge asm-mark" title="${esc(`Exact with ${asmCount(n)} of inline assembly; not counted as matched in C`)}">inline asm</span>` : "";
}
function asmContext(report) {
  const on = report.project ? "on for the whole project" : report.functions ? `on for ${plural(report.functions, "function")}` : "off";
  return [on, report.matched && asmMatches(report.matched), report.held && `${report.held.toLocaleString()} waiting for you`].filter(Boolean).join(" · ");
}

async function saveInlineAsm(slug, allow, name) {
  const report = await api("/api/inline-asm", {method: "POST", body: {slug, allow, ...(name ? {name} : {})}});
  if (S.slug === slug && S.ov) S.ov.inline_asm = asmTotals(report);
  return report;
}

/* ------------------------------------------------------------------ the function's page */
function renderFunctionAsm(d) {
  const box = $("fnInlineAsm"), info = d.inline_asm;
  $("fnAsmMark").hidden = !(d.status !== "matched" && d.status !== "asm" && info?.evidence);
  box.hidden = !info || d.status === "asm" || (!info.limit && !info.used && !info.evidence);
  if (box.hidden) return;
  renderAsmEvidence(d, info.evidence);
  const pending = asmBusy.has(`${S.slug}:${d.name}`), whole = info.allowed === "project";
  const check = $("fnAsmAllow");
  if (!pending) check.checked = !!info.allowed;
  check.disabled = pending || whole;
  $("fnAsmGiveBack").hidden = d.status === "matched" || !info.evidence;
  $("fnAsmGiveBack").disabled = pending;
  $("fnAsmContext").textContent = `— ${info.used && d.status === "matched" ? `Inline asm function, ${asmCount(info.used)}` : info.evidence ? `an agent showed it needs ${asmCount(info.evidence.insns)}` : info.allowed ? `allowed, up to ${asmCount(info.limit)}` : "not allowed"}${info.evidence && d.status !== "matched" ? (info.allowed ? " · allowed" : " · waiting for you") : ""}`;
  $("fnAsmWhole").hidden = !whole;
}
const ASM_REASONS = {
  no_effect: "a delay that changes nothing", special_register: "a special register", pc_call: "a call through pc",
  saved_around_call: "a push and pop around a call", never_emitted: "a form this compiler doesn't print",
};
/* Who said it needs assembly, and what the app checked. */
function renderAsmEvidence(d, evidence) {
  const box = $("fnAsmEvidence");
  box.hidden = !evidence;
  if (!evidence) return setHtmlIfChanged(box, "");
  setHtmlIfChanged(box, `<p class="small"><b>${esc(evidence.agent || "An agent")}</b> showed that ${asmCount(evidence.insns)} can't come from C${evidence.t ? `, ${esc(since(evidence.t))}` : ""}. The app checked it: a C attempt is the original everywhere else, and no function matched in C here has this code.</p>
    <ul class="asm-evidence">${evidence.groups.map((g) => `<li><pre>${g.text.map((line, i) => `${hex8(g.at[i])}  ${esc(line)}`).join("\n")}</pre><span class="small"><b>${esc(ASM_REASONS[g.reason] || g.reason)}</b> · ${esc(g.why)}</span></li>`).join("")}</ul>
    ${evidence.notes ? `<p class="small muted">${esc(evidence.notes)}</p>` : ""}
    <details class="more"><summary>The C attempt it was checked with</summary><pre class="code small">${esc(evidence.attempt || "")}</pre></details>`);
}
async function giveBackAsm(slug, name, log, controls) {
  const key = `${slug}:${name}`;
  if (asmBusy.has(key)) return false;
  asmBusy.add(key);
  showJobError(log, "");
  log.hidden = true;
  const finish = beginWork(log, "Giving it back to the agents", controls, "Given back. Agents get it again, to be matched in C.");
  try {
    await api("/api/reopen", {method: "POST", body: {slug, name}});
    if (S.slug === slug && S.ov?.inline_asm) S.ov.inline_asm = {...S.ov.inline_asm, ...asmTotals(await api(`/api/inline-asm?slug=${encodeURIComponent(slug)}`))};
    return true;
  } catch (error) {
    showJobError(log, error.message || String(error));
    return false;
  } finally {
    finish();
    asmBusy.delete(key);
  }
}
const asmTotals = ({project, functions, matched, waiting, held}) => ({project, functions, matched, waiting, held});
$("fnAsmGiveBack").onclick = async () => {
  const d = S.fnDetail, slug = S.slug;
  if (!d) return;
  await giveBackAsm(slug, d.name, $("fnAsmLog"), [$("fnAsmGiveBack"), $("fnAsmAllow")]);
  if (S.slug === slug && S.fnDetail?.name === d.name) refreshFn(false);
};
$("fnAsmAllow").onchange = async () => {
  const d = S.fnDetail, slug = S.slug, check = $("fnAsmAllow"), log = $("fnAsmLog"), allow = check.checked;
  if (!d || asmBusy.has(`${slug}:${d.name}`)) return;
  const here = () => S.slug === slug && S.fnDetail?.name === d.name;
  asmBusy.add(`${slug}:${d.name}`);
  showJobError(log, "");
  log.hidden = true;
  const finish = beginWork(log, allow ? "Allowing inline assembly" : "Turning inline assembly off", [check],
    allow ? "Allowed. Agents are told on their next claim." : "Off. A function that already uses it stays as it is.");
  try {
    await saveInlineAsm(slug, allow, d.name);
  } catch (error) {
    if (here()) { check.checked = !allow; showJobError(log, error.message || String(error)); }
    else toast(esc(error.message || String(error)), "err");
  } finally {
    finish();
    asmBusy.delete(`${slug}:${d.name}`);
    if (here()) refreshFn(false);
  }
};

/* ------------------------------------------------------------------ the project's Settings */
function renderProjectAsm(ov = S.ov) {
  const info = ov?.inline_asm;
  $("inlineAsmPanel").hidden = !info;
  if (!info) return;
  const panel = $("inlineAsmPanel"), check = $("asmProjectAllow"), pending = asmBusy.has(S.slug);
  if (panel.dataset.slug !== S.slug) {  // another project's result or error isn't this one's
    panel.dataset.slug = S.slug;
    showJobError($("asmProjectLog"), "");
    $("asmProjectLog").hidden = true;
    if ($("asmProjectLog")._workStatus) $("asmProjectLog")._workStatus.textContent = "";
  }
  if (!pending) check.checked = info.project;
  check.disabled = pending;
  disclosureContext("inlineAsmContext", asmContext(info));
  $("asmProjectList").textContent = info.waiting ? `${plural(info.waiting, "function")} said to need it` : info.matched ? asmMatches(info.matched) : `${plural(info.functions, "function")} allowed one by one`;
  $("asmProjectList").hidden = !info.matched && !info.functions && !info.waiting;
}
$("asmProjectAllow").onchange = async () => {
  const slug = S.slug, check = $("asmProjectAllow"), log = $("asmProjectLog"), allow = check.checked;
  if (!slug || asmBusy.has(slug)) return;
  asmBusy.add(slug);
  showJobError(log, "");
  log.hidden = true;
  const finish = beginWork(log, allow ? "Allowing inline assembly" : "Turning inline assembly off", [check],
    allow ? "Allowed, for the instructions each function's evidence covers." : "Off for the project. Functions allowed one by one stay allowed, and what you have stays.");
  try {
    await saveInlineAsm(slug, allow);
  } catch (error) {
    if (S.slug === slug) { check.checked = !allow; showJobError(log, error.message || String(error)); }
    else toast(esc(error.message || String(error)), "err");
  } finally {
    finish();
    asmBusy.delete(slug);
    if (S.slug === slug) renderProjectAsm();
  }
};

/* ------------------------------------------------------------------ the drawer behind the count */
function asmTableHTML(rows, sort = asmSort, whole = false) {
  rows = rows.map((r) => ({...r, whole}));
  const col = ASM_COLUMNS.find((c) => c[0] === sort.key) || ASM_COLUMNS[0];
  const sorted = rows.map((row, i) => ({row, i})).sort((x, y) => {
    const a = col[2](x.row), b = col[2](y.row);
    if (a == null || b == null) return a == null ? (b == null ? x.i - y.i : 1) : -1;  // missing values last
    const order = col[3] ? a - b : String(a).localeCompare(String(b), undefined, {numeric: true});
    return (sort.descending ? -order : order) || x.i - y.i;
  });
  const head = ASM_COLUMNS.map(([key, label]) => `<th scope="col" aria-sort="${sort.key === key ? sort.descending ? "descending" : "ascending" : "none"}"><button type="button" class="table-sort" data-asm-sort="${key}">${label}<span aria-hidden="true">${sort.key === key ? sort.descending ? " ↓" : " ↑" : " ↕"}</span></button></th>`).join("");
  const actions = (r) => !r.needs ? "" : `<div class="row">${r.allowed || whole ? "" : `<button type="button" class="ghost small-btn" data-asm-allow="${esc(r.name)}">Allow</button>`}<button type="button" class="ghost small-btn" data-asm-back="${esc(r.name)}" title="You don't accept that it needs assembly: agents get it again, to be matched in C">Give back</button></div>`;
  const body = sorted.map(({row: r}) => `<tr><td><button type="button" class="fn" data-fn="${esc(r.name)}">${esc(r.name)}</button></td><td>${esc(asmStatus(r))}${actions(r)}</td><td>${r.asm || r.needs ? asmCount(r.asm || r.needs) : "—"}</td><td>${r.insns.toLocaleString()}</td><td>${asmAllowedBy(r)}</td></tr>`).join("");
  return `<div class="compiler-table"><table><thead><tr>${head}</tr></thead><tbody>${body || '<tr><td colspan="5">No function uses it or is said to need it, and none is allowed one by one.</td></tr>'}</tbody></table></div>`;
}
async function openInlineAsm() {
  const slug = S.slug;
  const body = dialog("Inline assembly", `<p>Functions that rebuild byte for byte only with a little inline assembly, those an agent showed to need it (open one to read its evidence), and those you allowed one by one. An Inline asm function is never counted as matched in C.</p><pre class="joblog" data-asm-log hidden></pre><div data-asm-table></div>`, "inline-asm");
  const token = Symbol("inline-asm"); body._inlineAsm = token;
  const log = body.querySelector("[data-asm-log]"), table = body.querySelector("[data-asm-table]");
  const active = () => body._inlineAsm === token && S.slug === slug && S.dialogKind === "inline-asm";
  const finish = beginWork(log, "Loading functions", [], "");
  try {
    let report = await api(`/api/inline-asm?slug=${encodeURIComponent(slug)}`);
    if (!active()) return;
    const draw = () => { table.innerHTML = asmTableHTML(report.rows, asmSort, report.project); };
    const act = async (button, name, allow) => {
      const buttons = [...button.closest("td").querySelectorAll("button")];
      if (allow) {
        const key = `${slug}:${name}`;
        if (asmBusy.has(key)) return;
        asmBusy.add(key);
        showJobError(log, "");
        const done = beginWork(log, `Allowing inline assembly in ${name}`, buttons, `Allowed in ${name}. Agents are told on their next claim.`);
        try { await saveInlineAsm(slug, true, name); } catch (error) { showJobError(log, error.message || String(error)); return; } finally { done(); asmBusy.delete(key); }
      } else if (!await giveBackAsm(slug, name, log, buttons)) return;
      const fresh = await api(`/api/inline-asm?slug=${encodeURIComponent(slug)}`);
      if (S.slug === slug) renderProjectAsm();
      if (active()) { report = fresh; draw(); }
    };
    draw();
    table.onclick = (event) => {
      const sort = event.target.closest("[data-asm-sort]"), fn = event.target.closest("[data-fn]");
      const allow = event.target.closest("[data-asm-allow]"), back = event.target.closest("[data-asm-back]");
      if (fn) return openFn(fn.dataset.fn);
      if (allow) return act(allow, allow.dataset.asmAllow, true);
      if (back) return act(back, back.dataset.asmBack, false);
      if (!sort) return;
      const key = sort.dataset.asmSort;
      asmSort = {key, descending: asmSort.key === key ? !asmSort.descending : ["asm", "insns"].includes(key)};
      draw();
      table.querySelector(`[data-asm-sort="${key}"]`)?.focus();
    };
  } catch (error) {
    if (active()) showJobError(log, error.message || String(error));
  } finally { finish(); }
}
$("asmProjectList").onclick = openInlineAsm;
