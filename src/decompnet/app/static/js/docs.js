/* The Docs tab: pages the app writes from what the project already recorded about its game (app/docs_view.py). Every
   page is sections of typed columns, drawn by the one table here; a count of functions opens them in the side drawer.
   D keeps the page, the search and each table's order while the tab is redrawn. */
const D = { slug: null, page: "code", pages: [], doc: null, q: "", sorts: {}, limits: {}, request: 0 };
const DOC_ROWS = 100;
const DOC_RETRY_MS = 1500;  // a page still being built answers 503 (ReadPending): ask again
const docNumeric = new Set(["num", "bytes", "addr", "fns"]);

const docsHere = (slug, request) => S.slug === slug && S.tab === "docs" && D.request === request;
const docsUrl = (slug, more) => `/api/docs?slug=${encodeURIComponent(slug)}${more}`;

async function loadDocs(slug) {
  if (!slug) return;
  if (D.slug !== slug) Object.assign(D, { slug, doc: null, q: "", sorts: {}, limits: {} });
  $("docsSearch").value = D.q;
  if (!D.pages.length) {
    try { D.pages = (await api(docsUrl(slug, ""))).pages; }
    catch (error) { if (S.slug === slug && S.tab === "docs") docsError(error); return; }
    if (S.slug !== slug || S.tab !== "docs") return;
  }
  return openDocsPage(D.page);
}

/* The last built page at once, then a fresh one in its place: reading a large game's types takes seconds. */
async function openDocsPage(id) {
  const slug = S.slug, request = ++D.request;
  if (D.page !== id || D.doc?.slug !== slug) D.doc = null;
  D.page = id;
  $("docsError").hidden = true;
  $("docsWork").hidden = false;
  renderDocs();
  try {
    if (!D.doc) {
      const saved = await api(docsUrl(slug, `&page=${id}&cached=1`)).catch(() => ({ cache_miss: true }));
      if (!docsHere(slug, request)) return;
      if (!saved.cache_miss) { D.doc = { ...saved, slug }; renderDocs(); }
    }
    for (;;) {
      try {
        const fresh = await api(docsUrl(slug, `&page=${id}`));
        if (!docsHere(slug, request)) return;
        D.doc = { ...fresh, slug };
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
  D.page = id; D.q = "";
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

function renderDocs() {
  if (S.tab !== "docs") return;
  $("docsNav").innerHTML = D.pages.map((p) => `<button type="button" data-doc-page="${esc(p.id)}" class="${p.id === D.page ? "on" : ""}"${p.id === D.page ? ` aria-current="page"` : ""}>${esc(p.title)}</button>`).join("");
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

$("docsNav").addEventListener("click", (e) => { const b = e.target.closest("[data-doc-page]"); if (b) { D.q = $("docsSearch").value = ""; openDocsPage(b.dataset.docPage); } });
$("docsSearch").addEventListener("input", () => { D.q = $("docsSearch").value; D.limits = {}; renderDocs(); });
$("docsBody").addEventListener("click", (e) => {
  const b = e.target.closest("button");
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
