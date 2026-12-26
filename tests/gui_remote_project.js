// The page of another computer's project while it is opened here (computers.js), in node against a stand-in page.
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), vm = require("node:vm");
const read = (name) => fs.readFileSync(`src/decompnet/app/static/js/${name}.js`, "utf8");
const cut = (src, from, to) => src.slice(src.indexOf(from), src.indexOf(to, src.indexOf(from)));

const made = new Map();
function element(id) {
  return { id, hidden: false, disabled: false, textContent: "", scrollHeight: 0, clientHeight: 0, scrollTop: 0, heard: {},
    addEventListener(type, fn) { this.heard[type] = fn; } };
}
const root = element("remoteProject"), nav = element("navProjects");
root.hidden = true;
Object.defineProperty(root, "innerHTML", { get() { return this.html; }, set(html) {  // the ids it draws become its elements
  this.html = html; made.clear();
  for (const [, id] of html.matchAll(/ id="(\w+)"/g)) made.set(id, element(id));
} });
root.querySelector = (sel) => made.get(sel.slice(1)) || null;
const jobs = [], calls = [], replaced = [], work = [];
const location = { hash: "#/", replace(h) { replaced.push(h); this.hash = h; } };
const S = { projects: [{ slug: "mine" }] }, kept = {};
const ctx = { S, location, console, Map, JSON, encodeURIComponent, decodeURIComponent, Date, Math, Set, PROJECT_COLOURS: 6,
  document: { hidden: false }, sessionStorage: { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } }, $: (id) => id === "remoteProject" ? root : id === "navProjects" ? nav : made.get(id),
  esc: (t) => String(t ?? "").replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`), plural: (n, w) => `${n} ${w}s`,
  show: () => { root.hidden = false; }, toast: (t) => calls.push(["toast", t]), renderNav() {}, loadNav: async () => {},
  beginWork: (_log, label) => work.push(label), updateWorkProgress: (_log, p) => p && work.push(p.phase),
  setInterval: () => 1, clearInterval() {}, setTimeout: () => 1, clearTimeout() {},
  api: async (url, options) => { calls.push([url, options?.body]); return url === "/api/collab/open" ? { job: "j1" } : ctx.found; },
  followJob: (id, _log, onUpdate) => new Promise((done, fail) => jobs.push({ id, onUpdate, done, fail })) };
ctx.found = { tailscale: true, computers: [] };
vm.createContext(ctx);
vm.runInContext(cut(read("sidebar"), "function remoteHash", "function markNav"), ctx);
vm.runInContext(cut(read("computers"), "const COMPUTERS_EVERY", '\nloadComputers();\n\n/* "Let my'), ctx);
const tick = () => new Promise((r) => setImmediate(r));
const row = { room: "volt", title: "Game <1>", kind: "rom", computer_address: "mini.ts.net", platform_name: "Nintendo 64", bytes: 10 };
const list = async (...rooms) => { ctx.found = { tailscale: true, computers: [{ name: "mini", rooms }] }; await ctx.loadComputers(); };
const slug = "@mini.ts.net/volt", page = ctx.remoteHash(slug);
const click = () => { nav.heard.click({ target: { closest: () => ({ dataset: { slug } }) } }); location.hash = page; ctx.showRemoteProject(); };
const opens = () => calls.filter((c) => c[0] === "/api/collab/open");

(async () => {
  assert.equal(ctx.remoteSlug(page), slug);
  assert.equal(ctx.remoteSlug("#/remote/%E0%A4%A/x"), null);
  await list(row);
  // the click shows the project's page with work going on, before the app has answered anything
  click();
  assert.match(root.html, /Opening the project/);
  assert.match(root.html, /Game &#60;1&#62;/);
  assert.deepEqual(work, ["Asking mini for the project"]);
  assert.equal(made.get("remoteStop").disabled, true);
  await tick();
  assert.equal(made.get("remoteStop").disabled, false);
  const drawn = root.html;
  jobs[0].onUpdate(["one", "two"], { t: Date.now() / 1000 - 65, progress: { phase: "Copying the game", done: 1, total: 2 } });
  assert.equal(made.get("remoteLog").textContent, "one\ntwo");
  assert.equal(made.get("remoteElapsed").textContent, "1:05 so far");
  assert.equal(work.at(-1), "Copying the game");
  click();  // again: the same page and job, and coming back to the page shows where it is
  assert.equal(opens().length, 1);
  assert.equal(made.get("remoteLog").textContent, "one\ntwo");
  assert.equal(root.html, drawn);
  // Stop says so at once, and the page then offers to open it again
  made.get("remoteStop").onclick();
  assert.equal(made.get("remoteStop").textContent, "Stopping…");
  jobs[0].fail(Object.assign(new Error("Cancelled."), { job: { state: "cancelled" } }));
  await tick();
  assert.match(root.html, /Stopped/);
  // a failure stays on the page with its reason
  made.get("remoteGo").onclick(); await tick();
  jobs[1].fail(new Error("can't reach it")); await tick();
  assert.match(root.html, /can't reach it/);
  // done: the page becomes the project, and Back doesn't return to it
  made.get("remoteGo").onclick(); await tick();
  jobs[2].done({ slug: "volt-2" }); await tick(); await tick();
  assert.deepEqual(replaced, ["#/p/volt-2"]);
  // done while the user is elsewhere: they stay there and are told
  await list({ ...row });
  click(); await tick();
  location.hash = "#/settings";
  jobs[3].done({ slug: "volt-2" }); await tick(); await tick();
  assert.equal(location.hash, "#/settings");
  assert.match(calls.at(-1)[1], /is open/);
  // a game this computer has its own project of: asked on the page, nothing started before the answer
  await list({ ...row, have: "mine" });
  const before = opens().length;
  click();
  assert.match(root.html, /Join it with your project/);
  assert.match(root.html, /href="#\/p\/mine"/);
  assert.equal(opens().length, before);
  made.get("remoteMerge").onclick(); await tick();
  assert.equal(opens().at(-1)[1].merge, true);
  jobs[4].fail(new Error("no")); await tick();
  // a reload while it opens finds the running job again
  vm.runInContext("remoteJobs.clear()", ctx);
  assert.equal(vm.runInContext('projectsBefore("unknown")', ctx), null);  // nothing is hidden on a guess
  vm.runInContext('projectsBefore("j9", new Set(["mine"]))', ctx);
  await list({ ...row, job: "j9" }); await tick();
  assert.deepEqual([...S.remote[0].before], ["mine"]);  // (so the project being made isn't a second row)
  assert.equal(jobs.at(-1).id, "j9");
  assert.match(root.html, /Opening the project/);
  console.log("ok");
})().catch((error) => { console.error(error); process.exitCode = 1; });
