/* Mermaid diagrams in Markdown (```mermaid), in the app's own colours and letters: `drawDiagrams(box)` turns each
   <pre class="diagram-source"> transcriptMarkdown left in the box into a picture.
   Mermaid writes styles into what it draws, which this page's rules forbid, and its input may be somebody else's
   repository. So it runs in a sandboxed frame (diagram.html) that has no way to the app, and what comes back is shown as
   an <img>, where nothing in an SVG can run. The frame, and the 2.7 MB library, load with the first diagram.
   A picture is kept by its text and colours: pages are redrawn while agents work, and mustn't flicker. */
const DIAGRAM_WAIT_MS = 20000;
const Diagrams = { frame: null, ready: null, next: 0, waiting: new Map(), drawn: new Map(), colors: null, font: null };

function diagramFrame() {
  return Diagrams.ready ||= new Promise((resolve, reject) => {
    const frame = Diagrams.frame = document.createElement("iframe");
    frame.setAttribute("sandbox", "allow-scripts");
    frame.setAttribute("aria-hidden", "true");
    frame.tabIndex = -1;
    frame.className = "diagram-frame";  // off the page, not hidden: a hidden one can't measure its text
    frame.src = "/assets/diagram.html";
    const late = setTimeout(() => { frame.remove(); Diagrams.ready = null; reject(new Error("The diagram renderer didn't start.")); }, DIAGRAM_WAIT_MS);
    Diagrams.started = () => { clearTimeout(late); resolve(frame); };
    document.body.append(frame);
  });
}

window.addEventListener("message", (event) => {
  if (!Diagrams.frame || event.source !== Diagrams.frame.contentWindow) return;
  if (event.data?.ready) return Diagrams.started();
  const done = Diagrams.waiting.get(event.data?.id);
  Diagrams.waiting.delete(event.data?.id);
  done?.(event.data);
});

const diagramDark = () => getComputedStyle(document.documentElement).colorScheme.includes("dark");

/* The theme's colours as plain numbers: Mermaid works out shades itself and doesn't know oklch(). */
function diagramColors() {
  const theme = getComputedStyle(document.documentElement), canvas = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  canvas.canvas.width = canvas.canvas.height = 1;
  const read = (name) => { canvas.fillStyle = theme.getPropertyValue(name).trim(); canvas.fillRect(0, 0, 1, 1); return [...canvas.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const mix = (a, b, part) => `#${a.map((v, i) => Math.round(v * part + b[i] * (1 - part)).toString(16).padStart(2, "0")).join("")}`;
  const slices = ["--cc-1", "--cc-4", "--cc-5", "--cc-6", "--cc-3", "--cc-7"].map(read);
  const panel = read("--panel"), ink = read("--ink"), accent = read("--hl"), note = read("--work"), dark = diagramDark();
  return { panel: mix(panel, panel, 1), ink: mix(ink, ink, 1), node: mix(accent, panel, dark ? 0.16 : 0.14), accent: mix(accent, ink, dark ? 0.8 : 0.75),
    second: mix(accent, panel, 0.3), group: mix(ink, panel, 0.04), line: mix(ink, panel, 0.25), edge: mix(ink, panel, 0.6),
    note: mix(note, panel, 0.12), noteLine: mix(note, panel, 0.55),
    slices: [0.55, 0.3].flatMap((part) => slices.map((color) => mix(color, panel, part))) };
}

async function diagramFont() {
  if (Diagrams.font === null) {
    try {
      const bytes = new Uint8Array(await (await fetch("/assets/fonts/Archivo-400_800.woff2")).arrayBuffer());
      let text = "";
      for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192));
      Diagrams.font = `data:font/woff2;base64,${btoa(text)}`;
    } catch { Diagrams.font = ""; }  // the system's letters do
  }
  return Diagrams.font;
}

/* {url, width, height} or {error} of a diagram's text, asked for once however often it is on screen. */
function diagramPicture(source) {
  const colors = diagramColors(), key = JSON.stringify(colors) + source;
  if (!Diagrams.drawn.has(key)) {
    if (Diagrams.drawn.size > 60) Diagrams.drawn.delete(Diagrams.drawn.keys().next().value);
    const entry = { result: null };
    entry.promise = (async () => {
      try {
        const [frame, font] = await Promise.all([diagramFrame(), diagramFont()]), id = ++Diagrams.next;
        const said = await new Promise((resolve) => {
          Diagrams.waiting.set(id, resolve);
          setTimeout(() => { if (Diagrams.waiting.delete(id)) resolve({ error: "It took too long to draw." }); }, DIAGRAM_WAIT_MS);
          frame.contentWindow.postMessage({ id, source, look: { colors, font, dark: diagramDark() } }, "*");
        });
        entry.result = said.error ? { error: said.error } : { url: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(said.svg)}`, width: said.width, height: said.height };
      } catch (error) {
        Diagrams.drawn.delete(key);  // the renderer, not the diagram: the next look tries again
        entry.result = { error: error.message };
      }
      return entry.result;
    })();
    Diagrams.drawn.set(key, entry);
  }
  return Diagrams.drawn.get(key);
}

function showDiagram(box, source, picture) {
  box.classList.toggle("failed", !!picture.error);
  box.removeAttribute("aria-busy");
  if (picture.error) {
    box.innerHTML = `<p class="muted small">This diagram can't be drawn: ${esc(picture.error.split("\n")[0])}</p><pre><code>${esc(source)}</code></pre>`;
    return;
  }
  box.innerHTML = `<button type="button" title="Open larger"><img alt=""></button>`;
  const image = box.querySelector("img"), button = box.querySelector("button");
  Object.assign(image, { src: picture.url, alt: `Diagram: ${source}`, width: Math.ceil(picture.width), height: Math.ceil(picture.height) });
  // A wide one shrinks only while its letters can be read; past that it scrolls
  image.style.minWidth = `${Math.ceil(picture.width * 0.75)}px`;
  button.onclick = () => {
    const body = dialog("Diagram", `<div class="diagram-large"><img alt=""></div><details class="panel settings-disclosure"><summary class="panel-head"><h2>Its text</h2></summary><div class="pad"><pre class="code">${esc(source)}</pre></div></details>`, "diagram");
    const large = body.querySelector("img");
    Object.assign(large, { src: picture.url, alt: image.alt, width: image.width, height: image.height });
  };
}

function drawDiagram(box, source) {
  const entry = diagramPicture(source);
  box._source = source; box._entry = entry;
  if (entry.result) return showDiagram(box, source, entry.result);
  if (!box.innerHTML) box.innerHTML = `<div class="workbar" role="progressbar" aria-label="Drawing the diagram"><i></i></div>`;
  box.setAttribute("aria-busy", "true");
  entry.promise.then((picture) => { if (box.isConnected && box._entry === entry) showDiagram(box, source, picture); });
}

function drawDiagrams(within) {
  for (const pre of within.querySelectorAll("pre.diagram-source")) {
    const box = document.createElement("figure"), source = pre.textContent;
    box.className = "diagram";
    pre.replaceWith(box);
    drawDiagram(box, source);
  }
}

function recolorDiagrams() { document.querySelectorAll("figure.diagram").forEach((box) => { if (box._source) drawDiagram(box, box._source); }); }
new MutationObserver(recolorDiagrams).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", recolorDiagrams);
