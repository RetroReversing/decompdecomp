/* The Docs tab, three kinds of page. Pages made from what the project already recorded (app/docs_view.py) are sections of
   typed columns, drawn by the one table here; a count of functions opens them in the side drawer. Written pages
   ("doc:<name>", app/written_docs.py) are the user's and the agents' own Markdown, edited here. The docs of the repository a project builds from
   ("repo:<file>", app/repository_docs.py) are read as they are, credited to it; "repo:" alone lists them all.
   D keeps the page, the search and each table's order while the tab is redrawn; `drafts` the text being written in each
   project, which must survive a visit to another page, tab or project. */
const D = { slug: null, page: "code", pages: [], written: [], topics: [], doc: null, gone: null, writing: false, drafts: {}, facts: null, factsWaiting: 0, toDraft: 0, repository: null, factsShown: "all", stopping: "", writerSeen: "", q: "", sorts: {}, limits: {}, request: 0 };
const WRITTEN = "doc:", FACTS = "facts", REPO = "repo:";
const DOC_ROWS = 100;
const DOC_RETRY_MS = 1500;  // a page still being built answers 503 (ReadPending): ask again
const docNumeric = new Set(["num", "bytes", "addr", "fns"]);

const docsHere = (slug, request) => S.slug === slug && S.tab === "docs" && D.request === request;
const docsUrl = (slug, more) => `/api/docs?slug=${encodeURIComponent(slug)}${more}`;

async function loadDocs(slug) {
  if (!slug) return;
  if (D.slug !== slug) Object.assign(D, { slug, doc: null, facts: null, writerSeen: "", gone: null, writing: false, written: [], toDraft: 0, repository: null, q: "", sorts: {}, limits: {} });
  $("docsSearch").value = D.q;
  if (!await loadDocsList(slug)) return;
  if (D.writing) return renderDocs();
  // a page deleted since, or another project's
  if (D.page.startsWith(REPO) && !D.repository) D.page = "code";
  if (D.page.startsWith(WRITTEN) && !D.written.some((p) => WRITTEN + p.id === D.page)) D.page = "code";
  return openDocsPage(D.page);
}

async function loadDocsList(slug) {
  try {
    const list = await api(docsUrl(slug, ""));
    if (S.slug !== slug || S.tab !== "docs") return false;
    Object.assign(D, { pages: list.pages, written: list.written, topics: list.topics, factsWaiting: list.facts_waiting, toDraft: list.to_draft || 0, repository: list.repository || null });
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
    if (id === FACTS) {
      const { facts } = await api(docsUrl(slug, "&facts=1"));
      if (!docsHere(slug, request)) return;
      D.facts = facts;
      return renderDocs();
    }
    if (id.startsWith(WRITTEN)) {
      const doc = await api(docsUrl(slug, `&doc=${encodeURIComponent(id.slice(WRITTEN.length))}`));
      if (!docsHere(slug, request)) return;
      D.doc = { ...doc, slug, page: id };
      return renderDocs();
    }
    if (id.startsWith(REPO)) {
      const doc = await api(docsUrl(slug, `&repository=${encodeURIComponent(id.slice(REPO.length))}`));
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
  if (kind === "page") return `<td class="doc-text"><button type="button" class="link" data-doc-page="${esc(row.page)}">${esc(v)}</button></td>`;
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
  const facts = `Facts from agents${D.factsWaiting ? ` (${D.factsWaiting.toLocaleString()} to review)` : ""}`;
  const draft = D.drafts[S.slug];
  const topics = D.topics.map((topic) => [topic, D.written.filter((p) => p.topic === topic.id)]).filter(([, pages]) => pages.length);
  $("docsNav").innerHTML = `<button type="button" class="docs-new${D.writing ? " on" : ""}" data-doc-new>${draft ? `Unsaved: ${esc(draft.title || "new page")}` : "+ New page"}</button>`
    + topics.map(([topic, pages]) => `<h3>${esc(topic.title)}</h3>${pages.map((p) => button(WRITTEN + p.id, p.changed ? `${p.title} (check)` : p.title)).join("")}`).join("")
    + `<h3>Found while matching</h3>${button(FACTS, facts)}`
    + repositoryNav(button)
    + `<h3>From the project's records</h3>${D.pages.map((p) => button(p.id, p.title)).join("")}`;
}

/* The repository's own docs, before what the app made itself: the first few by name, then the list of them all. */
function repositoryNav(button) {
  const repo = D.repository;
  if (!repo) return "";
  const listed = repo.pages.some((p) => p.id === D.page) || !D.page.startsWith(REPO) || D.page === REPO ? [] : [{ id: D.page, title: D.doc?.title || D.page.slice(REPO.length) }];
  return `<h3>From ${esc(repo.name)}</h3>${[...repo.pages, ...listed].map((p) => button(p.id, p.title)).join("")}`
    + (repo.total > repo.pages.length ? button(REPO, `All ${repo.total.toLocaleString()} files`) : "");
}

/* A repository's Markdown: links to its other docs open here, those to its other files where the repository is, and a
   function named in `code` opens it. transcriptMarkdown has escaped the text and made the links to the web. */
function repositoryMarkdown(doc) {
  const files = new Set(doc.files), at = doc.file.split("/").slice(0, -1);
  const resolve = (to) => {
    const parts = to.startsWith("/") ? [] : [...at];
    for (const part of to.split("/")) {
      if (part === "..") parts.pop();
      else if (part && part !== ".") parts.push(part);
    }
    return parts.join("/");
  };
  const link = (label, to) => {
    const path = to.replace(/[#?].*$/, "");
    if (!path) return label;  // a place on this page
    let file;
    try { file = resolve(decodeURIComponent(path.replaceAll("&amp;", "&"))); } catch { return label; }
    if (files.has(file)) return `<button type="button" class="link" data-doc-page="${esc(REPO + file)}">${label}</button>`;
    return doc.url && !/^[a-z][a-z0-9+.-]*:/i.test(path) ? `<a href="${esc(`${doc.url}/blob/HEAD/${file.split("/").map(encodeURIComponent).join("/")}`)}" target="_blank" rel="noopener noreferrer">${label}</a>` : label;
  };
  // (whole code blocks first, then links, then a name in `code`: each is taken once, so nothing inside code is a link)
  return transcriptMarkdown(doc.body).replace(/<pre[^>]*>[\s\S]*?<\/pre>|!?\[((?:<code>[^<]*<\/code>|[^\]<])+)\]\(([^\s()]+)\)|<code>([A-Za-z_]\w*)(?:\(\))?<\/code>|<code>([\w./-]+\.(?:md|markdown))<\/code>/g, (whole, label, to, name, file) => {
    if (to) return link(label, to);
    // a file named in `code`, from the repository's top or from this one's folder
    const named = file && [file, resolve(file)].find((path) => files.has(path));
    if (named) return `<button type="button" class="link" data-doc-page="${esc(REPO + named)}"><code>${file}</code></button>`;
    if (name && S.byName?.has(name)) return `<button type="button" class="fn link mono" data-fn="${esc(name)}">${esc(name)}</button>`;
    return whole;
  });
}

function renderRepository() {
  const doc = D.doc, repo = D.repository, from = doc || repo || { name: "", url: "" };
  $("docsTools").hidden = true;
  const all = D.page === REPO;
  $("docsSearch").hidden = !all;
  $("docsTitle").textContent = doc?.title || repo?.pages.find((p) => p.id === D.page)?.title || (all ? "All of the repository's docs" : D.page.slice(REPO.length));
  $("docsAbout").textContent = all ? doc?.about || "" : "";
  if (!doc) { $("docsBody").innerHTML = ""; return; }
  const web = (url, text) => url ? `<a class="link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text);
  $("docsBody").innerHTML = all ? `<p class="muted small">Written by the people of ${web(from.url, from.name)}.</p>${doc.sections.map(docSection).join("")}`
    : `<p class="muted small docs-check">Written by the people of ${web(from.url, from.name)}, shown as it is in your copy. ${web(doc.original, doc.file)}</p>
      <article class="docs-written transcript-markdown">${repositoryMarkdown(doc)}</article>${doc.cut ? `<p class="notice">This file is too long to show in full: open ${esc(doc.file)} for the rest.</p>` : ""}`;
}

/* A written page's Markdown (escaped by transcriptMarkdown), its [[links]] made buttons. A name the project no longer
   has stays as text: it says what the writer meant. */
function docMarkdown(text, cites) {
  // (a diagram first, whole: [[name]] is a box's shape in one)
  return transcriptMarkdown(text).replace(/<pre class="diagram-source">[\s\S]*?<\/pre>|\[\[((?:page:)?[\w.$@?:~-]+)\]\]/g, (whole, name) => {
    if (!name) return whole;
    const to = cites[name];
    if (to?.kind === "page") return `<button type="button" class="link" data-doc-page="${esc(WRITTEN + name.slice(5))}">${esc(to.title)}</button>`;
    const made = name.startsWith("page:") && D.pages.find((p) => p.id === name.slice(5));
    if (made) return `<button type="button" class="link" data-doc-page="${esc(made.id)}">${esc(made.title)}</button>`;
    if (to?.kind === "function") return `<button type="button" class="fn link mono" data-fn="${esc(name)}">${esc(name)}</button>`;
    return `<code${to ? "" : ` title="Not in this project now"`}>${esc(name)}</code>`;
  });
}

/* What happened to the code a text cites, and the button that says it was looked at again. */
const docChanged = (changed, what, button) => `<p class="notice">This ${what} needs another look: ${esc(changed.join("; "))}. ${button}</p>`;

/* Where a kept fact is: on a page, left off one with the writer's reason, or still waiting. */
function factPlace(fact, at) {
  if (fact.status === "proposed") return `<button class="primary small-btn" type="button" data-fact-act="keep" ${at}>Keep</button>`;
  const page = D.written.find((p) => p.id === fact.page), again = (label) => `<button class="ghost small-btn" type="button" data-fact-act="write" ${at}>${label}</button>`;
  if (fact.aside) return `<span class="muted small">Kept, left off the pages: ${esc(fact.aside)}</span>${again("Write it up anyway")}`;
  if (fact.written) return page ? `<span class="muted small">Kept, on <button type="button" class="link" data-doc-page="${esc(WRITTEN + page.id)}">${esc(page.title)}</button></span>`
    : `<span class="muted small">Kept, but its page was deleted</span>${again("Write it up again")}`;
  return `<span class="muted small">Kept</span>`;
}

function docFact(fact) {
  const at = `data-fact="${fact.id}"`;
  return `<div class="doc-fact"><p>${docMarkdown(fact.text, fact.cites).replace(/^<p>|<\/p>$/g, "")}</p>
    <div class="muted small"><b>${esc(fact.basis_title)}</b>: ${docMarkdown(fact.evidence, fact.cites).replace(/^<p>|<\/p>$/g, "")}</div>
    <div class="muted small">${esc(fact.author)}, ${esc(new Date(fact.updated_at * 1000).toLocaleString())}</div>
    ${fact.changed.length ? docChanged(fact.changed, "fact", `<button type="button" class="link" data-fact-act="checked" ${at}>It's still true</button>`) : ""}
    <div class="docs-tools">${factPlace(fact, at)}<button class="ghost small-btn" type="button" data-fact-act="dismiss" ${at}>Dismiss</button></div></div>`;
}

const factWaits = (f) => f.status === "kept" && !f.written && !f.aside && !f.changed.length;
const pageWaits = (p) => p.changed && p.open_to_agents;
const docsWriter = () => (S.sessions || []).find((s) => s.task === "docs" && LIVE.includes(s.state));

/* The writer (app/docs_writer.py), started and stopped where its work comes from. `drafting`: also where nothing waits
   but pages can be drafted from what is known (app/docs_outline.py). */
function writerBox() {
  const live = docsWriter(), waiting = (D.facts || []).filter(factWaits).length, marked = D.written.filter(pageWaits).length;
  const work = [waiting && `write up ${plural(waiting, "fact")}`, marked && `check ${plural(marked, "page")}`].filter(Boolean).join(" and ");
  const draft = D.toDraft;
  if (live) {
    const stopping = D.stopping === live.id;
    return `<div class="docs-writer"><div class="workbar" role="progressbar" aria-label="Writing pages"><i></i></div>
      <p class="small" role="status"><b>${esc(live.label)}</b> is working on the pages. ${[work && `Left: ${work}.`, live.draft_pages && draft && `Still to draft: ${plural(draft, "page")}.`].filter(Boolean).join(" ") || "Finishing."}</p>
      <button class="ghost small-btn" type="button" data-writer="stop"${stopping ? " disabled" : ""}>${stopping ? "Stopping…" : "Stop"}</button></div>`;
  }
  return (work ? `<div class="docs-writer"><p class="small">Start a helper that writes the facts you kept up as pages, and goes over pages whose code changed since. It reads the code first.</p>
    <button class="primary small-btn" type="button" data-writer="start">${work[0].toUpperCase()}${work.slice(1)}</button></div>` : "")
    + (draft ? `<div class="docs-writer"><p class="small">Start a helper that explains the main parts of the game, a page each, then how they fit together. It starts from the names, descriptions and folders your functions have, and reads their code.</p>
    <button class="${work ? "ghost" : "primary"} small-btn" type="button" data-writer="draft">Draft ${plural(draft, "page")}</button></div>` : "");
}

function startDocsWriter(draft = false) {
  Object.assign(LZ, { task: "docs", count: 1, multiple: false, draftPages: draft });
  showLaunch();
}

async function stopDocsWriter() {
  const live = docsWriter();
  if (!live || D.stopping === live.id) return;
  D.stopping = live.id;
  renderDocs();
  try { await api("/api/agents/stop", { method: "POST", body: { id: live.id } }); }
  catch (error) { D.stopping = ""; toast(esc(error.message), "err"); if ((D.page === FACTS || D.page === "code") && !D.writing) renderDocs(); }
}

/* The live poll brought sessions: when the writer started, ended or wrote something, ask for the pages and facts again.
   A page being edited stays as it is, and one being read unless it is the one that changed. */
async function docsWriterChanged() {
  const live = docsWriter(), slug = S.slug, seen = live ? `${live.id}/${live.metrics?.polished || 0}` : "none";
  if (!live) D.stopping = "";
  if (D.slug !== slug || D.writerSeen === seen) return;
  const first = !D.writerSeen;
  D.writerSeen = seen;
  if (first && !live) return;
  if (!await loadDocsList(slug)) { D.writerSeen = "?"; return; }
  if (D.writing) return renderDocsNav();
  if (D.page === FACTS) return openDocsPage(FACTS);
  if (D.page === "code") return renderDocs();  // the writer is started and stopped there too
  const shown = D.written.find((p) => WRITTEN + p.id === D.page);  // the page on screen, written or checked just now
  if (shown && D.doc && (shown.updated_at !== D.doc.updated_at || D.doc.changed.length)) return openDocsPage(D.page);
  renderDocsNav();
}

const FACT_KINDS = { all: ["All facts", () => true], proposed: ["To review", (f) => f.status === "proposed"], changed: ["Code changed since", (f) => f.changed.length > 0], kept: ["Kept", (f) => f.status === "kept"], waiting: ["Kept, not on a page yet", factWaits], aside: ["Left off the pages", (f) => !!f.aside] };

function renderFacts() {
  $("docsTitle").textContent = "Facts from agents";
  $("docsAbout").textContent = "What helpers learned about the game while matching, and what each fact rests on. Agents see the ones you keep in the brief of every function they cite.";
  $("docsTools").hidden = true;
  $("docsSearch").hidden = !D.facts?.length;
  if (!D.facts) { $("docsBody").innerHTML = ""; return; }
  if (!D.facts.length) { $("docsBody").innerHTML = `${writerBox()}<p class="small">None yet. Matching helpers add them when a function shows them how a part of the game works.</p>`; return; }
  const words = D.q.toLowerCase().split(/\s+/).filter(Boolean), kind = FACT_KINDS[D.factsShown][1];
  const facts = D.facts.filter((f) => kind(f) && words.every((w) => `${f.text} ${f.evidence} ${f.author}`.toLowerCase().includes(w)));
  const limit = D.limits[FACTS] || DOC_ROWS;
  $("docsBody").innerHTML = `${writerBox()}<label class="field doc-facts-pick"><span>Show</span><select id="docFactsShown">${Object.entries(FACT_KINDS).map(([id, [title, of]]) => `<option value="${id}"${id === D.factsShown ? " selected" : ""}>${title} (${D.facts.filter(of).length.toLocaleString()})</option>`).join("")}</select></label>
    ${facts.slice(0, limit).map(docFact).join("") || `<p class="small">No fact matches.</p>`}
    ${facts.length > limit ? `<div class="list-foot"><span class="muted small">${limit.toLocaleString()} of ${facts.length.toLocaleString()} shown</span><button class="ghost small-btn" type="button" data-facts-more>Show more</button></div>` : ""}`;
}

/* Keep, dismiss or still true: said on the button at once; the answer is the new list, so nothing is asked twice. */
async function decideFact(button) {
  const slug = S.slug, id = Number(button.dataset.fact), action = button.dataset.factAct, was = button.textContent;
  const buttons = [...button.closest(".doc-fact").querySelectorAll("button[data-fact-act]")];
  buttons.forEach((b) => { b.disabled = true; });
  button.textContent = "Saving…";
  try {
    const { facts } = await postDoc(slug, { fact: id, action });
    if (S.slug !== slug || S.tab !== "docs") return;
    Object.assign(D, { facts, factsWaiting: facts.filter((f) => f.status === "proposed").length });
    if (D.doc?.facts) D.doc.facts = facts.filter((f) => f.page === D.doc.id);
    renderDocs();
  } catch (error) {
    buttons.forEach((b) => { b.disabled = false; });
    button.textContent = was;
    toast(esc(error.message), "err");
  }
}

/* Who looked at the page again since it was written, and what they found. */
const docCheck = ({ checked, cites }) => !checked?.at ? "" : `<p class="muted small docs-check">Checked again by ${esc(checked.by || "you")}, ${esc(new Date(checked.at * 1000).toLocaleString())}${checked.why ? `: ${docMarkdown(checked.why, cites).replace(/^<p>|<\/p>$/g, "")}` : ""}</p>`;

function renderWritten() {
  const doc = D.doc, about = D.written.find((p) => WRITTEN + p.id === D.page);
  $("docsTitle").textContent = doc?.title || about?.title || "";
  $("docsAbout").textContent = doc ? `Written by ${doc.author || "you"}, ${new Date((doc.written_at || doc.updated_at) * 1000).toLocaleString()}${doc.open_to_agents ? "" : ". Agents can't change it"}` : "";
  $("docsSearch").hidden = true;
  $("docsTools").hidden = !doc;
  $("docsTools").innerHTML = `<button class="ghost small-btn" type="button" data-doc-act="edit">Edit</button><button class="ghost small-btn" type="button" data-doc-act="history">History</button><button class="ghost small-btn" type="button" data-doc-act="delete">Delete</button>`;
  $("docsBody").innerHTML = doc ? `${doc.changed.length ? docChanged(doc.changed, "page", `<button type="button" class="link" data-doc-act="checked">It's still right</button>${!doc.open_to_agents ? "" : docsWriter() ? " The writer is working and will get to it." : ` <button type="button" class="link" data-writer="start">Have the writer check it</button>`}`) : ""}${docCheck(doc)}<article class="docs-written transcript-markdown">${docMarkdown(doc.body, doc.cites)}</article>
    ${doc.facts.length ? `<section class="doc-section"><h3>Facts from agents</h3>${doc.facts.map(docFact).join("")}</section>` : ""}` : "";
}

/* Drawn once for a draft, then left alone: redrawing would take the cursor out of the text. */
function renderDocEditor() {
  const draft = D.drafts[S.slug];
  $("docsTitle").textContent = draft.page ? "Edit page" : "New page";
  $("docsAbout").textContent = "Markdown. Link code with [[function_name]] and other pages with [[page:name]]: the links follow a rename. A ```mermaid block is drawn as a diagram.";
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
  renderDocsPage();
  if (!D.writing) drawDiagrams($("docsBody"));
}

function renderDocsPage() {
  if (D.writing) return renderDocEditor();
  if (D.gone) {
    $("docsTitle").textContent = D.gone.title; $("docsAbout").textContent = "";
    $("docsSearch").hidden = $("docsTools").hidden = true;
    $("docsBody").innerHTML = `<p class="notice">This page was deleted. <button type="button" class="link" data-doc-act="undelete">Put it back</button></p>`;
    return;
  }
  if (D.page === FACTS) return renderFacts();
  if (D.page.startsWith(WRITTEN)) return renderWritten();
  if (D.page.startsWith(REPO)) return renderRepository();
  $("docsTools").hidden = true;
  const about = D.pages.find((p) => p.id === D.page) || { title: "", about: "" }, doc = D.doc;
  $("docsTitle").textContent = about.title;
  $("docsAbout").textContent = about.about;
  $("docsSearch").hidden = !doc || !!doc.unavailable;
  $("docsBody").innerHTML = !doc ? `<p class="muted small">Putting this page together…</p>`
    : doc.unavailable ? `<p class="notice">${esc(doc.unavailable)}${doc.tab ? ` <a href="#/p/${esc(S.slug)}/${esc(doc.tab)}">Open ${esc(DOC_TABS[doc.tab] || doc.tab)}</a>` : ""}</p>`
    : (D.page === "code" ? writerBox() : "") + doc.sections.map(docSection).join("");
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
  else if (act === "checked") changeDoc(b, "Saving…", { action: "checked", page: D.doc.id }, (doc) => { D.doc = { ...doc, slug: S.slug, page: WRITTEN + doc.id }; renderDocs(); });
  else if (act === "undelete") restoreDoc(b, D.gone.id, 0);
  else if (act === "cancel") { delete D.drafts[S.slug]; openDocsPage(D.page); }
  return true;
}
$("docsTools").addEventListener("click", docAction);
$("docsBody").addEventListener("change", (e) => { if (e.target.id === "docFactsShown") { D.factsShown = e.target.value; renderDocs(); } });
$("docsBody").addEventListener("click", (e) => {
  if (docAction(e)) return;
  const b = e.target.closest("button");
  if (b?.dataset.docPage) return openDocsPage(b.dataset.docPage);
  if (b?.dataset.factAct) return decideFact(b);
  if (b?.dataset.writer) return b.dataset.writer === "stop" ? stopDocsWriter() : startDocsWriter(b.dataset.writer === "draft");
  if (b?.dataset.factsMore !== undefined) { D.limits[FACTS] = (D.limits[FACTS] || DOC_ROWS) + DOC_ROWS; return renderDocs(); }
  if (b?.dataset.fn) return openFn(b.dataset.fn);
  if (!b || !D.doc) return;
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
