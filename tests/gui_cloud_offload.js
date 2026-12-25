"use strict";
// The cloud card (js/cloud-offload.js): where to run is a choice, one main button, and nothing about the worker
// can change during a run.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const code = fs.readFileSync("src/decompnet/app/static/js/cloud-offload.js", "utf8");
const html = fs.readFileSync("src/decompnet/app/static/index.html", "utf8");
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(resolve => setImmediate(resolve)); };
(async () => {
  const nodes = {}, calls = [], jobs = {};
  const $ = id => {
    if (!nodes[id]) assert.ok(html.includes(`id="${id}"`), `index.html has no #${id}`);
    return nodes[id] ||= {id, value: "", hidden: false, disabled: false, textContent: "", className: "", style: {}};
  };
  const radios = ["spot", "run", "own"].map(value => ({value, checked: false, disabled: false}));
  let server = {supported: true, kind: "spot", worker: "older", running: [], job: null, setup_job: null, cost: null,
    settings: {url: "http://127.0.0.1:18080", has_token: true, parallel: 4}};
  let post = async () => ({});
  const context = {$, S: {slug: "game"}, esc: String, document: {activeElement: null, querySelectorAll: () => radios},
    setTimeout: () => 1, clearTimeout: () => {},
    beginWork: (log, title, controls) => { const was = controls.map(c => c.disabled); controls.forEach(c => { c.disabled = true; });
      return () => controls.forEach((c, i) => { c.disabled = was[i]; }); },
    showJobError: (log, message) => { log.error = message; }, updateWorkProgress: () => {},
    followJob: id => new Promise((resolve, reject) => { jobs[id] = {resolve, reject}; }),
    api: async (url, options) => { if (!options) return structuredClone(server); calls.push(options.body || {}); return post(url, options.body); }};
  vm.createContext(context); vm.runInContext(code, context);
  const pick = async value => { radios.find(r => r.value === value).onchange(); await tick(); };
  const picked = () => radios.find(r => r.checked).value;

  // Set up for spot VMs: that is chosen, and rebuilding is a small action that says why.
  await context.renderOffload();
  assert.equal(picked(), "spot");
  assert.equal($("offloadState").textContent, "Ready · spot VM");
  assert.equal($("offloadSetup").textContent, "Rebuild worker");
  assert.match($("offloadSetup").className, /ghost/);
  assert.match($("offloadWorker").textContent, /older app code/);
  assert.equal($("offloadOwn").hidden, true);
  assert.equal($("offloadStart").disabled, false);

  // Picking Cloud Run starts nothing: it offers the setup, and Send waits for it instead of going to the spot VM.
  await pick("run");
  assert.equal(calls.length, 0);
  assert.equal(picked(), "run");
  assert.equal($("offloadSetup").textContent, "Set up Cloud Run");
  assert.equal($("offloadStart").disabled, true);
  await context.renderOffload();
  assert.equal(picked(), "run");  // a redraw keeps the pick
  await pick("own");
  assert.equal($("offloadSetup").hidden, true);
  assert.equal($("offloadOwn").hidden, false);
  assert.equal($("offloadUrl").value, "");  // not the one-click worker's address
  await pick("spot");
  assert.equal($("offloadStart").disabled, false);

  // Send becomes Stop; the worker is locked; a second click sends nothing.
  let answer; post = () => new Promise(resolve => { answer = resolve; });
  const sent = $("offloadStart").onclick(); $("offloadStart").onclick();
  assert.equal($("offloadStart").textContent, "Sending…");
  assert.equal($("offloadStart").disabled, true);
  assert.equal(calls.length, 1);
  server = {...server, job: "j1", running: ["game"]};
  answer({job: "j1"}); await tick();
  assert.equal($("offloadStart").hidden, true);
  assert.equal($("offloadStop").hidden, false);
  assert.equal($("offloadState").textContent, "Running · spot VM");
  assert.ok(radios.every(r => r.disabled) && $("offloadSetup").disabled && $("offloadPercent").disabled);
  post = async () => { throw new Error("busy"); };
  await $("offloadStop").onclick();
  assert.equal($("offloadStop").disabled, false);  // a Stop that failed can be pressed again
  assert.equal($("offloadLog").error, "busy");
  post = async () => ({});
  await $("offloadStop").onclick();
  assert.equal($("offloadStop").textContent, "Stopping…");
  assert.equal($("offloadStop").disabled, true);
  server = {...server, job: null, running: []};
  jobs.j1.reject(new Error("Cloud run stopped.")); await sent; await tick();
  assert.equal($("offloadState").textContent, "Stopped · spot VM");
  assert.equal($("offloadStart").hidden, false);
  assert.equal($("offloadStart").disabled, false);  // it stayed disabled after a run
  assert.ok(radios.every(r => !r.disabled));

  // A failed start gives the button back.
  post = async () => { throw new Error("No worker"); };
  await $("offloadStart").onclick();
  assert.equal($("offloadLog").error, "No worker");
  assert.equal($("offloadStart").disabled, false);

  // Another project's run locks the worker, not this project's Send.
  server = {...server, running: ["other"]};
  await context.renderOffload();
  assert.match($("offloadWorker").textContent, /while other runs/);
  assert.ok(radios.every(r => r.disabled) && $("offloadSetup").disabled);
  assert.equal($("offloadStart").disabled, false);

  // Setting up Cloud Run: locked with a Stop, then it is the one in use.
  server = {...server, running: []};
  await context.renderOffload(); await pick("run");
  post = async () => ({job: "s1"});
  const setup = $("offloadSetup").onclick(); await tick();
  assert.equal(calls.at(-1).target, "run");
  assert.equal($("offloadState").textContent, "Setting up");
  assert.equal($("offloadSetupStop").hidden, false);
  assert.equal($("offloadStart").disabled, true);
  server = {...server, kind: "run", worker: "current", settings: {url: "https://w", has_token: true, parallel: 8}};
  jobs.s1.resolve({}); await setup; await tick();
  assert.equal(picked(), "run");
  assert.equal($("offloadState").textContent, "Ready · Cloud Run");
  assert.equal($("offloadStart").disabled, false);
  assert.equal($("offloadUrlField").hidden, true);  // only how many searches at a time
  assert.equal($("offloadOwn").hidden, false);

  // My own worker is saved as such; the page reattaches to a run it finds going on.
  await pick("own");
  $("offloadUrl").value = "https://mine"; $("offloadToken").value = "secret";
  server = {...server, kind: "own", worker: null, settings: {url: "https://mine", has_token: true, parallel: 8}};
  post = async () => ({});
  await $("offloadSave").onclick();
  const saved = calls.find(c => c.action === "settings");
  assert.equal(saved.own, true); assert.equal(saved.url, "https://mine"); assert.equal(saved.token, "secret");
  assert.equal($("offloadState").textContent, "Ready · your own worker");
  server = {...server, job: "j2", running: ["game"]};
  await context.renderOffload(); await tick();
  assert.equal($("offloadStop").hidden, false);
  assert.ok(jobs.j2);
  console.log("cloud card passed");
})().catch(error => { console.error(error); process.exitCode = 1; });
