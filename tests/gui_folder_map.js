// The Folder Map: squares coloured by the top folder each function is in, a legend that lights one folder, and how a
// folder's functions lie along the ROM (map-folders.js). No browser, no game data.
"use strict";
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), assert = require("node:assert/strict");
const js = path.join(__dirname, "..", "src", "decompnet", "app", "static", "js");
const buttons = () => ({ dataset: {}, querySelector: () => ({ style: {}, classList: { add() {} } }), focus() {} });
let click = null, redraws = 0;
const legend = { innerHTML: "", contains: () => false, querySelector: () => null, addEventListener: (_, f) => { click = f; },
  querySelectorAll: () => [...legend.innerHTML.matchAll(/data-folder="([^"]*)"/g)].map((m) => ({ ...buttons(), dataset: { folder: m[1] } })) };
const note = { innerHTML: "", hidden: true };
const c = { S: { slug: "g", ov: { kind: "rom" }, mapView: "folder", map: [] }, document: { activeElement: null }, Map, Math, Array, Object,
  $: (id) => (id === "mapLegend" ? legend : note), mapChanged: () => redraws++, drawMap() {},
  FOLDER_COLORS: Array.from({ length: 24 }, (_, i) => `--folder-${i}`),
  colors: { open: "open", folder: Array.from({ length: 24 }, (_, i) => `c${i}`) } };
vm.createContext(c);
const base = fs.readFileSync(path.join(js, "base.js"), "utf8");
for (const name of ["setHtml", "esc", "plural"]) vm.runInContext(base.match(new RegExp(`^const ${name} = .*$`, "m"))[0], c);
vm.runInContext(fs.readFileSync(path.join(js, "map-folders.js"), "utf8"), c);
const pick = (folder) => click({ target: { closest: () => ({ dataset: { folder } }) } });
const legendText = () => [...legend.innerHTML.matchAll(/<\/i>([^<]*)<\/button>/g)].map((m) => m[1]);

c.S.map = ["audio/sfx", "audio", "gfx", "audio/seq", null, "gfx"].map((folder, i) => ({ name: `f${i}`, folder }));
c.renderFolderView();
assert.deepEqual(legendText(), ["audio (3)", "gfx (2)", "not in a folder (1)"]);  // subfolders count with their top one
assert.equal(note.hidden, false);
assert.deepEqual([...c.folderCell(c.S.map[0])], ["c0", 1]);
assert.deepEqual([...c.folderCell(c.S.map[2])], ["c1", 1]);
assert.deepEqual([...c.folderCell(c.S.map[4])], ["open", 0.25]);

pick("audio");
assert.equal(redraws, 1);
assert.match(note.innerHTML, /src\/audio\/<\/b>: 3 functions in 2 separate groups along the ROM, the longest 2 in a row/);
assert.match(note.innerHTML, /Subfolders: sfx \(1\), seq \(1\)/);
assert.equal(c.folderCell(c.S.map[0])[1], 1);
assert.equal(c.folderCell(c.S.map[2])[1], 0.12);

// an agent files more functions: every folder keeps its colour though gfx is now the largest
c.S.map[4].folder = "gfx"; c.S.map[1].folder = "gfx"; c.S.map[3].folder = "menu";
c.renderFolderView();
assert.deepEqual(legendText(), ["gfx (4)", "audio (1)", "menu (1)"]);
assert.equal(c.folderCell(c.S.map[0])[0], "c0");
assert.equal(c.folderCell(c.S.map[2])[0], "c1");
pick("audio");  // again: every folder lit
assert.equal(c.folderCell(c.S.map[2])[1], 1);

// nothing filed
c.S.slug = "h"; c.S.map = [{ name: "a", folder: null }];
c.renderFolderView();
assert.match(note.innerHTML, /No function is filed in a folder yet/);

// a project-mode game: its source files' folders, without the ones every file is under
c.S.slug = "fork"; c.S.ov.kind = "fork";
c.S.map = ["main/src/gfx/draw", "main/src/gfx/dl/list", "main/src/snd/seq", "main/src/start", ""].map((unit) => ({ unit }));
c.renderFolderView();
assert.deepEqual(legendText(), ["gfx (2)", "snd (1)", "not in a folder (2)"]);
pick("gfx");
assert.match(note.innerHTML, /main\/src\/gfx\//);
c.S.slug = "one"; c.S.map = [{ unit: "src/game/a.c" }, { unit: "src/game/b.c" }];  // all in one folder: it keeps its name
c.renderFolderView();
assert.deepEqual(legendText(), ["game (2)"]);
