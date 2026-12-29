/* Inside diagram.html: the page sends {id, source, look}, this answers {id, svg, width, height} or {id, error}. */
"use strict";
let font = "", drawing = Promise.resolve();

async function useFont(data) {
  if (!data || data === font) return;
  const face = new FontFace("Archivo", `url(${data})`, { weight: "400 800" });
  document.fonts.add(await face.load());  // (measured with the letters it is drawn in, or labels would be cut)
  font = data;
}

async function draw({ id, source, look }) {
  await useFont(look.font);
  const c = look.colors, family = '"Archivo", system-ui, sans-serif';
  mermaid.initialize({
    startOnLoad: false, securityLevel: "strict", htmlLabels: false, theme: "base", fontFamily: family, fontSize: 14,
    // (labels as SVG text: an <img> of a picture with HTML inside is drawn differently, or not at all, by each browser)
    flowchart: { htmlLabels: false, curve: "basis", nodeSpacing: 40, rankSpacing: 48, padding: 14, wrappingWidth: 220, useMaxWidth: false },
    sequence: { useMaxWidth: false, mirrorActors: false, actorMargin: 32, messageMargin: 38, noteMargin: 12, boxMargin: 10, wrap: true, width: 150 },
    state: { useMaxWidth: false, nodeSpacing: 44, rankSpacing: 48 }, class: { useMaxWidth: false, htmlLabels: false }, er: { useMaxWidth: false },
    gantt: { useMaxWidth: false }, pie: { useMaxWidth: false }, mindmap: { useMaxWidth: false }, timeline: { useMaxWidth: false },
    themeVariables: {
      darkMode: look.dark, background: c.panel, fontFamily: family, fontSize: "14px",
      primaryColor: c.node, primaryTextColor: c.ink, primaryBorderColor: c.accent,
      secondaryColor: c.second, secondaryTextColor: c.ink, secondaryBorderColor: c.line,
      tertiaryColor: c.group, tertiaryTextColor: c.ink, tertiaryBorderColor: c.line,
      mainBkg: c.node, nodeBorder: c.accent, nodeTextColor: c.ink, textColor: c.ink, titleColor: c.ink, lineColor: c.edge,
      clusterBkg: c.group, clusterBorder: c.line, edgeLabelBackground: c.panel, labelBackground: c.panel,
      actorBkg: c.node, actorBorder: c.accent, actorTextColor: c.ink, actorLineColor: c.line, signalColor: c.edge, signalTextColor: c.ink,
      labelBoxBkgColor: c.group, labelBoxBorderColor: c.line, labelTextColor: c.ink, loopTextColor: c.ink,
      noteBkgColor: c.note, noteBorderColor: c.noteLine, noteTextColor: c.ink, activationBkgColor: c.second, activationBorderColor: c.accent,
      transitionColor: c.edge, transitionLabelColor: c.ink, stateLabelColor: c.ink, stateBkg: c.node, compositeBackground: c.group,
      compositeTitleBackground: c.group, altBackground: c.group, specialStateColor: c.edge, innerEndBackground: c.panel, classText: c.ink,
      ...Object.fromEntries(c.slices.map((color, i) => [`pie${i + 1}`, color])), pieStrokeColor: c.panel, pieOuterStrokeColor: c.panel,
      pieSectionTextColor: c.ink, pieLegendTextColor: c.ink, pieTitleTextColor: c.ink, pieOpacity: 1,
    },
  });
  const { svg } = await mermaid.render(`diagram${id}`, source);
  const picture = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
  if (picture.nodeName !== "svg") throw new Error("the drawing isn't an SVG");
  const [, , width, height] = (picture.getAttribute("viewBox") || "0 0 600 300").split(/[\s,]+/).map(Number);
  picture.setAttribute("width", width); picture.setAttribute("height", height);
  picture.style.maxWidth = "";
  // Mermaid's shapes carry their looks as attributes and --mermaid-* variables, which a style of ours in the picture
  // overrides. The font too: a picture has no page to take its letters from.
  const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = `${font ? `@font-face { font-family: "Archivo"; src: url(${font}) format("woff2"); font-weight: 400 800; }` : ""}
    svg { ${["flowchartEdgeLabelColor", "transitionLabelColor", "classEdgeLabelColor", "erEdgeLabelColor"].map((name) => `--mermaid-${name}: ${c.ink};`).join(" ")} --mermaid-strokeWidth: 1.4px; }
    .node > rect:not([rx]), rect.actor, .statediagram-state > rect { rx: 8px; ry: 8px; }
    .cluster > rect, .cluster > rect.outer { rx: 12px; ry: 12px; }
    .statediagram-note > rect, rect.note { rx: 6px; ry: 6px; }
    .edgeLabel > rect { stroke: ${c.line}; }
    .cluster-label, text.actor, .node > text.title, .node > text.name, .pieTitleText { font-weight: 600; }`;
  picture.prepend(style);
  return { svg: new XMLSerializer().serializeToString(picture), width, height };
}

window.addEventListener("message", (event) => {
  if (event.source !== window.parent) return;
  const { id } = event.data;
  drawing = drawing.then(() => draw(event.data)).then((drawn) => window.parent.postMessage({ id, ...drawn }, "*"),
    (error) => {
      document.getElementById(`ddiagram${id}`)?.remove();  // what a failed drawing leaves behind
      window.parent.postMessage({ id, error: String(error?.message || error) }, "*");
    });
});
window.parent.postMessage({ ready: true }, "*");
