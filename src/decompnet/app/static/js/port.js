/* The Porting tab (docs/PORTING.md): what still stands between a game and a PC port, as a checklist of steps, each
   with how far along it is and the button that does it. Read-only; asked for only while the tab is open. */
let portEpoch = 0;
let portRenderedSlug = null;
let lastPortReport = null;
let portBuild = {slug: null, mode: "compatibility", runtime: "wasm", exportable: true};

function portBuildRequest() {
  const {mode, runtime} = portBuild.slug === S.slug ? portBuild : {mode: "compatibility", runtime: "wasm", exportable: true};
  return {build_mode: mode, runtime};
}

function portBuildAvailable() {
  return !!portBuildRequest().runtime;
}

function updatePortBuildActions() {
  $("portPlay").disabled = !!playJob || !portBuildAvailable();
  if ($("portBeside")) $("portBeside").disabled = !!playJob || !portBuildAvailable();
  if (exportState?.slug === S.slug) renderExportControls(exportState);
}

function portRadio(group, option, value, onChange) {
  const disabled = option.playable === false;
  const label = document.createElement("label");
  label.className = "port-runtime" + (disabled ? " unavailable" : "");
  const radio = document.createElement("input");
  radio.type = "radio"; radio.name = group; radio.value = option.id;
  radio.disabled = disabled; radio.checked = option.id === value;
  radio.addEventListener("change", () => { if (radio.checked && !radio.disabled) onChange(option.id); });
  const text = document.createElement("span");
  const name = document.createElement("b"); name.textContent = option.name;
  const summary = document.createElement("span"); summary.className = "small muted"; summary.textContent = option.summary;
  text.append(name, summary);
  if (option.status) {
    const status = document.createElement("span"); status.className = "small port-runtime-status";
    status.textContent = option.status;
    text.append(status);
  }
  label.append(radio, text);
  return label;
}

function renderPortBuildChoices(modes) {
  const panel = $("portBuildChoices"), pickers = $("portBuildPickers");
  panel.hidden = !modes.length;
  if (!modes.length) {
    pickers.replaceChildren();
    updatePortBuildActions();
    return;
  }
  if (!modes.some((mode) => mode.id === portBuild.mode)) portBuild.mode = modes[0].id;
  const modePicker = document.createElement("fieldset"); modePicker.className = "port-runtimes";
  const modeLegend = document.createElement("legend"); modeLegend.textContent = "Build mode";
  modePicker.append(modeLegend);
  const runtimePicker = document.createElement("fieldset"); runtimePicker.className = "port-runtimes";
  const runtimeLegend = document.createElement("legend"); runtimeLegend.textContent = "Runtime";
  function renderRuntimePicker() {
    const options = modes.find((mode) => mode.id === portBuild.mode).runtimes;
    if (!options.some((r) => r.id === portBuild.runtime && r.playable)) {
      portBuild.runtime = options.find((r) => r.playable)?.id ?? null;
    }
    portBuild.exportable = options.some((r) => r.id === portBuild.runtime && (r.exportable ?? r.playable));
    runtimePicker.replaceChildren(runtimeLegend, ...options.map((r) => {
      const needs = r.missing.length ? `Needs ${r.missing.join(", ")}.` : "";
      const status = r.playable ? (r.exportable === false ? "Available for desktop Play." : "Available for Play and Export.")
        : [r.built ? "" : "Planned for this build mode.", needs].filter(Boolean).join(" ");
      return portRadio("portRuntime", {...r, status}, portBuild.runtime, (id) => {
        portBuild.runtime = id;
        portBuild.exportable = r.exportable ?? r.playable;
        updatePortBuildActions();
      });
    }));
    updatePortBuildActions();
  }
  for (const mode of modes) {
    modePicker.append(portRadio("portBuildMode", mode, portBuild.mode, (id) => {
      portBuild.mode = id;
      renderRuntimePicker();
      if (lastPortReport) {
        updatePortStageEmphasis();
        renderPortNextAction(lastPortReport);
      }
    }));
  }
  pickers.replaceChildren(modePicker, runtimePicker);
  renderRuntimePicker();
}

function portRow(label, value) {
  const row = document.createElement("li");
  const name = document.createElement("span"); name.className = "muted"; name.textContent = label + ": ";
  const text = document.createElement("span"); text.textContent = value;
  row.append(name, text);
  return row;
}

function renderPortReadiness(report) {
  const code = report.code;
  $("portKit").textContent = report.kit ? `Kit: ${report.kit.name}. ${report.kit.summary}`
    : report.native_port ? `${report.console} needs no port kit: its native port has a hardware layer of its own and reads the ROM's data as it plays.`
    : `${report.console} has no port kit yet; the counts below don't depend on one.`;
  const facts = $("portFacts");
  facts.replaceChildren(
    portRow("Functions", `${code.total.toLocaleString()}, ${code.c.toLocaleString()} in C`),
    portRow("Library code", `${code.replaced} the kit replaces, ${code.native} compiled as it is, `
      + `${code.glue || 0} the port's glue supplies, ${code.library_other} other`),
    portRow("The game's own without C", `${code.game_asm} in assembly, ${code.open} not matched`
      + (code.unread ? `, ${code.unread} matched without readable C` : "")),
    portRow("Data reached by address", report.data.checked === false ? report.limitations.data : `${report.data.symbols.toLocaleString()} symbols`
      + (report.data.units ? ` (${report.data.units.toLocaleString()} data units already in C)` : "")),
    portRow("Addresses written as numbers", `${report.addresses.literals} in ${report.addresses.functions} functions`),
    portRow("ROM outside code", report.rom_data.available === false ? "not measured for this source project" : `${report.rom_data.bytes.toLocaleString()} bytes`
      + (report.rom_data.scanned ? `, ${report.rom_data.unshaped.toLocaleString()} of them not yet recognised by ROM Explorer`
        : ", not yet scanned by ROM Explorer")));
  if (report.source) facts.append(portRow("Project source", `${report.source.files} unit files read`
    + (report.source.inferred ? `, ${report.source.inferred} paths inferred from unit names` : "")
    + "; function bodies inspected without recompiling"));
  if (report.graphics.length) facts.append(portRow("Graphics microcode", report.graphics.map((g) =>
    `${g.name}${g.variant ? "." + g.variant : ""} ${g.version} (${g.support})`).join(", ")));
  if (report.audio.library) facts.append(portRow("Audio", report.audio.need));
  const pc = report.pc;
  facts.append(portRow("Compiled for a PC", report.limitations?.compiles || (!pc ? "not yet: Compile for PC lists what a port build refuses"
    : `${(pc.ok + pc.warned).toLocaleString()} of ${pc.total.toLocaleString()} functions compile, ${pc.failed} don't`
      + `, ${pc.warned} cast pointers to 32-bit integers (${new Date(pc.checked_at * 1000).toLocaleString()})`)));
  for (const k of pc ? pc.kinds : []) facts.append(portRow(`  ${k.kind}`, `${k.functions}: ${k.about}. `
    + k.examples.join(", ") + (k.functions > k.examples.length ? ", ..." : "")));
  const link = report.link;
  if (link) {
    facts.append(portRow("Linked for a PC", `${link.undefined.toLocaleString()} symbols needed and defined nowhere`
      + (link.provided ? `, ${link.provided} more ${report.native_port ? "the port supplies" : "the kit provides"}` : "")
      + (link.duplicates.length ? `, ${link.duplicates.length} defined twice` : "")
      + (link.zeroed ? `; ${link.zeroed.toLocaleString()} pieces of zeroed memory defined in port/src` : "")
      + (link.unread ? ` (${link.unread} functions don't compile yet, so what they need isn't known)` : "")));
    for (const g of link.groups) facts.append(portRow(`  ${g.kind}`, `${g.symbols} (needed by ${g.users} functions): `
      + `${g.about}. ` + g.examples.join(", ") + (g.symbols > g.examples.length ? ", ..." : "")));
    if (link.duplicates.length) facts.append(portRow("  defined twice", link.duplicates.slice(0, 8)
      .map((d) => `${d.name} (${d.in.join(", ")})`).join("; ")));
  }
  if (link && report.native_port) for (const [label, value] of nativePortFacts(link)) facts.append(portRow(label, value));
  const calls = report.calls;
  if (calls && calls.calls) {
    facts.append(portRow("Matched but suspicious", `${calls.calls.toLocaleString()} calls in `
      + `${calls.functions.toLocaleString()} functions disagree with the function they call (last ${recompilerOf(report).plays ? "build of your matched C" : "WebAssembly build"})`));
    for (const k of calls.kinds) facts.append(portRow(`  ${k.about}`, `${k.calls} calls in ${k.functions} functions: `
      + `${k.why}. ` + k.examples.join(", ") + (k.calls > k.examples.length ? ", ..." : "")));
  }
  const behaviour = report.behaviour;
  if (behaviour) {
    facts.append(portRow("Behaves like the original", `${behaviour.same.toLocaleString()} the same`
      + (behaviour.return_addresses ? ` (${behaviour.return_addresses} storing a return address C doesn't have)` : "")
      + ", "
      + `${behaviour.differs} differ, ${behaviour.not_reached.toLocaleString()} not reached, ${behaviour.errors} couldn't `
      + `run${behaviour.inconclusive ? `, ${behaviour.inconclusive} can't be compared` : ""} `
      + `(each matched function's first call in ${behaviour.settings.vis} ${behaviour.unit || "VIs"}; `
      + `${new Date(behaviour.at * 1000).toLocaleString()})`));
    if (behaviour.examples.length) facts.append(portRow("  differ", behaviour.examples.join("; ")
      + (behaviour.differs > behaviour.examples.length ? "; ..." : "")));
    const varied = behaviour.variations;
    if (varied) facts.append(portRow("  with changed arguments and fields", `${varied.ran.toLocaleString()} variations of `
      + `${varied.functions.toLocaleString()} functions' calls run, ${varied.inconclusive.toLocaleString()} can't be compared; `
      + `${varied.differing.length.toLocaleString()} functions differ on one, maybe with values the game never passes`));
  }
  const recomp = report.recomp;
  if (recomp) {
    facts.append(portRow(`Recompiled (${recomp.tool || recompilerOf(report).name})`, `${recomp.functions.toLocaleString()} of the split's functions and `
      + `${recomp.found} it doesn't list, as C in ${recomp.files} files: ${recomp.stubs} set aside as stubs, `
      + `${recomp.runtime} for the runtime to provide, `
      + (recomp.errors ? `${recomp.errors} compile error${recomp.errors === 1 ? "" : "s"}` : "the C compiles")
      + ` (${new Date(recomp.at * 1000).toLocaleString()})`));
    if (recomp.check) facts.append(portRow("  played both ways", recompileCheckText(recomp.check)));
    for (const error of recomp.error_examples || []) facts.append(portRow("  compile error", error));
    if (recomp.stub_examples.length) facts.append(portRow("  set aside", recomp.stub_examples.join(", ")
      + (recomp.stubs > recomp.stub_examples.length ? ", ..." : "")));
    if (recomp.ram_blocks) facts.append(portRow("  code in RAM", `${recomp.ram_blocks.toLocaleString()} translated `
      + "blocks were copied to RAM: they have no ROM address, so none is offered for the split"));
    if (recomp.found_examples.length) facts.append(portRow("  not in the split", recomp.found_examples.join(", ")
      + (recomp.found > recomp.found_examples.length ? ", ..." : "")));
  }
  const shift = report.shiftability;
  if (shift && shift.total) {
    facts.append(portRow("Survives size changes", `${shift.passed} of ${shift.total} shifted builds pass`
      + (shift.failed ? `, ${shift.failed} failed` : "")
      + ` (+0x${(shift.settings?.delta || 0).toString(16).toUpperCase()} bytes; `
      + `${new Date(shift.at * 1000).toLocaleString()})`));
  }
  const assets = report.assets;
  if (assets) facts.append(portRow("Asset map", `${assets.resources} resources, `
    + Object.entries(assets.groups).map(([g, b]) => `${g} ${b.toLocaleString()} bytes`).join(", ")
    + (assets.unknown ? `; ${assets.unknown.toLocaleString()} bytes ROM Explorer can't name yet` : "")
    + (assets.written ? ` (written to ${assets.folder})` : ", not written yet")
    + (assets.extracted && assets.extracted.current
      ? `; extracted: ${assets.extracted.mapped} of ${assets.extracted.total} are the ROM's bytes` : "")));
  lastPortReport = report;
  renderPortBuildChoices(report.build_modes || []);
  renderPortSteps(report);
  renderCheckSides(report);
  renderPortNextAction(report);
  renderScreenshotSheet(report);
  renderPlaythrough(report);
  renderRecompileDiscoveries(report.recomp);
  portRenderedSlug = S.slug;
  attachPlay(report.play);
  if (report.pictures_available && picturesOptionsSlug !== S.slug) { picturesOptionsSlug = S.slug; loadPictureOptions(S.slug); }
  if (report.state_available && stateOptionsSlug !== S.slug) { stateOptionsSlug = S.slug; fillStateOptions(report.state?.settings); }
  renderTraceCard(report);
  const todo = $("portBlockers");
  todo.replaceChildren(...report.blockers.map((b) => { const li = document.createElement("li"); li.textContent = b; return li; }));
  $("portReady").textContent = report.ready ? "Nothing found in the way of a port." : "Next, in order";
}

/* A log with what beginWork and showJobError put before it (its status line, progress bar and error), moved
   together: a refresh that moved the log alone left a running build's bar in the step list it replaced. The log
   moves in its frame (base.js, frameJoblog): moving the pre alone left its Copy button behind in an empty frame. */
const withWork = (log) => [log._workStatus, log._workBar, log._errorBox, log._frame || log].filter(Boolean);

const pct = (part, whole) => (whole > 0 ? Math.max(0, Math.min(100, Math.round(100 * part / whole))) : null);

// The console's static recompiler, as the server names it (app/recompile.py, about). A report saved by an older
// version has none: the fresh one that follows does.
const recompilerOf = (report) => report?.recompiler || {name: "the recompiler", about: "", eta: "", plays: false};

function recompileCheckText(check) {
  const steps = check.fallback_steps;
  const picture = check.match == null ? `The comparison with the interpreted game didn't finish: ${check.error}`
    : check.match ? `The picture after ${check.frames.toLocaleString()} frames is the same as the interpreted game's`
      : `The picture after ${check.frames.toLocaleString()} frames differs from the interpreted game's`;
  return picture + (steps == null ? "" : steps ? `; ${steps.toLocaleString()} instructions still ran interpreted` : "; nothing ran interpreted");
}

function recompileStep(report) {
  const result = report.recomp, tool = recompilerOf(report);
  const success = result?.succeeded != null;
  const share = success && result.total > 0 ? Math.floor(100 * result.succeeded / result.total) : null;
  return {
    title: "Recompile It", stage: "play", eta: tool.eta, pct: share, diagnostic: true,
    emptyMeter: report.recomp_available && !success,
    count: success ? `${result.succeeded.toLocaleString()} of ${result.total.toLocaleString()} functions recompiled successfully`
      : result ? `Run ${tool.name} again to measure how many functions recompile successfully.` : "",
    status: recompileRun?.slug === S.slug ? (recompileRun.adding ? "Adding functions…" : "Recompiling…")
      : null,
    unavailable: !report.recomp_available,
    detail: report.recomp_available
      ? tool.about
      : report.mode === "project" ? "This project starts from source files. Recompilation needs an imported ROM."
        : "This console needs a supported static recompiler to check its ROM split.",
    summary: result?.check ? `${result.found ? `${result.found.toLocaleString()} functions found outside the split · ` : ""}${result.stubs.toLocaleString()} set aside · ${recompileCheckText(result.check)}.` : result ? `${result.found} functions found outside the split · ${result.stubs} set aside · ${result.errors} compile error${result.errors === 1 ? "" : "s"}. See the full report for examples.` : "",
    buttons: report.recomp_available ? ["portRecompile", "portRecompileStop"] : [],
    logs: report.recomp_available ? ["portRecompileLog", "portDiscoveries"] : [],
  };
}

/* The steps, from the report: each {title, pct (null: done or not, no share to show), detail, buttons and logs (the
   panel's own elements, moved into the step)}. */
// Fix calls by old names has work only where the link check found a call to a renamed function or to a static one;
// it stays while it runs, so a refresh doesn't drop its button mid-job.
function needsRenamedCalls(link) {
  return !!link?.groups?.some((g) => g.kind === "renamed" || g.kind === "static") || !!$("portRenameCalls")?.disabled;
}

// The same stage where the console has a native port of its own (GBA), which has no kit and reads the ROM's data as it plays.
const NATIVE_STAGE_NOTE = "What the Direct 64-bit C port mode needs before it can play; the other modes don't need it";
const PORT_STAGES = [
  { id: "play", title: "1. Play & Test Now", note: "Build and run the game in compatibility mode" },
  { id: "verify", title: "2. Verify Accuracy", note: "Compare runtime rendering, behaviour, state, and sound against the console" },
  { id: "shift", title: "3. Shiftability & Modding", note: "Confirm the game survives code and data size changes" },
  { id: "direct", title: "4. Direct 64-bit Native Port", note: "Required for a native 64-bit C port (libultraship / Torch); optional for compatibility mode" },
];

// What this console's check can shift (app/shiftability_check.py): its sections go in the step's text and, unless
// you changed them, its Settings.
const SHIFT_SECTIONS = ["text", "data", "rodata", "bss", "rom"];
function shiftSections(report) {
  const all = report.shiftability_sections?.length ? report.shiftability_sections : [...SHIFT_SECTIONS, "port_data"];
  const sections = all.filter((s) => s !== "port_data");
  const input = $("portShiftabilitySections"), portData = $("portShiftabilityPortData"), field = $("portShiftabilityPortDataField");
  if (input && (!input.value || input.value === (input.dataset.auto || SHIFT_SECTIONS.join(",")))) input.value = input.dataset.auto = sections.join(",");
  if (field) field.hidden = !all.includes("port_data");
  if (portData && !all.includes("port_data")) portData.checked = false;
  const names = sections.map((s) => s === "rom" ? "ROM offsets" : `.${s}`);
  return names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join("");
}

function portSteps(report) {
  const code = report.code, pc = report.pc, link = report.link, assets = report.assets, calls = report.calls;
  const behaviour = report.behaviour, compared = behaviour ? behaviour.same + behaviour.differs : 0, pictures = report.pictures;
  const unfilled = report.state?.unfilled?.length || 0;
  const unfilledLabel = `${unfilled.toLocaleString()} ${unfilled === 1 ? "variable" : "variables"}`;
  const state = report.state, sound = report.sound, scan = report.render_scan, shift = report.shiftability, order = report.byte_order;
  const library = code.replaced + code.native + (code.glue || 0);
  const remainingCount = (code.game_asm || 0) + (code.open || 0);
  const remainingLabel = code.game_asm && code.open ? `${code.game_asm} still in assembly, ${code.open} not matched yet`
    : code.game_asm ? `${code.game_asm} still in assembly` : code.open ? `${code.open} not matched yet` : "";
  const hasRemainingNames = !!((report.names?.open?.length || 0) + (report.names?.game_asm?.length || 0));
  if (report.shiftability_available) shiftSections(report);
  const accuracy = report.accuracy;  // what Check pictures, state and sound compare, where it isn't the port and the console
  const romStale = !!report.rom_data?.stale;
  // A console whose recompiler plays the game (GBA) has no WebAssembly build, which these steps read or run.
  const wasm = !recompilerOf(report).plays;
  // each check is switched on for a console once it works there (Console.emulator_checks)
  const stateChecked = report.state_available ?? report.pictures_available, soundChecked = report.sound_available ?? report.pictures_available;

  const steps = [
    // Stage 1: Play & Test Now
    recompileStep(report),
    { title: "Play it", stage: "play", eta: wasm ? "~1–3 min first build" : "", pct: null, play: true,
      detail: wasm ? "Play your last save using the selected build mode and runtime. Building also unlocks Calls agree and runtime checks."
        : report.matched_build_available ? matchedBuildText(report.matched_build)
        : `Play the game in ${recompilerOf(report).name}'s window, recompiled from your ROM. Your matched C isn't in it. The first time translates the game.`,
      drawer: report.matched_build ? {label: `${report.matched_build.from_c.toLocaleString()} of ${report.matched_build.functions.toLocaleString()} functions`,
        title: "Show which functions run from your C, why the others don't, and switch one to the ROM's own code", open: () => openMatchedBuild()} : null,
      buttons: wasm ? ["portPlay", "portBeside", "portStop"] : ["portPlay", "portStop"],
      logs: ["portPlayLog"] },
    ...(!wasm && !report.matched_build_available ? [] : [{ title: "Calls agree with what they call", stage: "play", eta: "~30s", pct: calls ? pct(code.total - calls.functions, code.total) : null,
      detail: calls ? ((calls.calls ? `${calls.calls.toLocaleString()} calls in ${calls.functions.toLocaleString()} `
        + "functions match but disagree with the function they call: a port can behave differently there"
        : "every call agrees with the function it calls")
        + (calls.unmatched_calls ? ` (${calls.unmatched_calls.toLocaleString()} more to ${(calls.unmatched_callees || 0).toLocaleString()} unmatched functions, resolved as they are matched)` : ""))
        : wasm ? "after Play builds the game" : "after Play builds your matched C",
      drawer: calls?.callees?.length ? {label: `${calls.calls.toLocaleString()} calls`,
        title: "Show the functions their callers disagree with, and why Make calls agree kept their C", open: () => openPortCallees(calls.callees, report.calls_fixable !== false)} : null,
      help: {title: "What it means for calls to disagree", html: wasm ? CALLS_HELP : CALLS_HELP_MATCHED},
      buttons: calls && calls.calls && report.calls_fixable !== false ? ["portFixCalls"] : [], logs: ["portFixCallsLog"] }]),

    // Stage 2: Verify Accuracy
    ...(report.mode === "project" || !wasm ? [] : [{ title: "Draws without faults", stage: "verify", eta: "~20–60s",
      pct: scan ? (scan.frames ? pct(scan.frames - scan.flagged, scan.frames) : 0) : null,
      detail: !scan ? "not scanned yet: Scan for rendering faults runs the game with a scripted controller and looks through its frames"
        : !scan.frames ? `0 frames drawn in ${scan.settings.seconds} seconds: the port may have stalled at boot or needs a longer run`
          + (scan.stopped ? `; stopped early: ${scan.stopped}` : "")
        : `${scan.flagged.toLocaleString()} of ${scan.frames.toLocaleString()} frames look wrong (every ${scan.settings.every}th frame of `
          + `${scan.settings.seconds} seconds)` + (scan.stopped ? `; the game stopped early: ${scan.stopped}` : ""),
      scanFlagged: scan?.runs || 0,
      buttons: ["portScan", "portScanStop", "portScanSettings"], logs: ["portScanLog"] }]),
    { title: "Pictures match the console", stage: "verify", eta: "~1–3 min", pct: pictures ? pct(pictures.same, pictures.compared) : null,
      detail: !report.pictures_available ? "not checked on this console yet"
        : !pictures ? accuracy?.pictures || "not checked yet: Check pictures draws the console's frames and the port's from memory and compares them"
        : `${pictures.same.toLocaleString()} of ${pictures.compared.toLocaleString()} pictures match (${pictures.exact} identical, `
          + `${pictures.shifted} within ${pictures.settings.tolerance} px)` + (pictures.differ ? `, ${pictures.differ} differ` : "")
          + (pictures.machine ? `; ${pictures.machine} can't be judged (they depend on the machine or its timing)` : "")
          + (pictures.sentence ? `. ${pictures.sentence}` : ""),
      drawer: pictures?.differing?.length ? {label: `${pictures.differ} differ`,
        title: "Show the pictures that differ: the console's, the port's and their difference", open: () => openPortPictures(pictures)} : null,
      buttons: report.pictures_available ? ["portPictures", "portPicturesStop", "portPicturesSettings"] : [],
      logs: ["portPicturesLog"] },
    { title: "Behaves like the original", stage: "verify", eta: "~1–3 min", pct: compared ? pct(behaviour.same, compared) : null,
      detail: !report.behaviour_available ? "not checked on this console yet: it needs an emulator that records calls, and a build of your C that can replay them"
        : !behaviour ? "not checked yet: Check behaviour runs each matched function's first call both ways"
        : `${behaviour.same.toLocaleString()} of ${compared.toLocaleString()} functions the game reached behave the same`
          + (behaviour.differs ? `, ${behaviour.differs} differ` : "")
          + (behaviour.inconclusive ? `, ${behaviour.inconclusive} can't be compared` : "")
          + `; ${behaviour.not_reached.toLocaleString()} not reached in ${behaviour.settings.vis} ${behaviour.unit || "VIs"}`,
      drawer: behaviour?.variations?.differing.length ? { label: `${behaviour.variations.differing.length} differ when varied`,
        title: "Show the functions that differ once their recorded call is changed", open: () => openBehaviourVariations(behaviour.variations) } : null,
      buttons: report.behaviour_available ? ["portBehaviour", "portBehaviourStop", "portBehaviourSettings"] : [],
      logs: ["portBehaviourLog"] },
    { title: "Game state matches the console", stage: "verify", eta: "~1–3 min", pct: state ? pct(state.frames - state.differing_frames, state.frames) : null,
      detail: !stateChecked ? "not checked on this console yet"
        : !state ? accuracy?.state || "not checked yet: Check state reads the game's structs from the console's memory and the port's at the same frames and names the first that differs"
        : (state.first ? state.sentence + ` (${state.differences.toLocaleString()} differences in ${state.differing_frames} of ${state.frames} frames)`
          : `the ${state.frames} frames read hold the same state`
            + (state.machine ? ` (${state.machine.toLocaleString()} fields not judged: they depend on the machine or its timing)` : ""))
          + (unfilled ? `; ${unfilledLabel} not judged, set from memory the game never filled` : ""),
      drawer: state?.list?.length ? {label: `${state.differences.toLocaleString()} differ`,
        title: "Show every field that differs, first frame first", open: () => openPortState(state)}
        : unfilled ? {label: unfilledLabel, title: "Show the variables set from memory the game never filled", open: () => openPortState(state)} : null,
      buttons: stateChecked ? ["portState", "portStateStop", "portStateSettings"] : [],
      logs: ["portStateLog"] },
    { title: "Sound matches the console", stage: "verify", eta: "~1–3 min", pct: sound?.sounding ? pct(sound.same, sound.sounding) : sound ? 100 : null,
      detail: !soundChecked ? "not checked on this console yet"
        : !sound ? accuracy?.sound || "not checked yet: Check sound logs the sound both sides play through the same controller script and compares them quarter second by quarter second"
        : sound.first ? sound.sentence + ` (${sound.differences.toLocaleString()} differences in ${sound.sounding.toLocaleString()} quarter seconds that sound)`
        : `the ${(sound.machine ? sound.same : sound.sounding).toLocaleString()} quarter seconds that sound agree (${Math.round(sound.seconds)} seconds compared)`
          + (sound.machine ? `; ${sound.machine} can't be judged (they depend on the machine or its timing)` : ""),
      drawer: sound?.list?.length ? {label: `${sound.differences.toLocaleString()} differ`,
        title: "Show every moment the sound differs, and listen to the console and the port side by side", open: () => openPortSound(sound)} : null,
      buttons: soundChecked ? ["portSound", "portSoundStop", "portSoundSettings"] : [],
      logs: ["portSoundLog"] },
    ...(report.mode === "project" || !wasm ? [] : [{ title: "Reads agree with the console's byte order", stage: "verify", eta: "~1–3 min",
      pct: order ? (order.lines ? null : 100) : null,
      detail: !order ? "not checked yet: Check byte order plays an instrumented build and lists the reads that see bytes written at another size"
        : order.lines ? `${order.reads.toLocaleString()} reads on ${order.lines.toLocaleString()} lines saw different bytes than the console's`
        : "no read saw bytes written at another size",
      drawer: order?.lines ? {label: `${order.lines.toLocaleString()} lines`,
        title: "Show the lines that read bytes written at another size, and the lines that wrote them", open: () => openPortByteOrder(order)} : null,
      buttons: ["portByteOrder", "portByteOrderStop", "portByteOrderSettings"],
      logs: ["portByteOrderLog"] }]),

    // Stage 3: Shiftability & Modding
    { title: "No addresses written as numbers", stage: "shift", pct: report.addresses.literals ? pct(code.total - report.addresses.functions, code.total) : 100,
      detail: report.addresses.literals ? `${report.addresses.literals} in ${report.addresses.functions} functions` : "none left",
      drawer: report.addresses.literals && report.addresses.examples?.length ? {
        label: `${report.addresses.functions} functions`,
        title: "Show functions that write raw numeric addresses",
        open: () => openPortAddresses(report.addresses),
      } : null },
    ...(report.mode === "project" ? [] : [{ title: "Survives size changes", stage: "shift", eta: "~1–3 min",
      pct: shift && shift.total ? pct(shift.passed, shift.total) : null,
      detail: !report.shiftability_available ? "not checked on this console yet: it needs a rebuildable ROM export and runs in an emulator"
        : !shift || !shift.total ? `not checked yet: Check shiftability pads ${shiftSections(report)} one at a time and checks whether the ROM still runs the same in the emulator`
        : `${shift.passed} of ${shift.total} shifted builds pass`
          + (shift.failed ? ` (${shift.probes.filter((p) => !p.passed).map((p) => `${p.section === "port_data" ? "port data" : "." + p.section}: ${p.status.replace("_", " ")}`).join(", ")})` : "")
          + ` (+0x${(shift.settings?.delta || 0).toString(16).toUpperCase()} bytes)`,
      drawer: shift?.probes?.length ? {label: `${shift.passed}/${shift.total} probes`,
        title: "Show each shifted section's result, pinned symbols, and any differing frames",
        open: () => openPortShiftability(shift)} : null,
      buttons: report.shiftability_available ? ["portShiftability", "portShiftabilityStop", "portShiftabilitySettings"] : [],
      logs: ["portShiftabilityLog"] }]),

    // Stage 4: Direct 64-bit Native Port
    { title: "The game's code in C", stage: "direct", pct: pct(code.c, code.total),
      detail: `${code.c.toLocaleString()} of ${code.total.toLocaleString()} functions`
        + (remainingLabel ? `; ${remainingLabel}` : ""),
      drawer: remainingCount && hasRemainingNames ? {
        label: remainingLabel,
        title: "Show functions still in assembly or not matched yet",
        open: () => openPortRemainingCode(report.names),
      } : null },
    ...(report.native_port ? [] : [{ title: "Library code accounted for", stage: "direct", pct: pct(library, library + code.library_other),
      detail: `${code.replaced} the kit replaces, ${code.native} compiled as it is, ${code.glue || 0} from the port's glue`
        + (code.library_other ? `, ${code.library_other} other` : "") },
    { title: "The game's data as C", stage: "direct", eta: "~30s", pct: report.data.units != null && report.data.symbols ? pct(report.data.units, report.data.symbols) : null,
      detail: `${(report.data.units || 0).toLocaleString()} data units in C, for ${report.data.symbols.toLocaleString()} symbols the code reaches`,
      buttons: ["portDrafts"], logs: ["portDraftLog"] }]),
    { title: "Compiles for a PC", stage: "direct", eta: report.native_port ? "a few minutes" : "~20s", pct: pc ? pct(pc.ok + pc.warned, pc.total) : 0,
      detail: pc ? `${(pc.ok + pc.warned).toLocaleString()} of ${pc.total.toLocaleString()} functions compile, ${pc.failed} don't`
        : "not tried yet", drawer: pc?.failures?.length ? {label: `${pc.failures.length.toLocaleString()} don't`,
          title: "Show the functions that don't compile, with their first error", open: () => openPortFailures(pc.failures)} : null,
        buttons: report.native_port ? ["portCompile", "portCompileStop"] : ["portCompile"], logs: ["portCompileLog"] },
    { title: "Links for a PC", stage: "direct", pct: link ? ((link.undefined && !link.linked) || link.duplicates.length ? null : link.undefined ? 50 : 100) : 0,
      drawer: link?.missing?.length ? {label: `${link.undefined.toLocaleString()} symbols`,
        title: "Show everything still missing, and what each needs", open: () => openPortMissing(link)} : null,
      detail: link ? (link.undefined && link.linked ? `plays as far as it goes: ${link.undefined.toLocaleString()} things are missing`
          : link.undefined || !report.native_port ? `${link.undefined.toLocaleString()} symbols needed and defined nowhere`
          : "everything the game reaches is there")
        + (link.duplicates.length ? `, ${link.duplicates.length} defined twice` : "") : "after Compile for PC",
      buttons: needsRenamedCalls(link) ? ["portRenameCalls"] : [], logs: ["portRenameLog"] },
    ...(report.native_port ? [] : [{ title: "Assets extracted", stage: "direct", eta: "~5s", pct: assets ? (assets.extracted && assets.extracted.current ? pct(assets.extracted.mapped, assets.extracted.total)
        : assets.written ? 50 : 0) : 0,
      detail: (assets ? `${assets.resources} resources mapped` + (assets.extracted && assets.extracted.current
        ? `, ${assets.extracted.mapped} of ${assets.extracted.total} extracted` : assets.written ? ", not extracted yet" : ", map not written yet")
        : "map not written yet") + (romStale ? " (ROM Explorer scan is older than the current layout)" : ""),
      buttons: ["portAssets", "portExtract", ...(romStale ? ["portOpenRomExplorer"] : [])], logs: ["portAssetsLog", "portExtractLog"] }]),
  ];

  if (report.native_port) steps.push(nativeCheckStep(report));
  if (report.mode === "project") {
    const limits = report.limitations;
    const byTitle = (t) => steps.find((x) => x.title === t);
    const codeStep = byTitle("The game's code in C");
    const libStep = byTitle("Library code accounted for");
    const addrStep = byTitle("No addresses written as numbers");
    const callStep = byTitle("Calls agree with what they call");
    if (libStep && limits.library) libStep.detail += ` ${limits.library}`;
    if (codeStep) {
      codeStep.detail += code.unread ? `; ${code.unread} matched without readable C/C++` : "";
      if (!code.total) codeStep.detail = "Finish setup and choose Check again to measure the project's functions.";
    }
    for (const [title, key] of [["The game's data as C", "data"], ["Compiles for a PC", "compiles"], ["Links for a PC", "links"],
        ["Assets extracted", "assets"], ["Play it", "play"]]) {
      const step = byTitle(title);
      if (!step) continue;
      step.pct = null;
      step.detail = limits[key];
      step.buttons = [];
      step.logs = [];
      step.unavailable = true;
    }
    if (addrStep) {
      addrStep.detail = `${report.addresses.literals} in ${report.addresses.functions} inspected functions. ${limits.addresses}`;
      if (code.unread || !code.total || report.addresses.checked === false) addrStep.pct = null;
    }
    if (callStep) callStep.detail = "Call checks need a project port build.";
  }
  return steps;
}

// What "calls disagree" means, with an example, in the shared side drawer (the ? beside the step's title).
const CALLS_HELP = `<p>A call <b>disagrees</b> when the C of the function being called says one thing and the function calling it
assumes another. Take two functions in a game:</p>
<pre>// the function being called, as the game's matched C has it
void getScore(void *arg0) {
    ...
}

// a function that calls it
void showHud(void) {
    int s = getScore(player);   // takes a result, passes one argument
}</pre>
<p><code>getScore</code> is declared <code>void</code>, so it returns nothing. <code>showHud</code> still uses its result as if it
were an <code>int</code>.</p>
<h4>Why the game still works on the console</h4>
<p>On the N64's MIPS processor a function's result is left in a register (<code>$v0</code>) and arguments travel in other
registers. The original code really did return a value in <code>$v0</code>; the decompiled C just has the wrong return type.
The compiler builds the same bytes either way, so the function still matches.</p>
<h4>Why it breaks in a port</h4>
<p>A modern compiler for a PC or the browser reads the C as written. A <code>void</code> function returns nothing, so
<code>showHud</code> gets garbage instead of the score. The browser build bridges this by copying <code>$v0</code> as MIPS did,
but that is a workaround. The same happens with arguments:</p>
<ul><li><b>Too few or too many:</b> <code>showHud</code> calls <code>getScore(player, 3)</code> but <code>getScore</code> is declared
with one argument.</li><li><b>Wrong size:</b> one side says <code>u8</code> and the other <code>s32</code>.</li></ul>
<h4>What Make calls agree does</h4>
<p>It fixes the called function's definition to match how everyone calls it:</p>
<pre>s32 getScore(void *arg0) {
    return computeScore(arg0);   // its last call's value is the result
}</pre>
<p>That compiles to the same bytes on the console, so the match is kept. Where the console's compiler would build different
bytes, the new C goes behind <code>#ifdef PORT</code> with the old C in the <code>#else</code>. The count in this step is how
many calls like this still disagree.</p>`;

// The same for a console whose own recompiler plays your matched C (GBA), with no `#ifdef PORT`.
const CALLS_HELP_MATCHED = `<p>A call <b>disagrees</b> when the C of the function being called says one thing and the function calling it
assumes another: a result taken from a <code>void</code> function, more or fewer arguments than it declares, or a value of
another size. The console's compiler builds the same bytes either way, so both still match, but the compiler that builds
your C to play it reads it as written, and the game can behave differently there.</p>
<h4>What Make calls agree does</h4>
<p>It rewrites the called function's definition to match how its callers call it, keeps the rewrite only when it still
matches the console byte for byte (otherwise the function keeps its C and the reason is shown), then rebuilds to count
the calls that now agree.</p>`;

// A list of functions in the shared side drawer, one row each with a link to the function, its details and a sortable
// table (AGENTS.md: a count that needs action opens this). `cols` are {label, get(row), num?}; the first is the link.
function openPortTable(title, intro, rows, cols, sortKey = 0) {
  let key = sortKey, dir = 1;
  const body = dialog(title, `<p class="small muted"></p><table class="compiler-table port-failure-table"><thead><tr></tr></thead><tbody></tbody></table>`, "port-table");
  body.querySelector("p").textContent = intro;
  const draw = () => {
    const col = cols[key], value = (r) => col.get(r);
    const sorted = [...rows].sort((x, y) => {
      const a = value(x), b = value(y);
      if (a === "" || a == null) return 1;
      if (b === "" || b == null) return -1;
      return (col.num ? a - b : String(a).localeCompare(String(b), undefined, {numeric: true})) * dir;
    });
    body.querySelector("tr").replaceChildren(...cols.map((c, i) => {
      const th = document.createElement("th"); th.scope = "col";
      if (c.action) { th.textContent = c.label; return th; }
      th.setAttribute("aria-sort", i === key ? (dir > 0 ? "ascending" : "descending") : "none");
      const sort = document.createElement("button"); sort.type = "button"; sort.className = "ghost small-btn";
      sort.textContent = c.label + (i === key ? (dir > 0 ? " ▲" : " ▼") : "");
      sort.onclick = () => { dir = i === key ? -dir : (c.num ? -1 : 1); key = i; draw(); };
      th.append(sort); return th;
    }));
    body.querySelector("tbody").replaceChildren(...sorted.map((r) => {
      const tr = document.createElement("tr");
      cols.forEach((c, i) => {
        const td = document.createElement("td");
        if (i === 0 && !c.plain) {  // a function's name opens it; `plain` is for a first column that names no function
          const link = document.createElement("button"); link.type = "button"; link.className = "ghost small-btn mono";
          link.textContent = c.get(r); link.onclick = () => { closeDialog(); openFn(c.get(r)); };
          td.append(link);
        } else if (c.action) { td.append(c.action(r, draw) || "");
        } else { td.className = "small"; td.textContent = c.get(r) ?? ""; }
        tr.append(td);
      });
      return tr;
    }));
  };
  draw();
}

// The functions a PC compile refuses: their error kinds and the first error clang gave.
function openPortFailures(failures) {
  openPortTable(`${failures.length.toLocaleString()} functions that don't compile for a PC`,
    "Compile for PC refuses these. Open a function to see its C and fix it; the first error is shown here.", failures, [
      {label: "Function", get: (f) => f.name},
      {label: "Kind", get: (f) => f.kinds.join(", ") || "error"},
      {label: "First error", get: (f) => f.message ? `${f.file || "line"}${f.file ? ":" : " "}${f.line}: ${f.message}` : ""}]);
}

// A native port of its own (GBA): its pictures against the console's, and the port as a Mac app.
function nativeCheckStep(report) {
  const pictures = report.link && report.link.pictures, linked = report.link && report.link.linked;
  return { title: "Check the native port and keep it", stage: "direct",
    pct: pictures ? Math.round(100 * pictures.same / pictures.compared) : linked ? 0 : null,
    detail: pictures ? `${pictures.same} of ${pictures.compared} pictures match the console's` : linked ? "pictures not checked yet" : "after the game links",
    drawer: pictures?.differing?.length ? { label: `${pictures.differ} differ`, title: "Show the pictures that differ",
      open: () => openPortPictures(pictures, "/api/pc-pictures/image", { reference: report.accuracy?.reference || "the console", ours: "the native port" }) } : null,
    buttons: ["portNativePictures", "portNativePicturesStop", "portNativePicturesSettings", "portNativeExport", "portNativeExportStop"],
    logs: ["portNativeLog"] };
}

// Which C a native port of its own (GBA) runs, what stands in for the libraries, and how far the game gets.
function nativePortFacts(link) {
  const facts = [], c = link.c, trial = link.trial;
  if (c) facts.push(["  runs", `${c.matched.toLocaleString()} functions from matched C, ${c.proven.toLocaleString()} from C that doesn't match but `
    + `behaved as the original on its first calls, ${c.unproven.toLocaleString()} from C that doesn't match and isn't proven`
    + (c.translated ? `, ${c.translated.toLocaleString()} written in assembly, as C made from their instructions` : "")
    + (c.written ? `, ${c.written.toLocaleString()} from C written for the port` : "")
    + (c.wrong ? `; ${c.wrong.toLocaleString()} left out because their saved C behaved differently` : "")]);
  if (link.stand_ins?.length) facts.push(["  stand-ins", link.stand_ins.map((s) => `${s.name} (${s.what})`).join("; ")]);
  if (link.handler) facts.push(["  interrupts", link.handler]);
  if (trial) facts.push(["  run with no window", (trial.stops.length
    ? `stopped at frame ${trial.stops[0].frame.toLocaleString()} at ${trial.stops[0].name}, called by ${trial.stops[0].caller}`
    : trial.crash ? `crashed in ${trial.crash} at frame ${trial.frames.toLocaleString()}` : trial.ended)]);
  if (link.stopped) facts.push(["  last played", link.stopped]);
  return facts;
}

// What a native port of its own (GBA) still needs before it can link: functions and data, most needed first.
function openPortMissing(link) {
  const kinds = {asm: "assembly", library: "library code", refused: "doesn't compile", open: "not matched", union: "data, a union",
    conflict: "data, two declarations", address: "no address"};
  const stops = new Map((link.trial?.stops || []).map((s, i) => [s.name, {...s, order: i + 1}]));
  openPortTable(`${link.missing.length.toLocaleString()} things the native port still needs`,
    "What the game can reach from its start and has nothing to run or read for this computer. The game stops at the first it needs. "
    + "Reached: the order a run with no window met them in; after the first it goes on without them, so the order from there is a guide. "
    + "C that only the port needs goes in the project's port/native folder as .c files, or behind #ifdef PORT in the function.", link.missing, [
      {label: "Name", get: (m) => m.name},
      {label: "Reached", get: (m) => stops.get(m.name)?.order ?? "", num: true},
      {label: "Kind", get: (m) => kinds[m.kind] || m.kind},
      {label: "Used by", get: (m) => m.users, num: true},
      {label: "For example", get: (m) => m.example},
      {label: "Why", get: (m) => m.why}], stops.size ? 1 : 0);
}

// The lines that read bytes another line wrote at a different size (port/byte_order.py): a PC reads them differently.
function openPortByteOrder(order) {
  const rows = order.findings.map((f) => ({...f, place: `${f.file}:${f.line}`,
    wrote: f.writers.map((w) => `${w.file}:${w.line} (${w.size}-byte)`).join(", ")}));
  openPortTable(`${order.lines.toLocaleString()} lines that read a different value on a PC`,
    "The console is big-endian and a PC little-endian, so bytes written at one size and read at another differ. "
    + "Each line shows how often it read such bytes, the frame it first did, and the lines that wrote them. Fix a read by "
    + "putting the PC's version behind #ifdef PORT, the original under #else." + (order.truncated ? ` The ${order.truncated} least frequent are not listed.` : ""), rows, [
      {label: "Reading line", get: (r) => r.place, plain: true},
      {label: "Size", get: (r) => r.size, num: true},
      {label: "Reads", get: (r) => r.count, num: true},
      {label: "First frame", get: (r) => r.first_frame, num: true},
      {label: "Written by", get: (r) => r.wrote}]);
}

// The functions whose definitions their callers disagree with, and why Make calls agree left each one's C alone.
function openPortCallees(callees, fixable = true) {
  openPortTable(`${callees.length.toLocaleString()} functions their callers disagree with`,
    "Each function's definition differs from how its callers call it. " + (fixable ? "Make calls agree rewrites them where the console "
    + "build still matches; the reason shown is why it kept a function's C. " : "") + "Open one to change its C by hand.", callees, [
      {label: "Function", get: (c) => c.name},
      {label: "Calls", get: (c) => c.calls, num: true},
      {label: "Callers", get: (c) => c.callers, num: true},
      {label: "Disagreement", get: (c) => c.kinds.join(", ")},
      ...(fixable ? [{label: "Why its C was kept", get: (c) => c.refused || "not tried yet since the last build"}] : [])]);
}

function matchedBuildText(build) {
  const choose = "Play the game in a window of its own. Choose above whether it runs from your matched C or only from the ROM.";
  if (!build) return choose + " Building your C takes a few minutes the first time.";
  return `${choose} In the last build ${build.from_c.toLocaleString()} of ${build.functions.toLocaleString()} functions ran from your C`
    + (build.refused ? `, ${build.refused.toLocaleString()} matched ones can't yet` : "")
    + (build.original ? `, ${build.original.toLocaleString()} switched to the ROM's code` : "")
    + (build.reached == null ? "." : `; the last game reached ${build.reached.toLocaleString()} of them.`)
    + (build.rom_ran == null ? "" : build.rom_ran === 0 ? " Every function it ran came from your C."
      : ` It also ran ${build.rom_ran.toLocaleString()} functions as the ROM's own code: what still stands between you and a port without it.`);
}

async function openMatchedBuild() {
  const slug = S.slug;
  const body = dialog("Functions in your matched C build", '<p class="small muted">Reading the last build…</p>', "port-table");
  let list;
  try { list = (await api(`/api/matched-build?slug=${encodeURIComponent(slug)}`)).functions; }
  catch (error) { body.querySelector("p").textContent = error.message; return; }
  if (S.slug !== slug || !body.isConnected) return;
  const state = (f) => !f.c ? "The ROM's code" : f.original ? "The ROM's code (switched)" : "Your C";
  openPortTable(`${list.length.toLocaleString()} matched functions, and others the last game ran from the ROM`,
    "If the game misbehaves, switch functions to the ROM's own code and play again: the one that makes it right has C that "
    + "behaves differently here. A switch takes effect the next time you press Play.", list, [
      {label: "Function", get: (f) => f.name},
      {label: "Runs from", get: state},
      {label: "Calls of your C last time", get: (f) => f.calls, num: true},
      {label: "Times the ROM's code last time", get: (f) => f.rom_calls, num: true},
      {label: "Why not from C", get: (f) => f.why},
      {label: "Switch", action: (f, redraw) => {
        if (!f.c) return null;
        const button = document.createElement("button"); button.type = "button"; button.className = "ghost small-btn";
        const label = () => { button.textContent = f.original ? "Use your C" : "Use the ROM's code"; };
        label(); button.setAttribute("aria-label", `${button.textContent} for ${f.name}`);
        button.onclick = async () => {
          button.disabled = true; button.textContent = "Switching…";
          try {
            f.original = (await api("/api/matched-build", {method: "POST", body: {slug, function: f.name, original: !f.original}})).original;
            redraw();
            if (S.slug === slug) loadPortReadiness();
          } catch (error) { button.disabled = false; label(); toast(error.message, "err"); }
        };
        return button;
      }}]);
}

// Functions that write raw numeric addresses instead of symbol references.
function openPortAddresses(addresses) {
  const rows = (addresses.examples || []).map((name) => ({ name }));
  openPortTable(`${addresses.functions.toLocaleString()} functions writing addresses as numbers`,
    `These functions contain ${addresses.literals.toLocaleString()} hardcoded numeric addresses. Replace each with a symbol so the port and mods can shift memory safely.`,
    rows, [{ label: "Function", get: (r) => r.name }]);
}

// Functions that still need C for a full direct port (unmatched or assembly).
function openPortRemainingCode(names) {
  const rows = [
    ...(names?.open || []).map((name) => ({ name, kind: "not matched" })),
    ...(names?.game_asm || []).map((name) => ({ name, kind: "assembly" })),
  ];
  openPortTable(`${rows.length.toLocaleString()} functions without C`,
    "Open a function to match it or write C behind #ifdef PORT for a direct 64-bit native port.",
    rows, [{ label: "Function", get: (r) => r.name }, { label: "State", get: (r) => r.kind }]);
}

function recommendedPortAction(report) {
  if (!report || report.mode === "project") return null;
  const mode = portBuild.mode || "compatibility";
  if (mode === "direct") {
    if (!report.pc) return { title: "Compile for PC", why: "Check which functions compile cleanly for a 64-bit PC.", button: "portCompile" };
    if (report.native_port) {
      if (report.link?.undefined && !report.link.linked) return null;
      return report.link.undefined
        ? { title: "Play as far as it goes", why: "It isn't all there: the game stops at the first thing it needs that is missing, and says which.", button: "portPlay" }
        : { title: "Play the game", why: "Everything it reaches has C: play it as a program of this computer.", button: "portPlay" };
    }
    if (needsRenamedCalls(report.link)) return { title: "Fix calls by old names", why: "Update callers still using pre-polish function names.", button: "portRenameCalls" };
    if (report.data?.symbols && !(report.data?.units > 0)) return { title: "Write data as C from the code", why: "Lift referenced data symbols into typed C units.", button: "portDrafts" };
    if (!report.assets?.extracted?.current) return { title: "Extract with Torch", why: "Build the asset archive needed by a direct native port.", button: "portExtract" };
    return null;
  }
  if (report.recomp_available && !report.recomp) return { title: `Run ${recompilerOf(report).name}`, why: "Check the ROM split early by translating the ROM's own instructions to C.", button: "portRecompile" };
  if (recompilerOf(report).plays) return { title: "Play the game", why: report.matched_build_available
    ? "Play it with the functions matched so far, or recompiled from your ROM." : "Play it recompiled from your ROM, whatever is matched so far.", button: "portPlay" };
  if (!report.calls && portBuildAvailable()) return { title: "Build & Play", why: "Build the compatibility port to play it now and unlock call & runtime checks.", button: "portPlay" };
  if (report.calls?.calls) return { title: "Make calls agree", why: `${report.calls.calls.toLocaleString()} calls disagree with their callee's C signature.`, button: "portFixCalls" };
  if (!report.render_scan) return { title: "Scan for rendering faults", why: "Run a quick automated smoke test of the port's rendering.", button: "portScan" };
  if (report.pictures_available && !report.pictures) return { title: "Check pictures", why: report.accuracy ? "Compare your C's screens with the ROM's and mGBA's." : "Compare the port's rendered frames pixel-for-pixel against the console emulator.", button: "portPictures" };
  if (report.shiftability_available && !report.shiftability) return { title: "Check shiftability", why: "Verify the game survives code and data size changes.", button: "portShiftability" };
  return null;
}

function renderPortNextAction(report) {
  const banner = $("portNextAction");
  if (!banner) return;
  const next = recommendedPortAction(report);
  if (!next || !$(next.button)) { banner.hidden = true; banner.replaceChildren(); return; }
  banner.hidden = false;
  const text = document.createElement("div");
  const title = document.createElement("b"); title.textContent = `Recommended next step: ${next.title}`;
  const why = document.createElement("p"); why.className = "small muted"; why.textContent = next.why;
  text.append(title, why);
  const go = document.createElement("button"); go.type = "button"; go.className = "primary small-btn";
  go.textContent = next.title;
  go.onclick = () => { const target = $(next.button); if (target && !target.disabled) target.click(); };
  banner.replaceChildren(text, go);
}

/* The settings and tooltips of Check pictures, state and sound for the console's two sides (report.accuracy, from its
   Console.accuracy part); without one they read as index.html wrote them, for the port and the console. */
function renderCheckSides(report) {
  const about = report.accuracy;
  const set = (element, key, value) => {
    if (!element) return;
    const kept = `own${key}`;
    if (element.dataset[kept] === undefined) element.dataset[kept] = element[key] ?? "";
    element[key] = value ?? element.dataset[kept];
  };
  set($("portPictures"), "title", about?.titles.pictures);
  set($("portState"), "title", about?.titles.state);
  set($("portSound"), "title", about?.titles.sound);
  set($("portPicturesTasksHelp"), "textContent", about && `${about.frames} Moments spread over this run are compared.`);
  set($("portStateTasksHelp"), "textContent", about && `${about.frames} Moments spread over this run are read.`);
  set($("portPicturesInputHelp"), "textContent", about && `"frame:BUTTON+BUTTON,frame:..." timed in frames (${report.pad}).`);
  // the dev boot and lockstep are the port's: hidden and off where there is none
  for (const id of ["portPicturesDevBoot", "portStateDevBoot", "portSoundDevBoot", "portPicturesLockstep"]) {
    const field = $(id), label = field?.closest?.("label");
    if (label) label.hidden = !!about;
    if (about && field) field.checked = false;
  }
}

function updatePortStageEmphasis() {
  const list = $("portSteps");
  if (!list) return;
  const compat = (portBuild.mode || "compatibility") === "compatibility";
  for (const child of list.children) {
    if (child.dataset?.stage === "direct") child.classList.toggle("secondary", compat);
  }
}

function renderPortSteps(report, steps = portSteps(report)) {
  const list = $("portSteps");
  if (!list) return;
  const parked = $("portParked");
  if (report.recomp_available) $("portRecompile").textContent = `Run ${recompilerOf(report).name}`;
  if (report.native_port) $("portCompile").title = "Compile the game's C for this 64-bit computer, list what doesn't compile and what is still "
    + "missing, and link the game when nothing is. The game's own build doesn't change. Local CPU, no AI tokens.";
  for (const id of ["portDrafts", "portCompile", "portCompileStop", "portNativePictures", "portNativePicturesStop", "portNativePicturesSettings", "portNativeExport", "portNativeExportStop", "portRenameCalls", "portFixCalls", "portAssets", "portExtract", "portOpenRomExplorer", "portPlay", "portBeside", "portStop",
    "portBehaviour", "portBehaviourStop", "portBehaviourSettings", "portScan", "portScanStop", "portScanSettings", "portPictures", "portPicturesStop", "portPicturesSettings", "portByteOrder", "portByteOrderStop", "portByteOrderSettings", "portState", "portStateStop", "portStateSettings", "portSound", "portSoundStop", "portSoundSettings", "portShiftability", "portShiftabilityStop", "portShiftabilitySettings", "portRecompile", "portRecompileStop"]) {
    if (parked && $(id)) parked.append($(id));  // back where they wait, then into their step
  }
  for (const id of ["portDraftLog", "portCompileLog", "portNativeLog", "portRenameLog", "portFixCallsLog", "portAssetsLog", "portExtractLog", "portPlayLog",
    "portBehaviourLog", "portScanLog", "portPicturesLog", "portByteOrderLog", "portStateLog", "portSoundLog", "portShiftabilityLog", "portRecompileLog", "portDiscoveries"]) {
    if (parked && $(id)) parked.append(...withWork($(id)));
  }
  const shown = steps.filter((s) => !s.diagnostic && s.pct != null);
  const totalSteps = report.mode === "project" ? steps.filter((s) => !s.diagnostic).length : shown.length;
  const overall = totalSteps ? Math.round(shown.reduce((a, s) => a + s.pct, 0) / totalSteps) : 0;
  $("portOverall").textContent = overall + "%";
  $("portOverallBar").style.width = overall + "%";

  const nodes = [];
  let lastStage = null;
  const compat = (portBuild.mode || "compatibility") === "compatibility";
  steps.forEach((step, i) => {
    if (steps.length > 1 && step.stage && step.stage !== lastStage) {
      lastStage = step.stage;
      const meta = PORT_STAGES.find((s) => s.id === step.stage);
      if (meta) {
        const heading = document.createElement("li");
        heading.className = "port-stage-head";
        heading.setAttribute("role", "presentation");
        heading.dataset.stage = meta.id;
        const wrap = document.createElement("div");
        const h3 = document.createElement("h3"); h3.textContent = meta.title;
        const note = document.createElement("span"); note.className = "small muted"; note.textContent = meta.id === "direct" && report.native_port ? NATIVE_STAGE_NOTE : meta.note;
        wrap.append(h3, note);
        heading.append(wrap);
        nodes.push(heading);
      }
    }
    const row = document.createElement("li");
    const state = step.play ? "play" : step.pct === 100 ? "done" : step.pct > 0 ? "part" : "todo";
    row.className = "port-step " + state + (step.stage === "direct" && compat ? " secondary" : "");
    if (step.stage) row.dataset.stage = step.stage;
    const mark = document.createElement("span"); mark.className = "port-mark";
    mark.textContent = String(i + 1);
    const body = document.createElement("div"); body.className = "port-body";
    const head = document.createElement("div"); head.className = "port-step-head";
    const title = document.createElement("b"); title.textContent = step.title;
    const share = document.createElement("span"); share.className = "port-pct";
    if (step.diagnostic) share.id = "portRecompileState";
    share.textContent = step.status || (step.unavailable ? "not checked" : step.pct == null ? (step.play ? "" : "to do") : step.pct + "%");
    if (step.help) {  // a ? beside the title explains the step in the side drawer
      const help = document.createElement("button"); help.type = "button"; help.className = "port-help";
      help.textContent = "?"; help.setAttribute("aria-label", step.help.title); help.title = step.help.title;
      help.onclick = () => dialog(step.help.title, step.help.html, "port-help");
      title.append(" ", help);
    }
    head.append(title, share);
    const detail = document.createElement("p"); detail.className = "small muted"; detail.textContent = step.detail;
    if (step.drawer && step.detail.includes(step.drawer.label)) {  // the count opens the list in the side drawer
      const open = document.createElement("button"); open.type = "button"; open.className = "link-btn";
      open.textContent = step.drawer.label;
      open.title = step.drawer.title;
      open.onclick = step.drawer.open;
      const [before, ...after] = step.detail.split(step.drawer.label);
      detail.replaceChildren(before, open, after.join(step.drawer.label));
    }
    if (step.scanFlagged) {  // the count opens the frames
      const open = document.createElement("button"); open.type = "button"; open.className = "link-btn";
      open.textContent = `${step.scanFlagged.toLocaleString()} findings`;
      open.title = "Show each run of flagged frames with its picture and graphics task";
      open.onclick = () => openRenderFaults();
      detail.append(" ", open);
    }
    body.append(head);
    if (step.pct != null || step.emptyMeter) {
      const meter = document.createElement("div"); meter.className = "meter";
      if (step.count && step.pct != null) {
        meter.setAttribute("role", "meter");
        meter.setAttribute("aria-label", "Successfully recompiled functions");
        meter.setAttribute("aria-valuenow", String(step.pct));
        meter.setAttribute("aria-valuetext", step.count);
      } else if (step.emptyMeter) meter.setAttribute("aria-hidden", "true");
      const fill = document.createElement("i"); fill.style.width = (step.pct ?? 0) + "%"; meter.append(fill);
      body.append(meter);
    }
    if (step.count) {
      const count = document.createElement("p"); count.className = "small muted";
      count.textContent = step.count;
      body.append(count);
    }
    body.append(detail);
    if (step.summary) {
      const summary = document.createElement("p");
      summary.className = "small muted";
      summary.textContent = step.summary;
      body.append(summary);
    }
    const actions = document.createElement("div"); actions.className = "row port-actions";
    for (const id of step.buttons || []) if ($(id)) actions.append($(id));
    if (actions.children.length) {
      if (step.eta) {
        const eta = document.createElement("span"); eta.className = "port-eta"; eta.textContent = step.eta;
        actions.append(eta);
      }
      body.append(actions);
    }
    for (const id of step.logs || []) if ($(id)) body.append(...withWork($(id)));
    row.append(mark, body);
    nodes.push(row);
  });
  list.replaceChildren(...nodes);
}

async function loadPortReadiness() {
  if (!$("portPanel") || S.tab !== "porting" || !S.slug) return;
  const slug = S.slug, epoch = ++portEpoch, log = $("portWork");
  loadDevBoot();
  loadHardwareValues();
  loadInspectorEditor();
  loadSelftest();
  wirePictureOptions();
  if (portBuild.slug !== slug) {
    portBuild = {slug, mode: "compatibility", runtime: "wasm", exportable: true};
    $("portBuildChoices").hidden = true;
  }
  showJobError(log, "");
  const exportOptions = loadPortExportOptions(slug);
  const recompileStatus = loadRecompileStatus(slug, epoch);
  const finish = beginWork(log, "Reading the project", [$("portReload")], "Read.");
  try {
    // Draw the last saved report at once, then replace it with the fresh one.
    try {
      const saved = await api("/api/port-readiness?cached=1&slug=" + encodeURIComponent(slug));
      if (!saved.cache_miss && epoch === portEpoch && S.slug === slug) renderPortReadiness(saved);
    } catch (_) { /* no saved copy is not an error */ }
    const report = await api("/api/port-readiness?slug=" + encodeURIComponent(slug));
    if (epoch === portEpoch && S.slug === slug) renderPortReadiness(report);
  } catch (error) {
    if (epoch === portEpoch) showJobError(log, error.message);
  } finally { finish(); }
  await Promise.all([exportOptions, recompileStatus]);
}

let recompileRun = null;
let recompileSlug = null;
let recompileReview = null;

function renderRecompileDiscoveries(report) {
  const rows = report?.discoveries || [], panel = $("portDiscoveries");
  panel.hidden = !rows.length;
  const prior = recompileReview;
  const sameReport = prior?.slug === S.slug && prior.revision === report?.at;
  const selected = sameReport ? prior.selected : new Set();
  const previews = sameReport ? prior.previews : new Map();
  const state = recompileReview = {slug: S.slug, revision: report?.at, selected, previews, inputs: []};
  const busy = recompileRun?.slug === S.slug;
  const list = $("portDiscoveryList");
  const fragment = document.createDocumentFragment();
  const hex = (address) => address == null ? "Unavailable" : "0x" + address.toString(16).toUpperCase();
  const eligible = new Set();
  for (const row of rows) {
    const item = document.createElement("li");
    if (row.blocked) item.className = "blocked";
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.disabled = !!busy || !!row.blocked;
    input.checked = !row.blocked && selected.has(row.vram);
    if (!row.blocked) {
      eligible.add(row.vram);
      state.inputs.push(input);
    }
    input.onchange = () => {
      if (input.checked) selected.add(row.vram);
      else selected.delete(row.vram);
      updateRecompileSelection();
    };
    const name = document.createElement("code"); name.textContent = row.name;
    label.append(input, name);
    const range = document.createElement("span"); range.className = "small muted";
    range.textContent = `${hex(row.vram)} · ROM ${hex(row.rom)} · ${row.size.toLocaleString()} bytes`
      + (row.thumb === undefined ? "" : row.thumb ? " · Thumb" : " · ARM");
    const evidence = document.createElement("p"); evidence.className = "small muted";
    evidence.textContent = row.why + (row.blocked ? ` · Can't be added: ${row.blocked}` : "")
      + (row.outside_range ? " · Outside the split's declared code ranges: adding it files these bytes as code." : "");
    item.append(label, range, evidence);
    if (row.unit) item.append(recompilePreview(state, row));
    fragment.append(item);
  }
  for (const address of selected) if (!eligible.has(address)) selected.delete(address);
  state.eligible = eligible;
  const blocked = rows.length - eligible.size;
  $("portDiscoverySummary").textContent = `${eligible.size.toLocaleString()} can be added`
    + (blocked ? ` · ${blocked.toLocaleString()} can't (the reason is on each row)` : "") + ".";
  $("portDiscoveryTitle").textContent = rows.length ? `Missing functions (${rows.length.toLocaleString()})` : "Missing functions";
  list.replaceChildren(fragment);
  updateRecompileSelection();
}

function recompilePreview(state, row) {
  const detail = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Review assembly";
  const log = document.createElement("pre");
  log.className = "joblog";
  detail.append(summary, log);
  const saved = state.previews.get(row.vram) || {};
  state.previews.set(row.vram, saved);
  detail.open = !!saved.open;
  let loading = false;
  async function load() {
    if (loading) return;
    if (saved.assembly) { log.textContent = saved.assembly; return; }
    showJobError(log, "");
    const finish = beginWork(log, "Reading assembly", [], "");
    loading = true;
    try {
      const url = `/api/recompile?slug=${encodeURIComponent(state.slug)}&preview=${row.vram}&revision=${state.revision}`;
      saved.request ??= api(url);
      const {assembly} = await saved.request;
      saved.assembly = assembly;
      log.textContent = assembly;
    } catch (error) {
      showJobError(log, error.message);
    } finally {
      saved.request = null;
      loading = false;
      finish();
    }
  }
  detail.ontoggle = () => {
    if (recompileReview !== state) return;
    saved.open = detail.open;
    if (detail.open) load();
  };
  if (detail.open) load();
  return detail;
}

function updateRecompileSelection() {
  const state = recompileReview, button = $("portDiscoveryAdd");
  const busy = recompileRun?.slug === S.slug;
  const count = state?.slug === S.slug ? state.selected.size : 0;
  const all = $("portDiscoveryAll"), eligible = state?.slug === S.slug ? state.eligible?.size || 0 : 0;
  all.disabled = !!busy || !eligible;
  all.checked = !!eligible && count === eligible;
  all.indeterminate = count > 0 && count < eligible;
  button.disabled = !!busy || !count;
  button.textContent = count ? `Add selected to split (${count.toLocaleString()})` : "Add selected to split";
  if (state?.slug === S.slug) for (const input of state.inputs) input.disabled = !!busy;
}


async function loadRecompileStatus(slug, epoch) {
  const log = $("portRecompileLog");
  if (recompileSlug !== slug) {
    recompileRun?.finish();
    recompileRun = null;
    recompileSlug = slug;
    renderRecompileDiscoveries(null);
    $("portRecompileStop").hidden = true;
    log.textContent = "";
    log.hidden = true;
    showJobError(log, "");
    if (log._workStatus) log._workStatus.textContent = "";
  }
  try {
    const status = await api("/api/recompile?slug=" + encodeURIComponent(slug));
    if (S.slug !== slug || epoch !== portEpoch) return;
    if (portRenderedSlug !== slug) {
      portRenderedSlug = null;
      renderPortSteps(status, [recompileStep(status)]);
    }
    if (status.job && !recompileRun) runRecompile(status.job);
  } catch (error) {
    if (S.slug === slug && epoch === portEpoch) showJobError(log, error.message);
  }
}

async function runRecompile(existing = null, selection = null) {
  if (recompileRun) return;
  const slug = S.slug, log = $("portRecompileLog"), stop = $("portRecompileStop");
  log.hidden = false; log.textContent = ""; log._showJobProgress = true;
  showJobError(log, "");
  const adding = !!selection || existing?.kind === "recompile-review";
  const finish = beginWork(log, adding ? "Adding functions to the split" : "Recompiling the game's ROM",
    [$("portRecompile")], adding ? "Reviewed functions added." : "ROM split checked.");
  const run = recompileRun = {slug, id: existing?.id, finish, adding};
  updateRecompileSelection();
  const active = () => recompileRun === run && S.slug === slug;
  const state = $("portRecompileState");
  if (state) state.textContent = adding ? "Adding functions…" : "Recompiling…";
  stop.hidden = false; stop.disabled = !existing; stop.textContent = adding ? "Stop adding functions" : "Stop recompiling";
  if (existing?.progress) updateWorkProgress(log, existing.progress);
  let completed = false;
  try {
    if (!existing) {
      const {job} = await api("/api/recompile", {method: "POST", body: {slug, ...selection}});
      if (!active()) return;
      run.id = job;
      stop.disabled = false;
    }
    completed = !!await followJob(run.id, log, null, active);
  } catch (error) {
    if (active()) showJobError(log, error.message);
  } finally {
    if (recompileRun === run) {
      recompileRun = null;
      finish();
      updateRecompileSelection();
      stop.hidden = true;
      const current = $("portRecompileState");
      if (current) current.textContent = completed ? "Checked" : "Review the log";
    }
  }
  if (completed && S.slug === slug) await loadPortReadiness();
}

async function stopRecompile() {
  const run = recompileRun, stop = $("portRecompileStop");
  if (!run?.id || run.slug !== S.slug || stop.disabled) return;
  stop.disabled = true;
  stop.textContent = run.adding ? "Stopping…" : "Stopping recompilation…";
  try {
    await api("/api/job/cancel", {method: "POST", body: {id: run.id}});
  } catch (error) {
    if (recompileRun !== run || S.slug !== run.slug) return;
    showJobError($("portRecompileLog"), error.message);
    stop.disabled = false;
    stop.textContent = run.adding ? "Stop adding functions" : "Stop recompiling";
  }
}

async function draftPortData() {
  const slug = S.slug, log = $("portDraftLog");
  log.hidden = false; log._showJobProgress = true;
  showJobError(log, "");
  const finish = beginWork(log, "Drafting the game's data from its code", [$("portDrafts"), $("portReload")],
                           "Data drafted.");
  try {
    const { job } = await api("/api/data-drafts", { method: "POST", body: { slug } });
    await followJob(job, log, null, () => S.slug === slug);
  } catch (error) {
    showJobError(log, error.message);
  } finally { finish(); }
  if (S.slug === slug) loadPortReadiness();
}

// The native port's picture check and Mac app: one at a time, sharing a log. "starting", then the job's id.
let nativeJob = null;
const NATIVE_JOBS = {
  pictures: { path: "/api/pc-pictures", button: "portNativePictures", stop: "portNativePicturesStop", idle: "Stop checking",
              doing: "Comparing the native port's pictures", done: "Compared." },
  export: { path: "/api/pc-export", button: "portNativeExport", stop: "portNativeExportStop", idle: "Stop making the app",
            doing: "Making the Mac app", done: "Made." },
};

async function runNativeJob(kind, existing = null) {
  if (nativeJob) return;
  const slug = S.slug, job = NATIVE_JOBS[kind], log = $("portNativeLog"), stop = $(job.stop);
  nativeJob = existing?.id || "starting";
  log.hidden = false; log._showJobProgress = true;
  showJobError(log, "");
  const finish = beginWork(log, job.doing, [$("portNativePictures"), $("portNativeExport"), $("portCompile"), $("portReload")], job.done);
  if (existing?.progress) updateWorkProgress(log, existing.progress);
  stop.textContent = job.idle; stop.disabled = !existing; stop.hidden = false;
  try {
    const body = kind === "pictures" ? { slug, frames: Number($("portNativePicturesFrames").value) || 5400, input: $("portNativePicturesInput").value || "" } : { slug };
    if (!existing) nativeJob = (await api(job.path, { method: "POST", body })).job;
    stop.disabled = false;
    await followJob(nativeJob, log, null, () => S.slug === slug);
  } catch (error) {
    showJobError(log, error.message);
  } finally { nativeJob = null; stop.hidden = true; finish(); }
  if (S.slug === slug) loadPortReadiness();
}

async function stopNativeJob(kind) {
  const job = NATIVE_JOBS[kind], stop = $(job.stop);
  if (!nativeJob || nativeJob === "starting" || stop.disabled) return;
  stop.disabled = true; stop.textContent = "Stopping…";
  try { await api("/api/job/cancel", { method: "POST", body: { id: nativeJob } }); }
  catch (error) { showJobError($("portNativeLog"), error.message); stop.disabled = false; stop.textContent = job.idle; }
}

let compileJob = null;  // Compile for PC's: "starting", then the job's id
async function compileForPc(existing = null) {
  if (compileJob) return;
  const slug = S.slug, log = $("portCompileLog"), stop = $("portCompileStop");
  const running = existing?.id ? existing : null;  // (a click passes its event)
  compileJob = running?.id || "starting";
  log.hidden = false; log._showJobProgress = true;
  showJobError(log, "");
  const finish = beginWork(log, "Compiling the game's C for a PC", [$("portCompile"), $("portReload")], "Compiled.");
  if (running?.progress) updateWorkProgress(log, running.progress);
  stop.textContent = "Stop compiling"; stop.disabled = !running; stop.hidden = false;
  try {
    if (!running) compileJob = (await api("/api/pc-compile", { method: "POST", body: { slug } })).job;
    stop.disabled = false;
    await followJob(compileJob, log, null, () => S.slug === slug);
  } catch (error) {
    showJobError(log, error.message);
  } finally { compileJob = null; stop.hidden = true; finish(); }
  if (S.slug === slug) loadPortReadiness();
}

async function stopCompileForPc() {
  const stop = $("portCompileStop");
  if (!compileJob || compileJob === "starting" || stop.disabled) return;
  stop.disabled = true; stop.textContent = "Stopping…";
  try { await api("/api/job/cancel", {method: "POST", body: {id: compileJob}}); }
  catch (error) { showJobError($("portCompileLog"), error.message); stop.disabled = false; stop.textContent = "Stop compiling"; }
}

async function writeAssetMap() {
  const slug = S.slug, log = $("portAssetsLog");
  log.hidden = false;
  showJobError(log, "");
  const finish = beginWork(log, "Writing the asset map", [$("portAssets"), $("portReload")], "Written.");
  try {
    const result = await api("/api/asset-map", { method: "POST", body: { slug } });
    log.textContent = `${result.resources} resources (${result.bytes.toLocaleString()} bytes) written to ${result.path}: `
      + result.files.join(", ");
  } catch (error) {
    showJobError(log, error.message);
  } finally { finish(); }
  if (S.slug === slug) loadPortReadiness();
}

async function extractAssets() {
  const slug = S.slug, log = $("portExtractLog");
  log.hidden = false; log._showJobProgress = true;
  showJobError(log, "");
  const finish = beginWork(log, "Extracting the assets with Torch", [$("portExtract"), $("portAssets"), $("portReload")],
                           "Extracted.");
  try {
    const { job } = await api("/api/asset-extract", { method: "POST", body: { slug } });
    await followJob(job, log, null, () => S.slug === slug);
  } catch (error) {
    showJobError(log, error.message);
  } finally { finish(); }
  if (S.slug === slug) loadPortReadiness();
}
