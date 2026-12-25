/* Hardware values (held_values.py): the words the reversing emulator holds in every run of this game, one a line.
   Lines the user is typing survive a refresh of the tab; another project's never show. */
let hardwareEdited = false, hardwareSlug = "", hardwareSaving = false;

const hardwareText = (values) => values.map((v) => `${v.address} ${v.value}${v.note ? " " + v.note : ""}`).join("\n");
const hardwareParse = (text) => text.split("\n").map((l) => l.trim()).filter(Boolean).map((line) => {
  const [address, value = "", ...note] = line.split(/\s+/);
  return { address, value, note: note.join(" ") };
});

function showHardwareValues(saved) {
  $("hardwarePanel").hidden = !saved.available;
  if (!saved.available) return;
  const n = saved.values.length, count = `${n} value${n === 1 ? "" : "s"} held`;
  $("hardwareContext").textContent = saved.source === "yours" ? (n ? `${count}, yours` : "None held, your choice")
    : n ? `${count}, set automatically` : "None";
  if (!hardwareEdited) $("hardwareValues").value = hardwareText(saved.values);
  $("hardwareRanges").textContent = "Can be held: " + saved.ranges.map((r) => `${r.name} (${r.start} to ${r.end})`).join(", ") + ".";
  $("hardwareReset").hidden = saved.source !== "yours";
}

async function loadHardwareValues() {
  if (!$("hardwarePanel") || S.tab !== "porting" || !S.slug || hardwareSaving) return;
  const slug = S.slug;
  if (hardwareSlug !== slug) {
    hardwareSlug = slug; hardwareEdited = false;
    $("hardwarePanel").hidden = true; $("hardwareValues").value = ""; $("hardwareStatus").textContent = "";
  }
  try {
    const saved = await api("/api/hardware-values?slug=" + encodeURIComponent(slug));
    if (S.slug === slug && !hardwareSaving) showHardwareValues(saved);
  } catch (error) {
    if (S.slug === slug) { $("hardwarePanel").hidden = false; $("hardwareStatus").textContent = error.message; }
  }
}

async function saveHardwareValues(reset = false) {
  if (hardwareSaving) return;
  const slug = S.slug, status = $("hardwareStatus"), buttons = [$("hardwareSave"), $("hardwareReset")];
  hardwareSaving = true;
  buttons.forEach((b) => { b.disabled = true; });
  status.textContent = reset ? "Going back to the automatic values…" : "Saving…";
  try {
    const body = reset ? { slug, reset: true } : { slug, values: hardwareParse($("hardwareValues").value) };
    const saved = await api("/api/hardware-values", { method: "POST", body });
    if (S.slug !== slug) return;
    hardwareEdited = false;
    showHardwareValues(saved);
    status.textContent = "Saved. The next emulator run uses " + (saved.values.length ? "them." : "none.");
  } catch (error) {
    if (S.slug === slug) status.textContent = error.message;
  } finally {
    hardwareSaving = false;
    buttons.forEach((b) => { b.disabled = false; });
    if (S.slug !== slug) loadHardwareValues();
  }
}
