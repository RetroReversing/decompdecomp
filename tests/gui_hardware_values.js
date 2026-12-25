// The Hardware values panel (hardware-values.js): lines to values and back, duplicate clicks, errors, another project.
const fs = require("fs"), path = require("path"), vm = require("vm"), assert = require("assert");
const source = fs.readFileSync(path.join(__dirname, "../src/decompnet/app/static/js/hardware-values.js"), "utf8");
const elements = {};
const $ = (id) => elements[id] ||= { value: "", textContent: "", hidden: false, disabled: false };
const saved = (values, from) => ({ available: true, values, source: from, automatic: [], ranges: [{ name: "EWRAM", start: "0x02000000", end: "0x0203FFFF" }] });
const calls = [];
let answer;
const S = { slug: "one", tab: "porting" };
const ctx = vm.createContext({ $, S, encodeURIComponent, api: (url, options) => { calls.push([url, options]); return answer(); } });
vm.runInContext(source, ctx);
const run = (code) => vm.runInContext(code, ctx);

(async () => {
  answer = async () => saved([{ address: "0x02000000", value: "0x00000001", note: "a switch" }], "automatic");
  await run("loadHardwareValues()");
  assert.equal($("hardwareValues").value, "0x02000000 0x00000001 a switch");
  assert.equal($("hardwareContext").textContent, "1 value held, set automatically");
  assert.equal($("hardwareReset").hidden, true);

  // what is being typed survives a refresh of the tab
  $("hardwareValues").value = "02000004 7\n\n  02000008 9 two words "; run("hardwareEdited = true");
  await run("loadHardwareValues()");
  assert.match($("hardwareValues").value, /^02000004 7/);

  // a save says so at once, takes one click, and shows what was kept
  let release;
  answer = () => new Promise((resolve) => { release = resolve; });
  calls.length = 0;
  const saving = run("saveHardwareValues()");
  run("saveHardwareValues()");
  assert.equal(calls.length, 1);
  assert.equal($("hardwareSave").disabled, true);
  assert.equal($("hardwareStatus").textContent, "Saving…");
  assert.deepEqual(JSON.parse(JSON.stringify(calls[0][1].body.values)),
    [{ address: "02000004", value: "7", note: "" }, { address: "02000008", value: "9", note: "two words" }]);
  release(saved([], "yours"));
  await saving;
  assert.equal($("hardwareContext").textContent, "None held, your choice");
  assert.equal($("hardwareSave").disabled, false);
  assert.equal($("hardwareReset").hidden, false);

  // an error stays on the page and the text isn't lost
  $("hardwareValues").value = "bad"; run("hardwareEdited = true");
  answer = async () => { throw new Error("Address 1: say it in hex"); };
  await run("saveHardwareValues()");
  assert.equal($("hardwareStatus").textContent, "Address 1: say it in hex");
  assert.equal($("hardwareValues").value, "bad");
  assert.equal($("hardwareSave").disabled, false);

  // another project never shows this one's, nor a late answer
  answer = () => new Promise((resolve) => { release = resolve; });
  S.slug = "two";
  const late = run("loadHardwareValues()");
  assert.equal($("hardwareValues").value, ""); assert.equal($("hardwarePanel").hidden, true);
  S.slug = "three"; release(saved([{ address: "0x1", value: "0x2", note: "" }], "yours"));
  await late;
  assert.equal($("hardwareValues").value, "");
  console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
