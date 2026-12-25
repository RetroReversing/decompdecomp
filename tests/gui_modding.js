'use strict';
// The Modding tab's script (js/modding.js) with a stand-in page: clicks are acknowledged before their request,
// a second click while one waits does nothing, errors stay visible, and an answer for a project the user left is dropped.
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const nodes = new Map();
function node() {
  return {dataset:{}, value:'', textContent:'', innerHTML:'', hidden:false, disabled:false, open:false, title:'',
    querySelectorAll:()=>[], scrollIntoView(){}, append(){}, closest:()=>null};
}
const $ = id => { if (!nodes.has(id)) nodes.set(id, {...node(), id}); return nodes.get(id); };
const calls = [], state = {slug:'game', tab:'modding'};
const controls = [$('modCreate'), $('modsImport'), $('modsStop')];
const context = vm.createContext({$, S:state, Map, Set, Promise, Error, JSON, Object, String, console, esc:String,
  encodeURIComponent, confirm:()=>true, prompt:()=>'', window:{open(){}},
  document:{querySelectorAll:()=>controls, createElement:()=>node()},
  dialog(){}, openFn(){}, showJobError(){}, beginWork:()=>()=>{}, followJob:async()=>({}),
  api:(url, options)=>new Promise((resolve, reject)=>calls.push({url, options, resolve, reject}))});
vm.runInContext(fs.readFileSync('src/decompnet/app/static/js/modding.js', 'utf8'), context);
const flush = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const mod = {id:'fast', display_name:'Fast', version:'1.0.0', short_description:'', enabled:true, problems:[], files:1,
  uses:[{kind:'hook', about:'runs before', function:'h', target:'score_add', mod:'', file:'main.c', line:3, known:true, has_c:true},
        {kind:'patch', about:'replaces', function:'speed_get', target:'speed_get', mod:'', file:'main.c', line:9, known:true, has_c:false}]};
const listing = mods => ({mods, notes:[], recomp:'N64Recomp', play:true, build:true, console:'Nintendo 64', job:null, build_job:null, playing:null});
(async () => {
  // Loading: the list, what the project can do, and Play offered only when a mod is on and none is blocked.
  const load = context.loadMods('game');
  assert.match($('modsList').innerHTML, /Loading mods/);
  calls.at(-1).resolve(listing([mod])); await load;
  assert.match($('modsList').innerHTML, /data-mod-edit="fast"/); assert.match($('modsContext').textContent, /1 mod · 1 on/);
  assert.match($('modsCapabilities').textContent, /N64Recomp's mod loader/);
  assert.equal($('modsPlay').hidden, false); assert.equal($('modsPlay').disabled, false);
  assert.match(context.modsListHtml(listing([{...mod, problems:['x.c, line 1: no']}])), /1 problem</);
  // Build for the recompiler is offered where the project can, and a build found running is followed, not restarted.
  assert.match(context.modsListHtml(listing([mod])), /data-mod-build="fast">Build for N64Recomp \(\.nrm\)</);
  assert.doesNotMatch(context.modsListHtml({...listing([mod]), build:false}), /data-mod-build/);
  assert.match(context.modsCapabilityText(listing([mod])), /builds it for N64Recomp's mod loader/);
  const asked = calls.length;
  const building = context.followModsBuild('game', async () => ({job:'j1'}));
  assert.equal($('modsBuildLog').hidden, false); assert.equal($('modsBuildStop').hidden, false);
  let second = false;
  await context.followModsBuild('game', async () => { second = true; return {}; });
  assert.equal(second, false);  // one build at a time
  await building;
  assert.equal($('modsBuildStop').hidden, true); assert.equal(calls.length, asked);

  assert.match(context.modsUsesHtml(mod.uses), /no C yet/);
  assert.ok(context.modsUsesHtml(mod.uses).indexOf('replaces') < context.modsUsesHtml(mod.uses).indexOf('runs before'));

  // A click says what it is doing before its request, holds the controls, and ignores a second click.
  $('modNewId').value = 'second';
  const creating = $('modCreate').onclick();
  assert.equal($('modNewStatus').textContent, 'Creating the mod…'); assert.equal($('modCreate').disabled, true);
  assert.equal($('modsStop').disabled, false);  // Stop is never held by another action
  const before = calls.length;
  await $('modCreate').onclick(); assert.equal(calls.length, before);
  calls.at(-1).reject(Error('A mod\'s id starts with a letter')); await creating;
  assert.equal($('modNewStatus').textContent, 'A mod\'s id starts with a letter'); assert.equal($('modNewStatus').dataset.state, 'error');
  assert.equal($('modCreate').disabled, false);

  // An answer that arrives after the user opened another project is dropped.
  const stale = context.loadMods('game');
  state.slug = 'other'; const fresh = context.loadMods('other');
  calls.at(-1).resolve(listing([])); await fresh;
  calls.at(-2).resolve(listing([mod])); await stale;
  assert.match($('modsList').innerHTML, /No mods yet/);

  // Stop acknowledges at once and comes back if the request fails.
  const stopping = $('modsStop').onclick();
  assert.equal($('modsStop').disabled, true); assert.equal($('modsStop').textContent, 'Stopping…');
  calls.at(-1).reject(Error('no')); await stopping; await flush();
  assert.equal($('modsStop').disabled, false); assert.equal($('modsStop').textContent, 'Stop');
  console.log('modding tab passed');
})().catch(error => { console.error(error); process.exit(1); });
