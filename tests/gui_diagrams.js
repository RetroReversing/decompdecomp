// js/diagrams.js in a small page of its own: what is asked of the frame, and what is shown.
"use strict";
const assert = require("assert"), fs = require("fs"), path = require("path"), vm = require("vm");
const js = (name) => fs.readFileSync(path.join(__dirname, "../src/decompnet/app/static/js", name), "utf8");
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

class Element {
  constructor(tag) { this.tag = tag; this.style = {}; this.attributes = {}; this._html = ""; this.kids = {}; this.isConnected = true; this.classes = new Set();
    this.classList = { toggle: (name, on) => { if (on) this.classes.add(name); else this.classes.delete(name); }, contains: (name) => this.classes.has(name) }; }
  set innerHTML(html) { this._html = html; this.kids = {}; }
  get innerHTML() { return this._html; }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  querySelector(name) { return this._html.includes(`<${name}`) ? this.kids[name] ||= new Element(name) : null; }
  getContext() { return { canvas: this, fillRect() {}, getImageData: () => ({ data: [16, 32, 48, 255] }) }; }
  remove() {}
}
let onMessage, onTheme, figures = [], dialogs = [], timers = [];
const asked = [];
const frameWindow = { postMessage: (message) => asked.push(message) };
const document = {
  documentElement: {}, body: { append(frame) { frame.contentWindow = frameWindow; document.frame = frame; } },
  createElement: (tag) => new Element(tag), querySelectorAll: () => figures,
};
const context = vm.createContext({
  document, esc, console, URLSearchParams, encodeURIComponent, btoa, Uint8Array, Promise,
  window: { addEventListener: (_, f) => { onMessage = f; } }, matchMedia: () => ({ addEventListener() {} }),
  getComputedStyle: () => ({ colorScheme: "dark", getPropertyValue: () => "#102030" }),
  MutationObserver: class { constructor(f) { onTheme = f; } observe() {} },
  fetch: async () => ({ arrayBuffer: async () => new ArrayBuffer(4) }),
  setTimeout: (f) => timers.push(f), clearTimeout() {},
  dialog: (title, html) => { const body = new Element("div"); body.innerHTML = html; dialogs.push([title, html]); return body; },
});
vm.runInContext(js("diagrams.js") + "\nglobalThis.out = { Diagrams, drawDiagrams };", context);
const settle = async () => { for (let i = 0; i < 10; i++) await null; await new Promise((r) => setImmediate(r)); };
const page = (...sources) => {
  figures = [];
  return { querySelectorAll: (query) => { assert.equal(query, "pre.diagram-source"); return sources.map((textContent) => ({ textContent, replaceWith: (box) => figures.push(box) })); } };
};

(async () => {
  // Without a diagram nothing loads
  context.out.drawDiagrams(page());
  assert.equal(document.frame, undefined);

  context.out.drawDiagrams(page("flowchart TD\n A-->B", "nonsense <b>"));
  assert.equal(document.frame.attributes.sandbox, "allow-scripts");
  assert.match(figures[0].innerHTML, /progressbar/);
  onMessage({ source: {}, data: { ready: true } });  // not our frame
  await settle();
  assert.equal(asked.length, 0);
  onMessage({ source: frameWindow, data: { ready: true } });
  await settle();
  assert.equal(asked.length, 2);
  assert.equal(asked[0].source, "flowchart TD\n A-->B");
  assert.ok(asked[0].look.dark && asked[0].look.font.startsWith("data:font/woff2") && /^#[0-9a-f]{6}$/.test(asked[0].look.colors.ink));

  onMessage({ source: frameWindow, data: { id: asked[0].id, svg: "<svg/>", width: 1000, height: 200 } });
  onMessage({ source: frameWindow, data: { id: asked[1].id, error: "Error at line 1\nmore" } });
  await settle();
  const image = figures[0].querySelector("img");
  assert.ok(image.src.startsWith("data:image/svg+xml") && !figures[0].innerHTML.includes("<svg"));  // a picture, never markup
  assert.equal(image.width, 1000); assert.equal(image.style.minWidth, "750px");
  assert.ok(figures[1].classes.has("failed"));
  assert.match(figures[1].innerHTML, /can't be drawn: Error at line 1<.*nonsense &lt;b&gt;/s);

  figures[0].querySelector("button").onclick();
  assert.equal(dialogs[0][0], "Diagram");

  // A redraw of the page shows it at once, and asks nothing
  context.out.drawDiagrams(page("flowchart TD\n A-->B"));
  assert.ok(figures[0].querySelector("img")); assert.equal(asked.length, 2);

  // Another theme: drawn again in its colours
  context.getComputedStyle = () => ({ colorScheme: "light", getPropertyValue: () => "#fff" });
  context.document.createElement = (tag) => { const e = new Element(tag); e.getContext = () => ({ canvas: e, fillRect() {}, getImageData: () => ({ data: [255, 255, 255, 255] }) }); return e; };
  onTheme();
  await settle();
  assert.equal(asked.length, 3); assert.equal(asked[2].look.dark, false);

  // The other scripts: only a mermaid fence is one, and its [[boxes]] aren't links
  const markdown = vm.createContext({ esc, escape: esc });
  vm.runInContext(js("transcripts.js").match(/^function transcriptMarkdown[\s\S]*?^}/m)[0] + "\n" + js("docs.js").match(/^function docMarkdown[\s\S]*?^}/m)[0]
    + "\nconst D = { pages: [] }, WRITTEN = '';", markdown);
  const html = vm.runInContext("docMarkdown('```mermaid\\na[[load]]\\n```\\n\\n```c\\nint a;\\n```\\n\\n[[load]]', { load: { kind: 'function' } })", markdown);
  assert.match(html, /<pre class="diagram-source"><code>a\[\[load\]\]<\/code><\/pre>/);
  assert.match(html, /<pre><code>int a;/); assert.match(html, /data-fn="load"/);
})().catch((error) => { console.error(error); process.exit(1); });
