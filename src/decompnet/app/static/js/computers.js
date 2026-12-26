"use strict";  // each script is strict on its own (see base.js)
/* ------------------------------------------------------------------ your other computers' projects
   The projects your other computers on the tailnet show are rows of the project list like any other (S.remote, drawn by
   sidebar.js). A click opens one here: that computer shares it, the game is copied if this computer hasn't got it, and
   from then on it is a normal project whose work is kept in step with that computer (room_peers.open_project). That can
   take minutes, so the click goes straight to the project's page (#/remote/<computer>/<room>), which shows how far it
   is and becomes the project when it's done. */
const COMPUTERS_EVERY = 30000, COMPUTERS_RETRY = 300000;  // (the longer wait: no Tailscale here)
let computersTimer = 0;
const remoteJobs = new Map();  // row -> {p, job, text, failed, stopped, log, progress, since}: being opened, or how it ended

function remoteRows(found) {
  const rows = [];
  for (const c of found?.computers || []) {
    for (const r of c.rooms) {
      if (r.joined) continue;  // its own project is in the list already
      const slug = `@${r.computer_address}/${r.room}`;
      const colour = [...slug].reduce((sum, ch) => (sum * 31 + ch.charCodeAt(0)) % 9973, 0) % PROJECT_COLOURS;
      // (a computer on an older version sends counts of functions only)
      const size = r.bytes == null ? { bytes: r.functions || 0, matched_bytes: r.matched || 0 } : {};
      rows.push({ ...r, ...size, slug, title: r.title || r.room, computer: c.name, away: !!c.away, remote: true, colour, ready: true });
    }
  }
  return rows;
}
/* This computer's projects that are joined to one of the others': slug -> the names of those computers, so that
   choosing a computer in the project list shows them too (sidebar.js). */
function joinedOn(found) {
  const on = new Map();
  for (const c of found?.computers || []) {
    for (const r of c.rooms) if (r.joined && r.project) on.set(r.project, [...(on.get(r.project) || []), c.name]);
  }
  return on;
}
const remoteBusy = (at) => !!at && !at.failed && !at.stopped;
function drawRemote() {
  S.remote = (S.remote || []).map((p) => {
    const at = remoteJobs.get(p.slug), busy = remoteBusy(at);
    return { ...p, opening: busy ? at.text : "", before: busy ? at.before : null, failed: at?.failed || "" };
  });
  renderNav();
  drawRemotePage();
}

async function loadComputers() {
  clearTimeout(computersTimer);
  let wait = COMPUTERS_EVERY;
  try {
    if (!document.hidden) {
      const found = await api("/api/collab/mine");
      S.remote = remoteRows(found);
      S.joinedOn = joinedOn(found);
      S.remoteHere = new Map(found.computers.flatMap((c) => c.rooms.filter((r) => r.joined && r.project).map((r) => [`@${r.computer_address}/${r.room}`, r.project])));
      drawRemote();
      for (const p of S.remote) if (p.job && !remoteJobs.has(p.slug)) followRemote(p, p.job);
      if (!found.tailscale && !found.computers.length) wait = COMPUTERS_RETRY;
    }
  } catch { /* the app is restarting or busy: the rows stay, and it is asked again as usual */ }
  clearTimeout(computersTimer);
  computersTimer = setTimeout(loadComputers, wait);
}

function openingText(progress) {
  if (!progress?.phase) return "Opening…";
  const share = progress.total && progress.done !== undefined ? ` ${Math.floor((100 * progress.done) / progress.total)}%` : "";
  return `${progress.phase.replace(" from your other computer", "")}…${share}`;
}
/* The projects there were when a job began (kept through a reload), so that the one it is making isn't a second row. */
function projectsBefore(job, slugs) {
  try {
    if (slugs) sessionStorage.setItem("openingRemote", JSON.stringify({ ...JSON.parse(sessionStorage.getItem("openingRemote") || "{}"), [job]: [...slugs] }));
    const known = JSON.parse(sessionStorage.getItem("openingRemote") || "{}")[job];
    return known ? new Set(known) : null;  // (another window's job: two rows until it's done)
  } catch { return null; }
}
/* Follow the job that opens a project, on its row and on its page. The project comes up by itself when it's done if the
   user is still on that page. */
async function followRemote(p, job = null) {
  const at = { p, job, text: "Opening…", failed: "", stopped: false, stopping: false, log: "", progress: null, since: Date.now(),
    before: job ? projectsBefore(job) : new Set(S.projects.map((x) => x.slug)) };
  remoteJobs.set(p.slug, at);
  drawRemote();
  try {
    if (!at.job) {
      at.job = (await api("/api/collab/open", { method: "POST", body: { computer: p.computer_address, room: p.room, merge: !!p.merge } })).job;
      projectsBefore(at.job, at.before);
    }
    paintRemoteWork(at);
    const res = await followJob(at.job, null, (log, state) => {
      at.log = log.join("\n"); at.progress = state.progress;
      if (state.t) at.since = Math.min(at.since, state.t * 1000);  // (found again after a reload)
      const text = openingText(state.progress);
      if (text !== at.text) { at.text = text; drawRemote(); }
      paintRemoteWork(at);
    });
    remoteJobs.delete(p.slug);
    S.remote = S.remote.filter((r) => r.slug !== p.slug);
    (S.joinedOn ||= new Map()).set(res.slug, [p.computer]);
    (S.remoteHere ||= new Map()).set(p.slug, res.slug);
    await loadNav();
    renderNav();
    if (remoteSlug(location.hash) === p.slug) drawRemotePage();
    else toast(`${esc(p.title)} is open.`, "match");
  } catch (e) {
    if (e.job?.state === "cancelled") at.stopped = true;
    else {
      at.failed = e.message;
      if (remoteSlug(location.hash) !== p.slug) toast(`${esc(p.title)}: ${esc(e.message)}`);
    }
    drawRemote();
  }
}
/* One project per game here: opening a ROM project of a game this computer has its own project of joins the two, which
   is asked first (on its page). */
const remoteAsks = (p) => !!p.have && p.kind !== "fork" && !p.merge;

/* The page. It is drawn again only when its state changes; while it opens, paintRemoteWork fills in the progress. */
let remoteTicker = 0;
function showRemoteProject() {
  $("remoteProject")._sig = null;
  show("remoteProject");
  drawRemotePage();
}
function drawRemotePage() {
  const slug = remoteSlug(location.hash), root = $("remoteProject");
  if (!slug || root.hidden) return;
  const at = remoteJobs.get(slug), p = at?.p || (S.remote || []).find((r) => r.slug === slug);
  const here = !at && S.remoteHere?.get(slug);
  if (here) { location.replace(`#/p/${here}`); return; }  // (replace: Back doesn't come to a page that is over)
  const state = remoteBusy(at) ? "opening" : at?.failed ? "failed" : at?.stopped ? "stopped" : p ? (remoteAsks(p) ? "ask" : "closed") : S.remoteHere ? "gone" : "looking";
  const sig = JSON.stringify([slug, state, at?.failed, p?.title, p?.computer]);
  if (root._sig === sig) return;
  root._sig = sig;
  clearInterval(remoteTicker);
  const computer = esc(p?.computer || slug.slice(1).split("/")[0].split(".")[0]);
  const chips = [p?.platform_name && `<span class="plat">${esc(p.platform_name)}</span>`, p?.game_code && `<span class="chip-s mono">${esc(p.game_code)}</span>`, `<span class="chip-s">on ${computer}</span>`];
  const body = {
    opening: `<section class="panel"><div class="pad"><h2>Opening the project…</h2>
      <p class="muted">The first time, the game is copied from ${computer} and set up on this computer, which can take several minutes. After that it opens at once. You can use the rest of the app meanwhile.</p>
      <pre class="joblog" id="remoteLog" tabindex="0" aria-label="What it is doing"></pre>
      <div class="row"><button class="ghost danger" id="remoteStop" type="button">Stop</button><span class="muted small" id="remoteElapsed"></span></div></div></section>`,
    failed: `<section class="panel"><div class="pad"><h2>Couldn't open the project</h2><p class="err-msg" role="alert">${esc(at?.failed)}</p>
      <div class="row"><button class="primary" id="remoteGo" type="button">Try again</button></div>${at?.log ? `<details><summary>What it did</summary><pre class="joblog">${esc(at.log)}</pre></details>` : ""}</div></section>`,
    stopped: `<section class="panel"><div class="pad"><h2>Stopped</h2><p class="muted">The project wasn't opened on this computer. Nothing changed on ${computer}.</p>
      <div class="row"><button class="primary" id="remoteGo" type="button">Open the project</button></div></div></section>`,
    closed: `<section class="panel"><div class="pad"><h2>This project is on ${computer}</h2><p class="muted">Open it to work on it here. The two computers keep it in step.</p>
      <div class="row"><button class="primary" id="remoteGo" type="button">Open the project</button></div></div></section>`,
    ask: `<section class="panel"><div class="pad"><h2>Join it with your project of the same game?</h2><p>This computer already has its own project of this game. Opening ${computer}'s joins the two: they become one project kept in step on both computers.</p>
      <p class="muted">Your matches and best attempts here are sent to ${computer}, which checks each one, and its work comes here. Names and headers follow ${computer}'s.</p>
      <div class="row"><button class="primary" id="remoteMerge" type="button">Join the two projects</button><a class="ghost" href="#/p/${esc(p?.have)}">Keep them separate and open mine</a></div></div></section>`,
    gone: `<section class="panel"><div class="pad"><h2>${computer} isn't showing this project right now</h2><p class="muted">Check that decompdecomp is open there and sharing its projects. This page looks again by itself.</p></div></section>`,
    looking: `<section class="panel"><div class="pad"><h2 role="status">Looking for ${computer}…</h2><div class="workbar" role="progressbar" aria-label="Looking for ${computer}"><i></i></div></div></section>`,
  }[state];
  root.innerHTML = `<header class="phead"><div class="ph-row"><div class="ph-title"><div class="ph-chips">${chips.filter(Boolean).join("")}</div><div class="ph-name"><h1>${esc(p?.title || slug.split("/")[1])}</h1></div></div></div></header>${body}`;
  const go = root.querySelector("#remoteGo"), merge = root.querySelector("#remoteMerge");
  if (go) go.onclick = () => followRemote(p);
  if (merge) merge.onclick = () => followRemote({ ...p, merge: true });
  if (state !== "opening") return;
  beginWork($("remoteLog"), `Asking ${p.computer} for the project`);
  $("remoteStop").onclick = () => { at.stopping = true; paintRemoteWork(at); stopRemote(at); };
  paintRemoteWork(at);
  remoteTicker = setInterval(() => { if (root.hidden) clearInterval(remoteTicker); else paintRemoteElapsed(at); }, 1000);
}
function paintRemoteElapsed(at) {
  const el = $("remoteElapsed"), s = Math.max(0, Math.floor((Date.now() - at.since) / 1000));
  if (el) el.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")} so far`;  // moving: it hasn't hung
}
function paintRemoteWork(at) {
  const log = $("remoteLog"), stop = $("remoteStop");
  if (!log || remoteSlug(location.hash) !== at.p.slug) return;
  const follow = log.scrollHeight - log.clientHeight - log.scrollTop < 32;
  if (log.textContent !== at.log) { log.textContent = at.log; if (follow) log.scrollTop = log.scrollHeight; }
  log.hidden = !at.log;
  updateWorkProgress(log, at.progress);
  stop.disabled = at.stopping || !at.job;  // (there is nothing to stop until the app has the job)
  stop.textContent = at.stopping ? "Stopping…" : "Stop";
  paintRemoteElapsed(at);
}
async function stopRemote(at) {
  try { await api("/api/job/cancel", { method: "POST", body: { id: at.job } }); }
  catch (e) { at.stopping = false; paintRemoteWork(at); toast(esc(e.message)); }
}
$("navProjects").addEventListener("click", (event) => {
  const slug = event.target.closest?.("[data-slug]")?.dataset.slug;
  const p = slug?.startsWith("@") && (S.remote || []).find((r) => r.slug === slug);
  if (!p) return;
  const at = remoteJobs.get(slug);  // the row's link then shows its page; one that failed or was stopped is tried again
  if (!remoteBusy(at) && (at || !remoteAsks(p))) followRemote(at?.p || p);
});
loadComputers();

/* "Let my other computers see my projects": the switch on this computer, in the Lend computers page. Off by default:
   with it on, a computer signed in to the same Tailscale account lists all of this one's projects and can open any of
   them as a room (collab.host_app: /collab/mine, /collab/share). */
async function renderOwnProjects() {
  const root = $("ownProjectsPanel");
  if (!root) return;
  let state;
  try { state = await api("/api/collab/own"); } catch { return; }
  if (!root.isConnected) return;
  root.innerHTML = `<details class="panel settings-disclosure"><summary class="panel-head"><h2>Projects on your other computers</h2>
    <span class="disclosure-context muted small">${state.enabled ? "this computer's projects are visible to them" : ""}</span></summary><div class="pad">
    <p class="muted small">Let your other computers on this Tailscale account see all of this computer's projects in their own project list, and open any of them with one click: matchers and the Deep Permuter then run on that computer's processors, while this one checks every match. Only computers signed in to your own Tailscale account can; nothing is sent until one opens a project, and a computer never gets the game unless it asks for that project.</p>
    ${state.tailscale ? "" : `<p class="small muted">Tailscale isn't running on this computer.</p>`}
    <div class="row"><button type="button" class="${state.enabled ? "" : "primary "}small-btn" id="ownToggle"${state.tailscale || state.enabled ? "" : " disabled"}>${state.enabled ? "Stop showing my projects" : "Show my projects to my computers"}</button></div>
    <div class="small muted" id="ownOthers" aria-live="polite">Looking for your other computers…</div>
    <pre id="ownLog" class="joblog" hidden></pre></div></details>`;
  api("/api/collab/mine").then((found) => {  // why a computer's projects aren't in the list, where the switch is
    const lines = [...found.computers.map((c) => `${esc(c.name)}: ${plural(c.rooms.length, "project")} in your list${c.away ? " (not answering right now)" : ""}`),
      ...found.quiet.map((c) => `${esc(c.name)}: ${c.answered ? "isn't showing its projects; turn this on there too" : "didn't answer; open decompdecomp there and update it"}`)];
    if ($("ownOthers")) $("ownOthers").innerHTML = lines.join("<br>") || (found.tailscale ? "None of your other computers is online on Tailscale." : "");
  }, (e) => { if ($("ownOthers")) $("ownOthers").textContent = e.message; });
  const open = root._open; if (open) root.querySelector("details").open = true;
  root.querySelector("details").ontoggle = (e) => { root._open = e.target.open; };
  $("ownToggle").onclick = async () => {
    const log = $("ownLog"); log.hidden = false; showJobError(log, "");
    const finish = beginWork(log, state.enabled ? "Stopping" : "Opening this computer to your others", [$("ownToggle")], "Done.");
    try { await api("/api/collab/own", { method: "POST", body: { enabled: !state.enabled } }); await renderOwnProjects(); }
    catch (e) { showJobError(log, e.message); } finally { finish(); }
  };
}
