"use strict";
/* Deep permuter in the cloud (app/cloud_offload.py): the worker's address and token, and sending a share of the queue to
   it. A run is a server job: reopening the project finds it again (GET's `job`) and follows it with the same bar. */
const OFFLOAD_NAMES = {spot: "spot VM", run: "Cloud Run", own: "your own worker"};
let offloadData = null;      // the last GET's answer, for the project in offloadSlug
let offloadSlug = null;
let offloadChoice = null;    // the worker picked but not set up yet; null follows the one in use
let offloadRun = null;       // {slug, job, stopping}: the run this page follows
let offloadStarting = false; // Send was clicked and its job isn't known yet
let offloadSetupRun = null;  // the setup job this page follows ("" until its id is known)
let offloadEnded = null;     // {slug, text}: how the last run here ended
let offloadTimer = null;

async function renderOffload() {
  const slug = S.slug, panel = $("offloadPanel");
  if (!slug || !panel) return;
  let data;
  try { data = await api(`/api/permuter/offload?slug=${encodeURIComponent(slug)}`); }
  catch { if (S.slug === slug) panel.hidden = true; return; }
  if (S.slug !== slug) return;
  if (offloadSlug !== slug) {  // another project's log and result don't belong here
    offloadChoice = null;
    const log = $("offloadLog");
    log.hidden = true;
    log._workStatus?.remove(); log._workStatus = null;
    log._workBar?.remove(); log._workBar = null;
    if (log._errorBox) log._errorBox.hidden = true;
  }
  offloadSlug = slug; offloadData = data;
  panel.hidden = !data.supported;
  const settings = data.settings || {};
  const fill = (id, value) => { if (document.activeElement !== $(id)) $(id).value = value; };
  // The one-click worker's address is not one the user typed: their own form starts empty then.
  fill("offloadUrl", data.kind === "own" ? settings.url || "" : "");
  fill("offloadParallel", settings.parallel || 8);
  $("offloadToken").placeholder = data.kind === "own" ? "unchanged" : "the token you gave your worker";
  $("offloadSave").onclick = () => saveOffload(slug);
  $("offloadStart").onclick = () => startOffload(slug);
  $("offloadSetup").onclick = () => setupOffload(slug, offloadKind());
  offloadRadios().forEach(radio => { radio.onchange = () => { offloadChoice = radio.value === data.kind ? null : radio.value; syncOffload(); }; });
  renderOffloadCost(data.cost);
  syncOffload();
  if (data.setup_job && offloadSetupRun !== data.setup_job) followOffloadSetup(slug, data.setup_job);
  if (data.job && offloadRun?.job !== data.job) followOffload(slug, data.job);
  clearTimeout(offloadTimer);  // another project's run locks these controls: look again until it ends
  if ((data.running || []).some(name => name !== slug)) offloadTimer = setTimeout(() => { if (S.slug === slug) renderOffload(); }, 30000);
}

const offloadRadios = () => [...document.querySelectorAll('[name="offloadKind"]')];
const offloadKind = () => offloadChoice || offloadData?.kind || "spot";

// Every control's state from what is known now, so a run, a setup and a redraw can't leave one half enabled.
function syncOffload() {
  const data = offloadData;
  if (!data) return;
  const here = offloadRun?.slug === S.slug ? offloadRun : null;
  const others = (data.running || []).filter(name => name !== S.slug);
  const running = Boolean(here || data.job || offloadStarting), settingUp = offloadSetupRun !== null;
  const locked = running || others.length > 0 || settingUp;
  const kind = offloadKind(), inUse = kind === data.kind, name = OFFLOAD_NAMES[kind], ready = Boolean(data.kind);
  offloadRadios().forEach(radio => { radio.checked = radio.value === kind; radio.disabled = locked; });
  $("offloadOwn").hidden = kind !== "own" && !(kind === "run" && inUse);  // Cloud Run: only how many at a time
  $("offloadUrlField").hidden = $("offloadTokenField").hidden = kind !== "own";
  ["offloadUrl", "offloadToken", "offloadParallel", "offloadSave"].forEach(id => { $(id).disabled = locked; });

  const setup = $("offloadSetup");
  setup.hidden = kind === "own" || settingUp;
  setup.disabled = locked;
  setup.textContent = inUse ? "Rebuild worker" : kind === "run" ? "Set up Cloud Run" : "Set up spot VMs";
  setup.className = `${inUse ? "ghost" : "primary"} small-btn`;
  $("offloadSetupStop").hidden = !settingUp;
  $("offloadWorker").textContent = settingUp ? "Setting up the worker. You can leave this page; it goes on."
    : running ? "The worker can't be changed during a run."
    : others.length ? `The worker can't be changed while ${others.join(", ")} runs in the cloud.`
    : !inUse ? offloadSetupNote(kind, data.kind)
    : kind === "own" ? "In use for every project."
    : {current: "Worker: up to date.",
       older: "Worker: built from older app code. It still works; rebuild it to use the newest repairs.",
       compilers: "Worker: missing compilers you accepted since it was built. Rebuild it to add them.",
      }[data.worker] || "Worker: can't tell whether it has this app's code. Rebuild it to be sure.";

  const start = $("offloadStart"), stop = $("offloadStop");
  start.hidden = Boolean(here); stop.hidden = !here;
  start.disabled = running || settingUp || !inUse;
  start.textContent = offloadStarting ? "Sending…" : "Send to cloud";
  stop.disabled = Boolean(here?.stopping);
  stop.textContent = here?.stopping ? "Stopping…" : "Stop";
  ["offloadPercent", "offloadMinutes", "offloadVariants", "offloadHours"].forEach(id => { $(id).disabled = running; });
  $("offloadState").textContent = here?.stopping ? "Stopping…" : settingUp ? "Setting up"
    : running ? `Running · ${OFFLOAD_NAMES[data.kind] || "cloud"}` : !ready ? "Not set up"
    : `${offloadEnded?.slug === S.slug ? offloadEnded.text : "Ready"} · ${OFFLOAD_NAMES[data.kind]}`;
}

function offloadSetupNote(kind, current) {
  const back = current ? ` To send functions now, choose ${{spot: "Spot VM", run: "Cloud Run", own: "My own worker"}[current]} again.` : "";
  if (kind === "own") return "Enter your worker's address and token, then choose Save and test." + back;
  return "One click signs you in to your own Google Cloud account, makes a project if you have none, and builds the worker: "
    + "about 20 minutes the first time, less after. You need the Google Cloud CLI and a billing account." + back;
}

async function setupOffload(slug, target) {
  const log = $("offloadSetupLog");
  if (offloadSetupRun !== null) return;
  offloadSetupRun = "";
  $("offloadSetupStop").disabled = true;  // nothing to stop until the job has an id
  syncOffload();
  try {
    const {job} = await api("/api/permuter/offload", {method: "POST", body: {slug, action: "setup", target}});
    await followOffloadSetup(slug, job);
  } catch (e) {
    offloadSetupRun = null;
    log.hidden = false; showJobError(log, e.message);
    syncOffload();
  }
}

async function followOffloadSetup(slug, job) {
  const log = $("offloadSetupLog"), stop = $("offloadSetupStop");
  offloadSetupRun = job;
  log.hidden = false;
  showJobError(log, "");
  const finish = beginWork(log, "Setting up the cloud worker", [], "Cloud worker ready");
  stop.disabled = false; stop.textContent = "Stop setup";
  stop.onclick = async () => {
    stop.disabled = true; stop.textContent = "Stopping…";
    try { await api("/api/job/cancel", {method: "POST", body: {id: job}}); }
    catch (e) { showJobError(log, e.message); stop.disabled = false; stop.textContent = "Stop setup"; }
  };
  syncOffload();
  try {
    await followJob(job, log, (lines, state) => { if (state.progress) updateWorkProgress(log, state.progress); });
    offloadChoice = null;  // what was picked is now the one in use
  } catch (e) { showJobError(log, e.message); }
  finally {
    finish();
    if (offloadSetupRun === job) offloadSetupRun = null;
    syncOffload();
    renderOffload();
  }
}

async function saveOffload(slug) {
  const button = $("offloadSave"), log = $("offloadSetupLog"), own = offloadKind() === "own";
  log.hidden = false;
  showJobError(log, "");
  const finish = beginWork(log, "Checking the worker", [button], "Worker answered");
  try {
    const token = $("offloadToken").value;
    await api("/api/permuter/offload", {method: "POST", body: {slug, action: "settings", own,
      url: own ? $("offloadUrl").value : offloadData.settings.url, token: !own || token === "" ? null : token,
      parallel: Number($("offloadParallel").value)}});
    $("offloadToken").value = "";
    offloadChoice = null;
    await api("/api/permuter/offload", {method: "POST", body: {slug, action: "test"}});
  } catch (e) { showJobError(log, e.message); }
  finally { finish(); if (S.slug === slug) await renderOffload(); }
}

async function startOffload(slug) {
  const log = $("offloadLog");
  if (offloadStarting) return;
  offloadStarting = true; offloadEnded = null;
  syncOffload();
  log.hidden = false;
  showJobError(log, "");
  try {
    const {job} = await api("/api/permuter/offload", {method: "POST", body: {slug, action: "start",
      percent: Number($("offloadPercent").value), minutes: Number($("offloadMinutes").value),
      variants: Number($("offloadVariants").value), hours: offloadHours(), options: offloadSearchOptions()}});
    offloadStarting = false;
    if (S.slug === slug) await followOffload(slug, job);
  } catch (e) { if (S.slug === slug) showJobError(log, e.message); }
  finally { offloadStarting = false; syncOffload(); }
}

// This month's worker time and its estimated price (app/cloud_cost.py), with a link to the real bill.
function renderOffloadCost(cost) {
  const line = $("offloadCost");
  if (!line) return;
  line.hidden = !cost || !cost.hours;
  if (line.hidden) return;
  const money = value => `$${Number(value).toFixed(2)}`;
  let text = `This month: ${cost.hours.toFixed(1)} worker hours`;
  if (cost.cost) text += `, about ${money(cost.cost)} at Google's list prices`;
  if (cost.free) text += ` (the free allowance may cover up to ${money(cost.free)} of it)`;
  if (cost.unpriced_hours) text += `; ${cost.unpriced_hours.toFixed(1)} hours on your own worker, not priced`;
  line.innerHTML = `${esc(text)}. An estimate from the time searches ran; <a href="https://console.cloud.google.com/billing" target="_blank" rel="noopener">your Google Cloud billing</a> has the real figure, a few hours later.`;
}

async function followOffload(slug, job) {
  const stop = $("offloadStop"), log = $("offloadLog"), run = {slug, job, stopping: false};
  offloadRun = run;
  log.hidden = false;
  const finish = beginWork(log, "Sending functions to the cloud", [], "Cloud run ended");
  let failed = false;
  stop.onclick = async () => {
    run.stopping = true;
    syncOffload();
    try { await api("/api/job/cancel", {method: "POST", body: {id: job}}); }
    catch (e) { run.stopping = false; showJobError(log, e.message); syncOffload(); }
  };
  syncOffload();
  try {
    await followJob(job, log, (lines, state) => {
      if (S.slug === slug && state.progress) updateWorkProgress(log, state.progress);
    }, () => S.slug === slug);
  } catch (e) { failed = true; if (S.slug === slug) showJobError(log, e.message); }
  finally {
    finish();
    if (offloadRun === run) offloadRun = null;
    if (S.slug === slug) {
      offloadEnded = {slug, text: run.stopping ? "Stopped" : failed ? "Failed" : "Ready"};
      if (offloadData) offloadData = {...offloadData, job: null, running: (offloadData.running || []).filter(name => name !== slug)};
      syncOffload();
      renderOffload();
    }
  }
}

// The Deep permuter card's own search options, so a cloud search searches the way a local one would.
function offloadSearchOptions() {
  const checked = id => Boolean($(id)?.checked), number = id => {
    const value = Number($(id)?.value);
    return $(id)?.value !== "" && Number.isInteger(value) ? value : undefined;
  };
  const options = {all_repairs: checked("deepSweepAllRepairs"), rank_candidates: checked("deepSweepRankCandidates"),
    maximum_throughput: checked("deepSweepMaximum"), compiler_profiles: number("deepSweepProfiles"),
    threads_per_function: number("deepSweepFunctionThreads"), compile_slots: number("deepSweepCompileSlots")};
  return Object.fromEntries(Object.entries(options).filter(([, value]) => value !== undefined));
}

function offloadHours() {
  const value = $("offloadHours").value.trim();
  return value === "" ? null : Number(value);
}
