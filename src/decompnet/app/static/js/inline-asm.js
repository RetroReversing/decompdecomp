"use strict";  // each script is strict on its own (see base.js)
/* Where you allow a little inline assembly (asm_allowance.py): the switch on a function's page, the project's panel in
   Settings, and the drawer of the functions it is on for or whose match uses it. Off until you turn it on; agents have
   no tool for it. Loaded after function.js and project-settings.js. */
const ASM_COLUMNS = [
  ["name", "Function", (r) => r.name],
  ["status", "Status", (r) => asmStatus(r)],
  ["asm", "Assembly", (r) => r.asm || null, true],
  ["insns", "Instructions", (r) => r.insns, true],
  ["allowed", "Allowed by", (r) => (r.allowed ? "this function" : "the project")],
];
let asmSort = {key: "asm", descending: true};
const asmBusy = new Set();  // "slug" or "slug:function" while its switch is being saved

const asmStatus = (r) => (r.status === "matched" ? "matched" : r.status === "asm" ? "set aside" : r.best != null ? "tried" : "to do");
const asmMatches = (n) => `${n.toLocaleString()} ${n === 1 ? "match uses" : "matches use"} it`;
const asmCount = (n) => plural(n, "instruction");
/* The mark of a match that isn't all C, in the function list and on its page. */
function asmMark(n) {
  return n ? ` <span class="sdk-badge asm-mark" title="${esc(`Matched with ${asmCount(n)} of inline assembly you allowed; the rest is C`)}">inline asm</span>` : "";
}
function asmContext(report) {
  const on = report.project ? "on for the whole project" : report.functions ? `on for ${plural(report.functions, "function")}` : "off";
  return report.matched ? `${on} · ${asmMatches(report.matched)}` : on;
}

async function saveInlineAsm(slug, allow, name) {
  const report = await api("/api/inline-asm", {method: "POST", body: {slug, allow, ...(name ? {name} : {})}});
  if (S.slug === slug && S.ov) S.ov.inline_asm = {project: report.project, functions: report.functions, matched: report.matched};
  return report;
}

/* ------------------------------------------------------------------ the function's page */
function renderFunctionAsm(d) {
  const box = $("fnInlineAsm"), info = d.inline_asm;
  $("fnAsmMark").hidden = !(d.status === "matched" && info?.used);
  box.hidden = !info || d.status === "asm" || (!info.limit && !info.used);
  if (box.hidden) return;
  if (info.used) $("fnAsmMark").title = `Matched with ${asmCount(info.used)} of inline assembly you allowed; the rest is C`;
  const pending = asmBusy.has(`${S.slug}:${d.name}`), whole = info.allowed === "project";
  const check = $("fnAsmAllow");
  if (!pending) check.checked = !!info.allowed;
  check.disabled = pending || whole;
  $("fnAsmContext").textContent = `— ${info.allowed ? `allowed, up to ${asmCount(info.limit)}` : "not allowed"}${info.used ? ` · its C uses ${info.used}` : ""}`;
  $("fnAsmWhole").hidden = !whole;
}
$("fnAsmAllow").onchange = async () => {
  const d = S.fnDetail, slug = S.slug, check = $("fnAsmAllow"), log = $("fnAsmLog"), allow = check.checked;
  if (!d || asmBusy.has(`${slug}:${d.name}`)) return;
  const here = () => S.slug === slug && S.fnDetail?.name === d.name;
  asmBusy.add(`${slug}:${d.name}`);
  showJobError(log, "");
  log.hidden = true;
  const finish = beginWork(log, allow ? "Allowing inline assembly" : "Turning inline assembly off", [check],
    allow ? "Allowed. Agents are told on their next claim." : "Off. A match that already uses it stays.");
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
  $("asmProjectList").textContent = info.matched ? asmMatches(info.matched) : `${plural(info.functions, "function")} allowed one by one`;
  $("asmProjectList").hidden = !info.matched && !info.functions;
}
$("asmProjectAllow").onchange = async () => {
  const slug = S.slug, check = $("asmProjectAllow"), log = $("asmProjectLog"), allow = check.checked;
  if (!slug || asmBusy.has(slug)) return;
  asmBusy.add(slug);
  showJobError(log, "");
  log.hidden = true;
  const finish = beginWork(log, allow ? "Allowing inline assembly" : "Turning inline assembly off", [check],
    allow ? "Allowed in every function of this project." : "Off for the project. Functions allowed one by one stay allowed, and the matches you have stay.");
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
function asmTableHTML(rows, sort = asmSort) {
  const col = ASM_COLUMNS.find((c) => c[0] === sort.key) || ASM_COLUMNS[0];
  const sorted = rows.map((row, i) => ({row, i})).sort((x, y) => {
    const a = col[2](x.row), b = col[2](y.row);
    if (a == null || b == null) return a == null ? (b == null ? x.i - y.i : 1) : -1;  // missing values last
    const order = col[3] ? a - b : String(a).localeCompare(String(b), undefined, {numeric: true});
    return (sort.descending ? -order : order) || x.i - y.i;
  });
  const head = ASM_COLUMNS.map(([key, label]) => `<th scope="col" aria-sort="${sort.key === key ? sort.descending ? "descending" : "ascending" : "none"}"><button type="button" class="table-sort" data-asm-sort="${key}">${label}<span aria-hidden="true">${sort.key === key ? sort.descending ? " ↓" : " ↑" : " ↕"}</span></button></th>`).join("");
  const body = sorted.map(({row: r}) => `<tr><td><button type="button" class="fn" data-fn="${esc(r.name)}">${esc(r.name)}</button></td><td>${asmStatus(r)}</td><td>${r.asm ? asmCount(r.asm) : "—"}</td><td>${r.insns.toLocaleString()}</td><td>${r.allowed ? "this function" : "the project"}</td></tr>`).join("");
  return `<div class="compiler-table"><table><thead><tr>${head}</tr></thead><tbody>${body || '<tr><td colspan="5">No function uses it, and none is allowed one by one.</td></tr>'}</tbody></table></div>`;
}
async function openInlineAsm() {
  const slug = S.slug;
  const body = dialog("Inline assembly", `<p>Functions you allowed one by one, and matches whose C has some. Every match is still byte for byte.</p><pre class="joblog" data-asm-log hidden></pre><div data-asm-table></div>`, "inline-asm");
  const token = Symbol("inline-asm"); body._inlineAsm = token;
  const log = body.querySelector("[data-asm-log]"), table = body.querySelector("[data-asm-table]");
  const active = () => body._inlineAsm === token && S.slug === slug && S.dialogKind === "inline-asm";
  const finish = beginWork(log, "Loading functions", [], "");
  try {
    const report = await api(`/api/inline-asm?slug=${encodeURIComponent(slug)}`);
    if (!active()) return;
    const draw = () => { table.innerHTML = asmTableHTML(report.rows); };
    draw();
    table.onclick = (event) => {
      const sort = event.target.closest("[data-asm-sort]"), fn = event.target.closest("[data-fn]");
      if (fn) return openFn(fn.dataset.fn);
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
