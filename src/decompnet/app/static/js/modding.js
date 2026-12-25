/* The Modding tab: a project's mods (app/mods.py, docs/MODDING.md). A mod is a folder of C in N64Recomp's mod format;
   the tab lists them with what each does to the game and what stops it, edits their files, exports one as a zip to
   share, and plays the game with the enabled ones built in.

   One view per project: every response is dropped when the user has moved to another project or tab since it was
   asked for (`modsCurrent`), and a click is acknowledged before its request goes out (`modsBusy`). */
const modsViews = new Map();  // slug -> the token of its latest load
const modsOpen = new Map();   // slug -> {id, folder, name}: the mod and file open in the editor
const modsSort = { key: "kind", descending: false };
let modsWorking = false, modsPlayJob = null, modsBuildJob = null, modsData = null, modsDetail = null;

const modsCurrent = (slug, token) => S.slug === slug && S.tab === "modding" && modsViews.get(slug) === token;
const modsControls = () => [...document.querySelectorAll('[data-pane="modding"] button, [data-pane="modding"] input, [data-pane="modding"] textarea')];

/* Run one action with the tab's controls held: `status` says what is happening at once, then the outcome or the
   error, which stays until the next action. Returns what `work` returned, or undefined when it failed. */
async function modsBusy(status, label, work) {
  if (modsWorking) return undefined;
  modsWorking = true;
  const controls = modsControls().filter((control) => !control.disabled && !["modsStop", "modsBuildStop"].includes(control.id));
  controls.forEach((control) => { control.disabled = true; });
  status.dataset.state = "running"; status.textContent = `${label}…`;
  try {
    const result = await work();
    status.dataset.state = ""; status.textContent = "";
    return result === undefined ? true : result;
  } catch (error) {
    status.dataset.state = "error"; status.textContent = error.message;
    return undefined;
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    modsWorking = false;
  }
}

function modsCapabilityText(data) {
  const ways = [];
  if (data.build) ways.push(`A mod's ⋮ menu builds it for ${data.recomp}'s mod loader (the file a recompiled port loads), or exports its source with this game's reference symbols.`);
  else if (data.recomp) ways.push(`Export builds for ${data.recomp}'s mod loader, with this game's reference symbols.`);
  else ways.push(`${data.console} games have no recompiler with a mod loader here yet, so a mod's export is its source alone.`);
  if (data.play) ways.push("Play with mods builds the enabled mods into the port.");
  else ways.push("This project has no port to play yet: export the modded source for the decomp's own build.");
  return ways.join(" ");
}

function modsListHtml(data) {
  if (!data.mods.length) return '<p class="muted">No mods yet. Create one below, or import one someone shared.</p>';
  return data.mods.map((mod) => {
    const id = esc(mod.id), changes = mod.uses.filter((use) => ["patch", "hook", "hook_return"].includes(use.kind));
    const summary = changes.length ? `${changes.length} change${changes.length === 1 ? "" : "s"} to the game` : "Changes nothing in the game yet";
    const state = mod.problems.length
      ? `<button type="button" class="chip-s warn" data-mod-problems="${id}">${mod.problems.length} problem${mod.problems.length === 1 ? "" : "s"}</button>`
      : '<span class="chip-s">Checks pass</span>';
    return `<div class="mods-row" data-mod-row="${id}">
      <label class="mods-toggle" title="Build this mod into the game (Play with mods, and the modded source)"><input type="checkbox" data-mod-enable="${id}" ${mod.enabled ? "checked" : ""}> On</label>
      <div class="mods-about"><b>${esc(mod.display_name)}</b> <span class="mono dim">${id} · ${esc(mod.version)}</span>
        <div class="small muted">${esc(mod.short_description || summary)}${mod.short_description ? ` · ${summary}` : ""}</div></div>
      ${state}
      <button type="button" class="ghost small-btn" data-mod-edit="${id}">Edit</button>
      <details class="agent-menu"><summary aria-label="More actions for ${esc(mod.display_name)}" title="Export and delete">⋮</summary><div class="agent-menu-items">
        ${data.build ? `<button type="button" data-mod-build="${id}"${modsBuildJob ? " disabled" : ""}>Build for ${esc(data.recomp)} (.nrm)</button>` : ""}
        <button type="button" data-mod-export="${id}" data-kind="recomp">Export to share (source zip)</button>
        <button type="button" data-mod-export="${id}" data-kind="native">Export modded game source</button>
        <button type="button" data-mod-delete="${id}" class="agent-menu-reset">Delete mod…</button>
      </div></details>
    </div>`;
  }).join("");
}

/* What a mod does, one row per use of the API; headings sort it. */
function modsUsesHtml(uses) {
  if (!uses.length) return '<p class="muted small">This mod uses none of the API yet: mark a function with RECOMP_PATCH or RECOMP_HOOK("name").</p>';
  const headings = [["kind", "What"], ["target", "Game function or event"], ["function", "Mod function"], ["file", "Where"]];
  const value = (use, key) => key === "file" ? `${use.file}:${String(use.line).padStart(6, "0")}` : key === "kind" ? use.about : String(use[key] || "");
  const rows = uses.map((use, index) => ({ use, index })).sort((a, b) => {
    const order = value(a.use, modsSort.key).localeCompare(value(b.use, modsSort.key), undefined, { numeric: true }) || a.index - b.index;
    return modsSort.descending ? -order : order;
  });
  const head = headings.map(([key, label]) => `<th scope="col" aria-sort="${modsSort.key === key ? (modsSort.descending ? "descending" : "ascending") : "none"}"><button type="button" class="table-sort" data-mods-sort="${key}">${label}<span aria-hidden="true">${modsSort.key === key ? (modsSort.descending ? " ↓" : " ↑") : " ↕"}</span></button></th>`).join("");
  const target = (use) => use.known
    ? `<button type="button" class="link mono" data-mod-fn="${esc(use.target)}">${esc(use.target)}</button>${use.has_c ? "" : ' <span class="chip-s warn" title="No matched C in this project yet: a patch still works, a hook built into the decomp does not">no C yet</span>'}`
    : `<span class="mono">${esc(use.mod && use.kind !== "event" ? `${use.mod}: ` : "")}${esc(use.target)}</span>`;
  return `<div class="compiler-table"><table><thead><tr>${head}</tr></thead><tbody>${rows.map(({ use }) =>
    `<tr><td>${esc(use.about)}</td><td>${target(use)}</td><td class="mono">${esc(use.function)}</td><td class="mono dim">${esc(use.file)}:${use.line}</td></tr>`).join("")}</tbody></table></div>`;
}

function modsProblemsHtml(problems) {
  return problems.length ? `<ul class="mods-problems">${problems.map((problem) => `<li>${esc(problem)}</li>`).join("")}</ul>` : "";
}

function renderModsEditorChecks() {
  const open = modsOpen.get(S.slug), mod = open && modsData?.mods.find((item) => item.id === open.id);
  if (!mod) return;
  $("modEditorProblem").innerHTML = mod.problems.length
    ? `Not built into the game until these are fixed:${modsProblemsHtml(mod.problems)}` : "";
  $("modUses").innerHTML = modsUsesHtml(mod.uses);
  $("modUses").querySelectorAll("[data-mods-sort]").forEach((button) => button.onclick = () => {
    modsSort.descending = modsSort.key === button.dataset.modsSort ? !modsSort.descending : false;
    modsSort.key = button.dataset.modsSort;
    renderModsEditorChecks();
  });
  $("modUses").querySelectorAll("[data-mod-fn]").forEach((button) => button.onclick = () => openFn(button.dataset.modFn));
}

function renderModsFiles() {
  const open = modsOpen.get(S.slug);
  if (!open || !modsDetail) return;
  const files = [...Object.keys(modsDetail.files.src).map((name) => ["src", name]), ...Object.keys(modsDetail.files.include).map((name) => ["include", name])];
  $("modFiles").innerHTML = files.map(([folder, name]) => `<button type="button" role="tab" class="tab${open.folder === folder && open.name === name ? " on" : ""}" aria-selected="${open.folder === folder && open.name === name}" data-mod-file="${esc(folder)}/${esc(name)}">${esc(folder)}/${esc(name)}</button>`).join("");
  $("modFiles").querySelectorAll("[data-mod-file]").forEach((button) => button.onclick = () => {
    if (!modsLeaveFile()) return;
    const [folder, name] = button.dataset.modFile.split("/");
    Object.assign(open, { folder, name });
    showModsFile();
  });
}

const modsDirty = () => {
  const open = modsOpen.get(S.slug);
  return !!(open && modsDetail && !$("modEditor").hidden && $("modSource").value !== (modsDetail.files[open.folder]?.[open.name] ?? ""));
};
const modsLeaveFile = () => !modsDirty() || confirm("This file has changes that aren't saved. Leave them?");

function showModsFile() {
  const open = modsOpen.get(S.slug);
  $("modSource").value = modsDetail.files[open.folder]?.[open.name] ?? "";
  $("modDeleteFile").hidden = open.folder === "src" && Object.keys(modsDetail.files.src).length <= 1;
  renderModsFiles();
}

async function openModsEditor(slug, id, keep = null) {
  const token = modsViews.get(slug);
  const detail = await api(`/api/mods?slug=${encodeURIComponent(slug)}&id=${encodeURIComponent(id)}`);
  if (!modsCurrent(slug, token)) return;
  modsDetail = detail;
  const first = Object.keys(detail.files.src)[0];
  const open = keep && detail.files[keep.folder]?.[keep.name] !== undefined ? keep : { folder: "src", name: first || "main.c" };
  modsOpen.set(slug, { id, folder: open.folder, name: open.name });
  $("modEditor").hidden = false;
  $("modEditorTitle").textContent = `${detail.manifest.display_name || id} (${id})`;
  const m = detail.manifest;
  $("modName").value = m.display_name; $("modVersion").value = m.version; $("modShort").value = m.short_description;
  $("modDescription").value = m.description; $("modAuthors").value = m.authors.join(", "); $("modGameId").value = m.game_id;
  $("modDependencies").value = m.dependencies.join(", ");
  $("modEditorStatus").textContent = ""; $("modEditorStatus").dataset.state = "";
  showModsFile();
  renderModsEditorChecks();
}

function closeModsEditor() {
  modsOpen.delete(S.slug); modsDetail = null;
  $("modEditor").hidden = true;
}

async function refreshMods(slug) {
  const token = modsViews.get(slug);
  const data = await api(`/api/mods?slug=${encodeURIComponent(slug)}`);
  if (!modsCurrent(slug, token)) return null;
  modsData = data;
  const on = data.mods.filter((mod) => mod.enabled), blocked = on.filter((mod) => mod.problems.length);
  $("modsContext").textContent = data.mods.length ? `${data.mods.length} mod${data.mods.length === 1 ? "" : "s"} · ${on.length} on` : "";
  $("modsCapabilities").textContent = modsCapabilityText(data);
  $("modsList").innerHTML = modsListHtml(data) + (data.notes.length ? `<ul class="mods-problems muted small">${data.notes.map((note) => `<li>${esc(note)}</li>`).join("")}</ul>` : "");
  $("modsPlay").hidden = !data.play;
  $("modsPlay").disabled = modsWorking || !!modsPlayJob || !on.length || !!blocked.length;
  $("modsPlay").title = !on.length ? "Turn on a mod first" : blocked.length ? `Fix ${blocked[0].display_name}'s problems, or turn it off` : "";
  wireModsList(slug);
  renderModsEditorChecks();
  return data;
}

function wireModsList(slug) {
  const list = $("modsList"), outcome = $("modsOutcome");
  const done = (button) => { const menu = button.closest("details"); if (menu) { menu.open = false; menu.querySelector("summary").focus(); } };
  list.querySelectorAll("[data-mod-enable]").forEach((box) => box.onchange = async () => {
    const on = box.checked;
    const ok = await modsBusy(outcome, on ? "Turning the mod on" : "Turning the mod off", () =>
      api("/api/mods", { method: "POST", body: { slug, action: "enable", id: box.dataset.modEnable, on } }));
    if (ok === undefined) box.checked = !on;
    if (S.slug === slug) await refreshMods(slug).catch(() => {});
  });
  list.querySelectorAll("[data-mod-edit]").forEach((button) => button.onclick = async () => {
    if (!modsLeaveFile()) return;
    await modsBusy(outcome, "Opening the mod", () => openModsEditor(slug, button.dataset.modEdit));
    if (!$("modEditor").hidden) $("modEditor").scrollIntoView({ block: "nearest" });
  });
  list.querySelectorAll("[data-mod-problems]").forEach((button) => button.onclick = () => {
    const mod = modsData.mods.find((item) => item.id === button.dataset.modProblems);
    dialog(`${mod.display_name}: what stops it`, `<p>A mod with a problem is left out of the build whole, so the game never runs with half of one.</p>${modsProblemsHtml(mod.problems)}`);
  });
  list.querySelectorAll("[data-mod-export]").forEach((button) => button.onclick = async () => {
    done(button);
    const kind = button.dataset.kind;
    const result = await modsBusy(outcome, kind === "native" ? "Applying the mods to the game's source" : "Packing the mod", () =>
      api("/api/mods", { method: "POST", body: { slug, action: "export", id: button.dataset.modExport, kind } }));
    if (result && result.path) {
      outcome.textContent = kind === "native"
        ? `Saved ${result.path}: ${result.changed.length} game source file${result.changed.length === 1 ? "" : "s"} changed, with the mods' own C beside them.`
        : `Saved ${result.path}${result.symbols ? ", with this game's reference symbols for the recompiler's mod tool" : ""}. Anyone with this game's project can import it.`;
    }
  });
  list.querySelectorAll("[data-mod-build]").forEach((button) => button.onclick = () => {
    done(button);
    const id = button.dataset.modBuild;
    followModsBuild(slug, () => api("/api/mods", { method: "POST", body: { slug, action: "build", id } }));
  });
  list.querySelectorAll("[data-mod-delete]").forEach((button) => button.onclick = async () => {
    done(button);
    const id = button.dataset.modDelete;
    if (!confirm(`Delete the mod ${id} and its files? This can't be undone.`)) return;
    const ok = await modsBusy(outcome, "Deleting the mod", () => api("/api/mods", { method: "POST", body: { slug, action: "delete", id } }));
    if (ok !== undefined && modsOpen.get(slug)?.id === id) closeModsEditor();
    if (S.slug === slug) await refreshMods(slug).catch(() => {});
  });
}

/* Follow the build of one mod for the recompiler's mod loader, from this click or one found running when the tab
   opened. The first build installs the pinned compiler and mod tool, which is most of a minute. */
async function followModsBuild(slug, start) {
  if (modsBuildJob) return;
  const log = $("modsBuildLog"), stop = $("modsBuildStop"), token = modsViews.get(slug);
  modsBuildJob = "starting";
  const buttons = () => document.querySelectorAll("[data-mod-build]");
  buttons().forEach((button) => { button.disabled = true; });
  log.hidden = false; log.textContent = "";
  showJobError(log, "");
  const finish = beginWork(log, "Building the mod", [], "Built.");
  stop.hidden = false; stop.disabled = true; stop.textContent = "Stop";
  try {
    let result = await start();
    if (result.job) {
      modsBuildJob = result.job; stop.disabled = false;
      result = await followJob(result.job, log, null, () => modsCurrent(slug, token));
    }
    if (result && result.path) log.append(`\nSaved ${result.path}: put it in the mods folder of a ${result.recomp} port of this game.`);
  } catch (error) {
    if (modsCurrent(slug, token)) showJobError(log, error.message);
  } finally {
    finish();
    modsBuildJob = null;
    if (modsCurrent(slug, token)) { stop.hidden = true; buttons().forEach((button) => { button.disabled = false; }); }
  }
}

/* Follow a build of the game with its mods, from this click or one found running when the tab opened. */
async function followModsPlay(slug, start) {
  if (modsPlayJob) return;
  const log = $("modsLog"), stop = $("modsStop"), token = modsViews.get(slug);
  modsPlayJob = "starting";
  $("modsPlay").disabled = true;
  log.hidden = false; log.textContent = "";
  showJobError(log, "");
  const finish = beginWork(log, "Building the game with its mods", [], "Playing.");
  stop.hidden = false; stop.disabled = false; stop.textContent = "Stop";
  let playing = false;
  try {
    let result = await start();
    if (result.job) { modsPlayJob = result.job; result = await followJob(result.job, log, null, () => modsCurrent(slug, token)); }
    if (result && result.url) {
      const link = document.createElement("a");
      link.href = result.url; link.target = "_blank"; link.rel = "noopener"; link.textContent = result.url;
      if (result.window) log.append("\nThe modded game opened in its own window; closing it stops the game. Or play in the browser at ", link, ".");
      else { log.append("\nThe modded game runs at ", link, "."); if (!result.attached) window.open(result.url, "_blank", "noopener"); }
      playing = true;
    }
  } catch (error) {
    if (modsCurrent(slug, token)) showJobError(log, error.message);
  } finally {
    finish();
    modsPlayJob = null;
    if (modsCurrent(slug, token)) {
      stop.hidden = !playing;
      if (modsData) $("modsPlay").disabled = playing || !modsData.mods.some((mod) => mod.enabled) || modsData.mods.some((mod) => mod.enabled && mod.problems.length);
    }
  }
}

async function loadMods(slug) {
  const token = {};
  modsViews.set(slug, token);
  modsData = null;
  const outcome = $("modsOutcome");
  outcome.textContent = ""; outcome.dataset.state = "";
  $("modsList").innerHTML = '<p class="muted">Loading mods…</p>';
  $("modsStop").hidden = true; $("modsPlay").hidden = true;
  if (!modsBuildJob) { $("modsBuildStop").hidden = true; $("modsBuildLog").hidden = true; }
  const open = modsOpen.get(slug);
  if (!open) $("modEditor").hidden = true;
  let data;
  try {
    data = await refreshMods(slug);
    if (!data) return;
    if (open && data.mods.some((mod) => mod.id === open.id)) await openModsEditor(slug, open.id, open);
    else closeModsEditor();
  } catch (error) {
    if (modsCurrent(slug, token)) { $("modsList").innerHTML = ""; outcome.dataset.state = "error"; outcome.textContent = error.message; }
    return;
  }
  // A game already building or running with its mods (another window, or this tab before the user left it).
  if (data.build_job && !modsBuildJob) followModsBuild(slug, async () => ({ job: data.build_job }));
  if (data.job && !modsPlayJob) followModsPlay(slug, async () => ({ job: data.job }));
  else if (data.playing?.mods && !modsPlayJob) {
    const log = $("modsLog");
    log.hidden = false; log.textContent = `The modded game is running at ${data.playing.url}.`;
    $("modsStop").hidden = false; $("modsStop").disabled = false; $("modsStop").textContent = "Stop";
    $("modsPlay").disabled = true;
  }
}

$("modsPlay").onclick = () => {
  const slug = S.slug;
  followModsPlay(slug, () => api("/api/play", { method: "POST", body: { slug, mods: true } }));
};
$("modsStop").onclick = async () => {
  const slug = S.slug, stop = $("modsStop"), log = $("modsLog");
  stop.disabled = true; stop.textContent = "Stopping…";
  try {
    if (modsPlayJob && modsPlayJob !== "starting") await api("/api/job/cancel", { method: "POST", body: { id: modsPlayJob } }).catch(() => {});
    await api("/api/play", { method: "POST", body: { slug, stop: true } });
    if (S.slug === slug) { stop.hidden = true; if (log._workStatus) log._workStatus.textContent = "Stopped."; await refreshMods(slug).catch(() => {}); }
  } catch (error) { showJobError(log, error.message); }
  finally { stop.disabled = false; stop.textContent = "Stop"; }
};
$("modsBuildStop").onclick = async () => {
  const stop = $("modsBuildStop"), log = $("modsBuildLog");
  if (!modsBuildJob || modsBuildJob === "starting") return;
  stop.disabled = true; stop.textContent = "Stopping…";
  try { await api("/api/job/cancel", { method: "POST", body: { id: modsBuildJob } }); }
  catch (error) { showJobError(log, error.message); stop.disabled = false; stop.textContent = "Stop"; }
};
$("modsImport").onclick = async () => {
  const slug = S.slug, outcome = $("modsOutcome");
  const result = await modsBusy(outcome, "Choosing a mod's zip", async () => {
    const { path } = await api("/api/pick", { method: "POST", body: { kind: "file", title: "A shared mod (.zip)" } });
    if (!path) return null;
    outcome.textContent = "Importing the mod…";
    return api("/api/mods", { method: "POST", body: { slug, action: "import", path } });
  });
  if (S.slug !== slug) return;
  if (result && result.id) { await refreshMods(slug).catch(() => {}); outcome.textContent = `Imported ${result.id}. It is off until you turn it on.`; }
};
$("modCreate").onclick = async () => {
  const slug = S.slug, status = $("modNewStatus"), id = $("modNewId").value.trim();
  const result = await modsBusy(status, "Creating the mod", () => api("/api/mods", { method: "POST", body: {
    slug, action: "create", id, display_name: $("modNewName").value, short_description: $("modNewShort").value, authors: $("modNewAuthors").value } }));
  if (!result || S.slug !== slug) return;
  for (const field of ["modNewId", "modNewName", "modNewShort"]) $(field).value = "";
  $("modNewPanel").open = false;
  await refreshMods(slug).catch(() => {});
  await openModsEditor(slug, result.id).catch(() => {});
  $("modEditor").scrollIntoView({ block: "nearest" });
};
$("modSave").onclick = async () => {
  const slug = S.slug, open = modsOpen.get(slug), status = $("modEditorStatus"), text = $("modSource").value;
  if (!open) return;
  const ok = await modsBusy(status, "Saving and checking", async () => {
    await api("/api/mods", { method: "POST", body: { slug, action: "save", id: open.id, folder: open.folder, name: open.name, text } });
    if (modsDetail && modsOpen.get(slug) === open) modsDetail.files[open.folder][open.name] = text;
    if (S.slug === slug) await refreshMods(slug);
  });
  if (ok !== undefined && S.slug === slug) {
    const mod = modsData?.mods.find((item) => item.id === open.id);
    status.textContent = mod?.problems.length ? `Saved. ${mod.problems.length} problem${mod.problems.length === 1 ? "" : "s"} to fix, listed above the files.` : "Saved. Checks pass.";
  }
};
$("modSaveDetails").onclick = async () => {
  const slug = S.slug, open = modsOpen.get(slug), status = $("modEditorStatus");
  if (!open) return;
  const manifest = { display_name: $("modName").value, version: $("modVersion").value, short_description: $("modShort").value,
    description: $("modDescription").value, authors: $("modAuthors").value, game_id: $("modGameId").value, dependencies: $("modDependencies").value };
  const ok = await modsBusy(status, "Saving the details", () => api("/api/mods", { method: "POST", body: { slug, action: "save", id: open.id, manifest } }));
  if (ok !== undefined && S.slug === slug) { await refreshMods(slug).catch(() => {}); status.textContent = "Details saved."; $("modEditorTitle").textContent = `${manifest.display_name || open.id} (${open.id})`; }
};
$("modNewFile").onclick = async () => {
  const slug = S.slug, open = modsOpen.get(slug), status = $("modEditorStatus");
  if (!open || !modsLeaveFile()) return;
  const name = (prompt("The new file's name: a .c file is compiled into the mod, a .h file is a header its files include.", "extra.c") || "").trim();
  if (!name) return;
  const folder = name.endsWith(".h") ? "include" : "src";
  const ok = await modsBusy(status, "Adding the file", () => {
    if (modsDetail.files[folder]?.[name] !== undefined) throw new Error(`This mod already has ${folder}/${name}.`);
    return api("/api/mods", { method: "POST", body: { slug, action: "save", id: open.id, folder, name, text: folder === "src" ? '#include "modding.h"\n' : "" } });
  });
  if (ok !== undefined && S.slug === slug) await openModsEditor(slug, open.id, { folder, name }).catch(() => {});
};
$("modDeleteFile").onclick = async () => {
  const slug = S.slug, open = modsOpen.get(slug), status = $("modEditorStatus");
  if (!open || !confirm(`Delete ${open.folder}/${open.name} from this mod? This can't be undone.`)) return;
  const ok = await modsBusy(status, "Deleting the file", () => api("/api/mods", { method: "POST", body: { slug, action: "delete", id: open.id, folder: open.folder, name: open.name } }));
  if (ok !== undefined && S.slug === slug) { await openModsEditor(slug, open.id).catch(() => {}); await refreshMods(slug).catch(() => {}); }
};
$("modEditorClose").onclick = () => { if (modsLeaveFile()) closeModsEditor(); };
