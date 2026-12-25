"use strict";  // each script is strict on its own (see base.js)
/* The Folder Map: the function map's squares in the colour of the top folder each function is in, to see whether
   functions with a similar purpose sit near each other in the ROM. A ROM function's folder is the one it was filed in
   (app/source_folders.py); a project-mode function's is its source file's. The colours are the top folders only (a
   game has 60 folders with their subfolders, too many to tell apart), and a click on one in the legend leaves only
   its squares lit, which also tells apart two folders that share a colour. */
let folderSlug = null, folderPick = null;  // the picked top folder ("": those in none), null: every folder
let folderIndex = new Map();               // top folder -> its colour, kept while the project is open
let folderRoot = [];                       // the folders every source file of a project-mode game is under

function unitFolders(unit) { return (unit || "").split(/[\\/]/).slice(0, -1).filter(Boolean); }
function commonFolders(paths) {
  if (!paths.length) return [];
  let root = paths[0];
  let deepest = 0;
  for (const p of paths) {
    deepest = Math.max(deepest, p.length);
    let n = 0;
    while (n < root.length && n < p.length && root[n] === p[n]) n++;
    root = root.slice(0, n);
  }
  return root.slice(0, Math.max(0, deepest - 1));  // (all in one folder: that folder keeps its name)
}
/* The parts of a function's folder; none when it's in no folder. */
function functionFolders(f) {
  return S.ov?.kind === "fork" ? unitFolders(f.unit).slice(folderRoot.length) : (f.folder || "").split("/").filter(Boolean);
}
const topFolder = (f) => functionFolders(f)[0] || "";

function folderKinds() {
  if (folderSlug !== S.slug) { folderSlug = S.slug; folderPick = null; folderIndex = new Map(); }
  folderRoot = S.ov?.kind === "fork" ? commonFolders(S.map.map((f) => unitFolders(f.unit)).filter((p) => p.length)) : [];
  const n = new Map();
  for (const f of S.map) { const k = topFolder(f); n.set(k, (n.get(k) || 0) + 1); }
  const kinds = [...n.entries()].sort((a, b) => !a[0] - !b[0] || b[1] - a[1] || (a[0] < b[0] ? -1 : 1));  // in none: last
  // a folder keeps its colour while agents file more functions: a new one takes the next
  for (const [k] of kinds) if (k && !folderIndex.has(k)) folderIndex.set(k, folderIndex.size % FOLDER_COLORS.length);
  if (folderPick != null && !n.has(folderPick)) { folderPick = null; mapChanged(); }
  return kinds;
}

function folderCell(f) {
  const k = topFolder(f), lit = folderPick == null || folderPick === k;
  if (!k) return [colors.open, folderPick === "" ? 1 : lit ? 0.25 : 0.1];
  return [colors.folder[folderIndex.get(k) ?? 0], lit ? 1 : 0.12];
}

/* How a folder's functions lie along the map: in how many unbroken groups, and the longest one. */
function folderGroups(folder) {
  let groups = 0, longest = 0, run = 0;
  for (const f of S.map) {
    if (topFolder(f) !== folder) { run = 0; continue; }
    if (!run) groups++;
    longest = Math.max(longest, ++run);
  }
  return { groups, longest };
}

function folderNote(kinds) {
  const fork = S.ov?.kind === "fork", order = fork ? "map" : "ROM";
  const count = new Map(kinds).get(folderPick);
  if (folderPick != null) {
    const { groups, longest } = folderGroups(folderPick);
    const inside = new Map();
    if (folderPick) for (const f of S.map) {
      const [top, ...rest] = functionFolders(f);
      if (top === folderPick && rest.length) inside.set(rest.join("/"), (inside.get(rest.join("/")) || 0) + 1);
    }
    const subs = [...inside].sort((a, b) => b[1] - a[1]).map(([k, n]) => `${esc(k)} (${n.toLocaleString()})`).join(", ");
    const name = folderPick ? `<b>${esc([...(fork ? folderRoot : ["src"]), folderPick].join("/"))}/</b>` : "<b>Not in a folder</b>";
    return `${name}: ${plural(count, "function")} in ${plural(groups, "separate group")} along the ${order}, the longest ${longest.toLocaleString()} in a row.`
      + (subs ? ` Subfolders: ${subs}.` : "") + " Click it again to show every folder.";
  }
  if (!folderIndex.size) return fork ? "This project's source files aren't in folders."
    : "No function is filed in a folder yet. Set one with the Source folder button on a function's page, or add a File polished functions helper.";
  return `Each square in the colour of the top folder ${fork ? "its source file is in" : "its function is filed in"}. Click a folder to light only its functions.`
    + (folderIndex.size > FOLDER_COLORS.length ? " With this many folders some share a colour." : "");
}

function renderFolderView() {
  const kinds = folderKinds(), legend = $("mapLegend"), note = $("mapCompilerNote");
  const html = kinds.map(([k, n]) => `<button type="button" class="legend-pick" data-folder="${esc(k)}" aria-pressed="${folderPick === k}"><i class="sw"></i>${k ? esc(k) : "not in a folder"} (${n.toLocaleString()})</button>`).join("");
  // only when it changed (a poll would take the focus off a folder), and not when another map's legend took its place
  if (legend._folders !== html || !legend.querySelector("[data-folder]")) {
    const focused = legend.contains(document.activeElement) ? document.activeElement.dataset.folder : null;
    legend.innerHTML = html;
    legend._folders = html;
    // the page's CSP refuses inline style attributes: the swatches get their colour through the DOM
    legend.querySelectorAll("[data-folder]").forEach((b) => {
      const k = b.dataset.folder, sw = b.querySelector(".sw");
      if (k) sw.style.background = `var(${FOLDER_COLORS[folderIndex.get(k)]})`;
      else { sw.classList.add("open"); sw.style.opacity = "0.3"; }
      if (k === focused) b.focus();
    });
  }
  setHtml(note, folderNote(kinds));
  note.hidden = false;
}

$("mapLegend").addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-folder]");
  if (!b || S.mapView !== "folder") return;
  folderPick = folderPick === b.dataset.folder ? null : b.dataset.folder;
  renderFolderView(); mapChanged(); drawMap();
});
