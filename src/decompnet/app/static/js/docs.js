/* The Docs tab, two kinds of page. Pages made from what the project already recorded (app/docs_view.py) are sections of
   typed columns, drawn by the one table here; a count of functions opens them in the side drawer. Written pages
   ("doc:<name>", app/written_docs.py) are the user's and the agents' own Markdown, edited here.
   D keeps the page, the search and each table's order while the tab is redrawn; `drafts` the text being written in each
   project, which must survive a visit to another page, tab or project. */
const D = { slug: null, page: "code", pages: [], written: [], topics: [], doc: null, gone: null, writing: false, drafts: {}, q: "", sorts: {}, limits: {}, request: 0 };
const WRITTEN = "doc:";
const DOC_ROWS = 100;
const DOC_RETRY_MS = 1500;  // a page still being built answers 503 (ReadPending): ask again
const docNumeric = new Set(["num", "bytes", "addr", "fns"]);

const docsHere = (slug, request) => S.slug === slug && S.tab === "docs" && D.request === request;
const docsUrl = (slug, more) => `/api/docs?slug=${encodeURIComponent(slug)}${more}`;

async function loadDocs(slug) {
  if (!slug) return;
  if (D.slug !== slug) Object.assign(D, { slug, doc: null, gone: null, writing: false, written: [], q: "", sorts: {}, limits: {} });
  $("docsSearch").value = D.q;
  if (!await loadDocsList(slug)) return;
  if (D.writing) return renderDocs();
  // a page deleted since, or another project's
  if (D.page.startsWith(WRITTEN) && !D.written.some((p) => WRITTEN + p.id === D.page)) D.page = "code";
  return openDocsPage(D.page);
}

async function loadDocsList(slug) {
  try {
    const list = await api(docsUrl(slug, ""));
    if (S.slug !== slug || S.tab !== "docs") return false;
    Object.assign(D, { pages: list.pages, written: list.written, topics: list.topics });
    return true;
  } catch (error) {
    if (S.slug === slug && S.tab === "docs") docsError(error);
    return false;
  }
}

/* The last built page at once, then a fresh one in its place: reading a large game's types takes seconds. */
async function openDocsPage(id) {
  const slug = S.slug, request = ++D.request;
  if (D.doc?.page !== id || D.doc.slug !== slug) D.doc = null;  // (the drawer sets D.page before it comes here)
  Object.assign(D, { page: id, gone: null, writing: false });
  $("docsError").hidden = true;
  $("docsWork").hidden = false;
  renderDocs();
  try {
    if (id.startsWith(WRITTEN)) {
      const doc = await api(docsUrl(slug, `&doc=${encodeURIComponent(id.slice(WRITTEN.length))}`));
      if (!docsHere(slug, request)) return;
      D.doc = { ...doc, slug, page: id };
      return renderDocs();
    }
    if (!D.doc) {
      const saved = await api(docsUrl(slug, `&page=${id}&cached=1`)).catch(() => ({ cache_miss: true }));
      if (!docsHere(slug, request)) return;
      if (!saved.cache_miss) { D.doc = { ...saved, slug, page: id }; renderDocs(); }
    }
    for (;;) {
      try {
        const fresh = await api(docsUrl(slug, `&page=${id}`));
        if (!docsHere(slug, request)) return;
        D.doc = { ...fresh, slug, page: id };
        break;
      } catch (error) {
        if (!docsHere(slug, request)) return;
        if (error.status !== 503) throw error;
        await new Promise((resolve) => setTimeout(resolve, DOC_RETRY_MS));
        if (!docsHere(slug, request)) return;
      }
    }
    renderDocs();
  } catch (error) {
    if (docsHere(slug, request)) docsError(error);
  } finally {
    if (D.request === request) $("docsWork").hidden = true;
  }
}

function docsError(error) {
  $("docsError").hidden = false;
  $("docsError").textContent = `Could not ${D.doc ? "refresh" : "load"} this page: ${error.message}`;
}

/* Another part of the app (the function drawer) opening a page. */
function showDocsPage(id) {
  Object.assign(D, { page: id, q: "", writing: false });
  closeAll();
  if (S.tab === "docs") loadDocs(S.slug); else location.hash = `#/p/${S.slug}/docs`;
}

const docValue = (row, key, kind) => kind === "fns" ? row[key].length : row[key];

function docRows(section, sort) {
  const q = D.q.trim().toLowerCase();
  const kinds = Object.fromEntries(section.columns.map(([key, , kind]) => [key, kind]));
  const said = (row) => section.columns.map(([key, , kind]) => kind === "fns" ? row[key].join(" ") : kind === "addr" && row[key] != null ? hex8(row[key]) : row[key] ?? "").join(" ").toLowerCase();
  const rows = q ? section.rows.filter((row) => said(row).includes(q)) : [...section.rows];
  const missing = (v) => v === "" || v == null;
  return rows.sort((a, b) => {
    const x = docValue(a, sort.key, kinds[sort.key]), y = docValue(b, sort.key, kinds[sort.key]);
    if (missing(x) || missing(y)) return missing(x) - missing(y);  // missing values last, whichever the direction
    return (typeof x === "string" ? x.localeCompare(y, undefined, { numeric: true }) : x - y) * sort.dir;
  });
}

function docSort(at, section) {
  const first = section.sort || section.columns[0][0];
  return D.sorts[`${D.page}/${at}`] || { key: first.replace(/^-/, ""), dir: first.startsWith("-") ? -1 : 1 };
}

function docCell(row, [key, , kind], at, index) {
  const v = row[key];
  if (kind === "fns") return `<td class="r mono">${v.length ? `<button type="button" class="link" data-doc-fns="${at}:${index}:${esc(key)}" title="Show these functions">${v.length.toLocaleString()}</button>` : `<span class="dim">0</span>`}</td>`;
  if (v === "" || v == null) return `<td class="${docNumeric.has(kind) ? "r " : ""}dim">–</td>`;
  if (kind === "fn") return `<td class="mono"><button type="button" class="fn link" data-fn="${esc(v)}">${esc(v)}</button></td>`;
  if (kind === "detail") return `<td class="mono"><button type="button" class="link" data-doc-detail="${at}:${index}" title="Show the whole layout">${esc(v)}</button></td>`;
  if (kind === "addr") return `<td class="mono dim">${hex8(v)}</td>`;
  if (kind === "num" || kind === "bytes") return `<td class="r mono">${v.toLocaleString()}${kind === "bytes" ? ` <span class="dim">bytes</span>` : ""}</td>`;
  return `<td class="${kind === "code" ? "mono" : "doc-text"}">${esc(v)}</td>`;
}

function docSection(section, at) {
  const sort = docSort(at, section), rows = docRows(section, sort), limit = D.limits[`${D.page}/${at}`] || DOC_ROWS;
  const head = `<h3>${esc(section.title)} <span class="muted small">${section.rows.length ? section.rows.length.toLocaleString() : ""}</span></h3>${section.about ? `<p class="muted small">${esc(section.about)}</p>` : ""}`;
  if (!section.rows.length) return `<section class="doc-section">${head}<p class="small">${esc(section.empty || "Nothing recorded yet.")}</p></section>`;
  const columns = section.columns.map(([key, label, kind]) => {
    const on = sort.key === key;
    return `<th scope="col" class="${docNumeric.has(kind) && kind !== "addr" ? "r" : ""}" aria-sort="${on ? (sort.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sort-btn" data-doc-sort="${at}:${esc(key)}">${esc(label)}${on ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</button></th>`;
  }).join("");
  const body = rows.slice(0, limit).map((row) => `<tr>${section.columns.map((c) => docCell(row, c, at, section.rows.indexOf(row))).join("")}</tr>`).join("")
    || `<tr class="none"><td colspan="${section.columns.length}">Nothing here matches “${esc(D.q)}”.</td></tr>`;
  const foot = [rows.length > limit ? `${limit.toLocaleString()} of ${rows.length.toLocaleString()} shown` : "", section.more].filter(Boolean).join(" · ");
  return `<section class="doc-section">${head}<div class="doc-table"><table class="fn-table globals-table docs-table"><thead><tr>${columns}</tr></thead><tbody>${body}</tbody></table></div>
    ${foot ? `<div class="list-foot"><span class="muted small">${esc(foot)}</span>${rows.length > limit ? `<button class="ghost small-btn" type="button" data-doc-more="${at}">Show more</button>` : ""}</div>` : ""}</section>`;
}

/* The pages by subject, the written ones first: they are what somebody chose to explain. */
function renderDocsNav() {
  const button = (id, title) => { const on = !D.writing && id === D.page; return `<button type="button" data-doc-page="${esc(id)}" class="${on ? "on" : ""}"${on ? ` aria-current="page"` : ""}>${esc(title)}</button>`; };
  const draft = D.drafts[S.slug];
  const topics = D.topics.map((topic) => [topic, D.written.filter((p) => p.topic === topic.id)]).filter(([, pages]) => pages.length);
  $("docsNav").innerHTML = `<button type="button" class="docs-new${D.writing ? " on" : ""}" data-doc-new>${draft ? `Unsaved: ${esc(draft.title || "new page")}` : "+ New page"}</button>`
    + topics.map(([topic, pages]) => `<h3>${esc(topic.title)}</h3>${pages.map((p) => button(WRITTEN + p.id, p.title)).join("")}`).join("")
    + `<h3>From the project's records</h3>${D.pages.map((p) => button(p.id, p.title)).join("")}`;
}

/* A written page's Markdown (escaped by transcriptMarkdown), its [[links]] made buttons. A name the project no longer
   has stays as text: it says what the writer meant. */
function docMarkdown(text, cites) {
  return transcriptMarkdown(text).replace(/\[\[((?:page:)?[\w.$@?:~-]+)\]\]/g, (_, name) => {
    const to = cites[name];
    if (to?.kind === "page") return `<button type="button" class="link" data-doc-page="${esc(WRITTEN + name.slice(5))}">${esc(to.title)}</button>`;
    const made = name.startsWith("page:") && D.pages.find((p) => p.id === name.slice(5));
    if (made) return `<button type="button" class="link" data-doc-page="${esc(made.id)}">${esc(made.title)}</button>`;
    if (to?.kind === "function") return `<button type="button" class="fn link mono" data-fn="${esc(name)}">${esc(name)}</button>`;
    return `<code${to ? "" : ` title="Not in this project now"`}>${esc(name)}</code>`;
  });
}

function renderWritten() {
  const doc = D.doc, about = D.written.find((p) => WRITTEN + p.id === D.page);
  $("docsTitle").textContent = doc?.title || about?.title || "";
  $("docsAbout").textContent = doc ? `Written by ${doc.author || "you"}, ${new Date(doc.updated_at * 1000).toLocaleString()}${doc.open_to_agents ? "" : ". Agents can't change it"}` : "";
  $("docsSearch").hidden = true;
  $("docsTools").hidden = !doc;
  $("docsTools").innerHTML = `<button class="ghost small-btn" type="button" data-doc-act="edit">Edit</button><button class="ghost small-btn" type="button" data-doc-act="history">History</button><button class="ghost small-btn" type="button" data-doc-act="delete">Delete</button>`;
  $("docsBody").innerHTML = doc ? `<article class="docs-written transcript-markdown">${docMarkdown(doc.body, doc.cites)}</article>` : "";
}

/* Drawn once for a draft, then left alone: redrawing would take the cursor out of the text. */
function renderDocEditor() {
  const draft = D.drafts[S.slug];
  $("docsTitle").textContent = draft.page ? "Edit page" : "New page";
  $("docsAbout").textContent = "Markdown. Link code with [[function_name]] and other pages with [[page:name]]: the links follow a rename.";
  $("docsSearch").hidden = $("docsTools").hidden = true;
  if ($("docsBody").querySelector(".docs-editor")?._draft === draft) return;
  $("docsBody").innerHTML = `<form class="docs-editor">
    <label class="field"><span>Title</span><input name="title" maxlength="100" value="${esc(draft.title)}" placeholder="How the tyres grip"></label>
    <label class="field"><span>Topic</span><select name="topic">${D.topics.map((t) => `<option value="${esc(t.id)}"${t.id === draft.topic ? " selected" : ""}>${esc(t.title)}</option>`).join("")}</select></label>
    <label class="field"><span>Text</span><textarea name="body" spellcheck="true">${esc(draft.body)}</textarea></label>
    <label class="check inline"><input type="checkbox" name="open"${draft.open ? " checked" : ""}><span>Let agents change this page</span></label>
    <p class="notice bad" role="alert" hidden></p>
    <div class="docs-tools"><button class="ghost small-btn" type="button" data-doc-act="cancel">Cancel</button><button class="primary small-btn" type="submit">Save page</button></div></form>`;
  const form = $("docsBody").querySelector(".docs-editor");
  form._draft = draft;
  form.oninput = () => Object.assign(draft, { title: form.elements.title.value, topic: form.elements.topic.value, body: form.elements.body.value, open: form.elements.open.checked });
  form.onsubmit = (e) => { e.preventDefault(); saveDoc(form, draft); };
}

function editDoc(from) {
  if (from && D.drafts[S.slug]) toast("Save or cancel this page first.");
  else D.drafts[S.slug] ||= from ? { page: from.id, revision: from.revision, title: from.title, topic: from.topic, body: from.body, open: from.open_to_agents }
    : { page: "", revision: 0, title: "", topic: "mechanics", body: "", open: false };
  D.request++; D.writing = true;
  $("docsError").hidden = $("docsWork").hidden = true;
  renderDocs();
}

const postDoc = (slug, body) => api(docsUrl(slug, ""), { method: "POST", body });

async function saveDoc(form, draft) {
  const slug = S.slug, controls = [...form.elements], error = form.querySelector(".notice"), button = form.querySelector("[type=submit]");
  if (draft.saving) return;
  draft.saving = true;
  controls.forEach((c) => { c.disabled = true; });
  button.textContent = "Saving…"; error.hidden = true;
  try {
    const doc = await postDoc(slug, { page: draft.page, revision: draft.revision, title: draft.title, topic: draft.topic, body: draft.body, open_to_agents: draft.open });
    delete D.drafts[slug];
    if (S.slug !== slug || S.tab !== "docs" || !D.writing) return toast(`Saved “${esc(doc.title)}”.`);
    await loadDocsList(slug);
    return openDocsPage(WRITTEN + doc.id);
  } catch (failed) {
    draft.saving = false;
    controls.forEach((c) => { c.disabled = false; });
    button.textContent = "Save page";
    error.hidden = false; error.textContent = `Not saved: ${failed.message}`;
    if (!form.isConnected) toast(`“${esc(draft.title)}” was not saved: ${esc(failed.message)}`, "err");
  }
}

/* Delete and restore: the button says so at once and can't be pressed twice; a deleted page can be put back. */
async function changeDoc(button, label, body, done) {
  const slug = S.slug, was = button.textContent;
  button.disabled = true; button.textContent = label;
  try {
    const result = await postDoc(slug, body);
    if (S.slug !== slug || S.tab !== "docs") return;
    await loadDocsList(slug);
    done(result);
  } catch (error) {
    button.disabled = false; button.textContent = was;
    toast(esc(error.message), "err");
  }
}

function restoreDoc(button, page, revision) {
  return changeDoc(button, "Restoring…", { action: "restore", page, revision }, () => { closeDialog(); openDocsPage(WRITTEN + page); });
}

async function docHistory(button, page) {
  const slug = S.slug;
  button.disabled = true;
  try {
    const { title, revision, versions } = await api(docsUrl(slug, `&doc=${encodeURIComponent(page)}&history=1`));
    if (S.slug !== slug) return;
    const body = dialog(`History of ${title}`, versions.map((v) => `<details class="panel settings-disclosure"><summary class="panel-head"><h2>${esc(v.author || "You")}, ${esc(new Date(v.created_at * 1000).toLocaleString())}</h2>${v.revision === revision ? `<span class="muted small">current</span>` : ""}</summary>
      <div class="pad">${v.revision === revision ? "" : `<button class="ghost small-btn" type="button" data-doc-restore="${v.revision}">Restore this version</button>`}<pre class="code">${esc(v.body)}</pre></div></details>`).join(""), "docs-history");
    body.querySelectorAll("[data-doc-restore]").forEach((b) => { b.onclick = () => restoreDoc(b, page, Number(b.dataset.docRestore)); });
  } catch (error) { toast(esc(error.message), "err"); }
  finally { button.disabled = false; }
}

function renderDocs() {
  if (S.tab !== "docs") return;
  renderDocsNav();
  if (D.writing) return renderDocEditor();
  if (D.gone) {
    $("docsTitle").textContent = D.gone.title; $("docsAbout").textContent = "";
    $("docsSearch").hidden = $("docsTools").hidden = true;
    $("docsBody").innerHTML = `<p class="notice">This page was deleted. <button type="button" class="link" data-doc-act="undelete">Put it back</button></p>`;
    return;
  }
  if (D.page.startsWith(WRITTEN)) return renderWritten();
  $("docsTools").hidden = true;
  const about = D.pages.find((p) => p.id === D.page) || { title: "", about: "" }, doc = D.doc;
  $("docsTitle").textContent = about.title;
  $("docsAbout").textContent = about.about;
  $("docsSearch").hidden = !doc || !!doc.unavailable;
  $("docsBody").innerHTML = !doc ? `<p class="muted small">Putting this page together…</p>`
    : doc.unavailable ? `<p class="notice">${esc(doc.unavailable)}${doc.tab ? ` <a href="#/p/${esc(S.slug)}/${esc(doc.tab)}">Open ${esc(DOC_TABS[doc.tab] || doc.tab)}</a>` : ""}</p>`
    : doc.sections.map(docSection).join("");
}
const DOC_TABS = { rom: "ROM Explorer", settings: "Settings" };

/* The functions behind a count, with what the project knows about each, sorted by any heading. */
function docFunctions(title, names, sort = { key: "name", dir: 1 }) {
  const rows = names.map((name) => { const f = S.map[S.byName.get(name)]; return { name, status: f?.status || "", size: f?.insns ?? null }; });
  const missing = (v) => v === "" || v == null;
  rows.sort((a, b) => {
    const x = a[sort.key], y = b[sort.key];
    if (missing(x) || missing(y)) return missing(x) - missing(y);
    return (typeof x === "string" ? x.localeCompare(y, undefined, { numeric: true }) : x - y) * sort.dir;
  });
  const heads = [["name", "Function"], ["status", "Status"], ["size", "Instructions"]].map(([key, label]) =>
    `<th scope="col" class="${key === "size" ? "r" : ""}" aria-sort="${sort.key === key ? (sort.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="sort-btn" data-docfn-sort="${key}">${label}${sort.key === key ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</button></th>`).join("");
  const body = dialog(title, `<p class="muted small">${plural(names.length, "function")}</p><table class="fn-table globals-table docs-table"><thead><tr>${heads}</tr></thead><tbody>${rows.map((r) =>
    `<tr><td class="mono"><button type="button" class="fn link" data-fn="${esc(r.name)}">${esc(r.name)}</button></td><td>${esc(r.status || "–")}</td><td class="r mono">${r.size == null ? "–" : r.size.toLocaleString()}</td></tr>`).join("")}</tbody></table>`, "docs-functions");
  body.querySelectorAll("[data-fn]").forEach((b) => { b.onclick = () => { closeDialog(); openFn(b.dataset.fn); }; });
  body.querySelectorAll("[data-docfn-sort]").forEach((b) => { b.onclick = () => docFunctions(title, names, { key: b.dataset.docfnSort, dir: b.dataset.docfnSort === sort.key ? -sort.dir : 1 }); });
}

$("docsNav").addEventListener("click", (e) => { if (e.target.closest("[data-doc-new]")) return editDoc(null); const b = e.target.closest("[data-doc-page]"); if (b) { D.q = $("docsSearch").value = ""; openDocsPage(b.dataset.docPage); } });
$("docsSearch").addEventListener("input", () => { D.q = $("docsSearch").value; D.limits = {}; renderDocs(); });
function docAction(e) {
  const b = e.target.closest("[data-doc-act]"), act = b?.dataset.docAct;
  if (!act) return false;
  if (act === "edit") editDoc(D.doc);
  else if (act === "history") docHistory(b, D.doc.id);
  else if (act === "delete") changeDoc(b, "Deleting…", { action: "delete", page: D.doc.id }, (gone) => { D.gone = { id: gone.deleted, title: gone.title }; renderDocs(); });
  else if (act === "undelete") restoreDoc(b, D.gone.id, 0);
  else if (act === "cancel") { delete D.drafts[S.slug]; openDocsPage(D.page); }
  return true;
}
$("docsTools").addEventListener("click", docAction);
$("docsBody").addEventListener("click", (e) => {
  if (docAction(e)) return;
  const b = e.target.closest("button");
  if (b?.dataset.docPage) return openDocsPage(b.dataset.docPage);
  if (!b || !D.doc) return;
  if (b.dataset.fn) return openFn(b.dataset.fn);
  const label = (row, section) => String(row[section.columns.find(([, , kind]) => kind !== "addr")[0]] || section.title);
  if (b.dataset.docSort) {
    const [at, key] = b.dataset.docSort.split(":"), was = docSort(at, D.doc.sections[at]);
    D.sorts[`${D.page}/${at}`] = { key, dir: was.key === key ? -was.dir : 1 };
    renderDocs();
  } else if (b.dataset.docMore) {
    const key = `${D.page}/${b.dataset.docMore}`;
    D.limits[key] = (D.limits[key] || DOC_ROWS) + DOC_ROWS;
    renderDocs();
  } else if (b.dataset.docFns) {
    const [at, index, key] = b.dataset.docFns.split(":"), section = D.doc.sections[at], row = section.rows[index];
    docFunctions(label(row, section), row[key]);
  } else if (b.dataset.docDetail) {
    const [at, index] = b.dataset.docDetail.split(":"), section = D.doc.sections[at], row = section.rows[index];
    dialog(label(row, section), `<pre class="code">${esc(row.c)}</pre>`, "docs-detail");
  }
});

/* The function drawer's way back: the Docs pages this function is on. Asked after the drawer is drawn, and left out
   when it fails: the drawer never waits for it. The drawer redraws while agents work, so it is asked again only when
   the function or its status is another. */
async function renderFunctionDocs(name, status) {
  const box = $("fnDocs"), slug = S.slug;
  const key = `${slug}/${name}/${status}`;
  if (box.dataset.fn === key) return;
  box.hidden = true; box.dataset.fn = key;
  const found = await api(docsUrl(slug, `&function=${encodeURIComponent(name)}`)).catch(() => null);
  if (box.dataset.fn !== key) return;  // another function opened meanwhile
  if (!found) { box.dataset.fn = ""; return; }
  box.hidden = !found.pages.length;
  box.innerHTML = `Documented in ${found.pages.map((p) => `<button type="button" class="link" data-doc-page="${esc(p.page)}" title="${esc(p.what)}">${esc(p.title)}</button>`).join(", ")}`;
}
$("fnDocs").addEventListener("click", (e) => { const b = e.target.closest("[data-doc-page]"); if (b) showDocsPage(b.dataset.docPage); });
