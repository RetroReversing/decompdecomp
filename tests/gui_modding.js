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
const calls = [], state = {slug:'game', tab:'modding'}, LZ = {task:''}; let launched = 0;
const drawer = {};
const controls = [$('modCreate'), $('modsImport'), $('modsStop')];
const context = vm.createContext({$, S:state, LZ, showLaunch(){ launched++; }, Date, Map, Set, Promise, Error, JSON, Object, String, console, esc:String,
  encodeURIComponent, confirm:()=>true, prompt:()=>'', window:{open(){}},
  document:{querySelectorAll:()=>controls, createElement:()=>node()},
  dialog(title, html, kind){ drawer.title = title; drawer.html = html; drawer.parts = new Map(); state.dialogKind = kind;
    return {querySelector: selector => { if (!drawer.parts.has(selector)) drawer.parts.set(selector, node()); return drawer.parts.get(selector); }}; },
  closeDialog(){ drawer.closed = (drawer.closed || 0) + 1; state.dialogKind = ''; }, openFn(){}, showJobError(){}, beginWork:()=>()=>{}, followJob:async()=>({}),
  api:(url, options)=>new Promise((resolve, reject)=>calls.push({url, options, resolve, reject}))});
vm.runInContext(fs.readFileSync('src/decompnet/app/static/js/modding.js', 'utf8'), context);
const flush = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const noSpec = {has:false, waiting:false, state:null, summary:'', by:'', at:0};
const mod = {id:'fast', display_name:'Fast', version:'1.0.0', short_description:'', enabled:true, problems:[], files:1, spec:noSpec,
  uses:[{kind:'hook', about:'runs before', function:'h', target:'score_add', mod:'', file:'main.c', line:3, known:true, has_c:true},
        {kind:'patch', about:'replaces', function:'speed_get', target:'speed_get', mod:'', file:'main.c', line:9, known:true, has_c:false}]};
const listing = mods => ({mods, notes:[], recomp:'N64Recomp', play:true, build:true, console:'Nintendo 64', job:null, build_job:null, playing:null, writing:[],
  specs:[{id:'sixty_fps', title:'60 frames per second', summary:'Runs at 60.', text:'## Goal\nSixty.'}],
  specs_not_offered:[{title:'Widescreen (16:9)', why:'Not offered: one shape.'}]});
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

  // Specs: a mod says where its spec stands, a common spec fills New mod without taking the user's own words, and
  // the helper starts from Start agents on the mods task, after the spec is saved.
  assert.match(context.modsListHtml(listing([{...mod, spec:{...noSpec, has:true, waiting:true}}])), /Spec waiting/);
  assert.match(context.modsListHtml(listing([{...mod, spec:{...noSpec, has:true, state:'gave_up'}}])), /Spec not met/);
  assert.match(context.modsListHtml({...listing([{...mod, spec:{...noSpec, has:true, waiting:true}}]), writing:['fast']}), /A helper is writing it/);
  assert.match($('modNewFrom').innerHTML, /value="sixty_fps">60 frames per second</);
  assert.match($('modNewFromAbout').textContent, /Widescreen \(16:9\): Not offered/);
  $('modNewFrom').value = 'sixty_fps'; $('modNewFrom').onchange();
  assert.equal($('modNewSpec').value, '## Goal\nSixty.'); assert.equal($('modNewId').value, 'game_sixty_fps');
  assert.equal($('modNewName').value, '60 frames per second'); assert.match($('modNewFromAbout').textContent, /starting point for Nintendo 64 games/);
  $('modNewSpec').value = 'My own: 60 fps in races only.'; $('modNewFrom').onchange();
  assert.equal($('modNewSpec').value, 'My own: 60 fps in races only.');
  for (const field of ['modNewId', 'modNewName', 'modNewShort', 'modNewSpec', 'modNewFrom']) $(field).value = '';
  const detail = spec => ({id:'fast', problem:'', enabled:true, files:{src:{'main.c':'x'}, include:{}}, spec, spec_waiting:!!spec, written:null,
    manifest:{version:'1.0.0', display_name:'Fast', description:'', short_description:'', authors:[], game_id:'game', minimum_recomp_version:'1.2.0', dependencies:[]}});
  const opening = context.openModsEditor('game', 'fast');
  calls.at(-1).resolve(detail('')); await opening;
  assert.match($('modSpecStatus').textContent, /written by hand/); assert.equal($('modSpecWrite').disabled, true);
  $('modSpec').value = 'Make it 60 fps.'; $('modSpec').oninput();
  assert.equal($('modSpecStatus').textContent, 'Not saved yet.'); assert.equal($('modSpecWrite').disabled, false);
  const writing = $('modSpecWrite').onclick();
  assert.equal($('modSpecStatus').textContent, 'Saving the spec…'); assert.equal(launched, 0);
  assert.deepEqual({...calls.at(-1).options.body}, {slug:'game', action:'save', id:'fast', spec:'Make it 60 fps.', again:false});
  calls.at(-1).resolve({id:'fast'}); await flush();
  calls.at(-1).resolve(listing([{...mod, spec:{...noSpec, has:true, waiting:true}}])); await flush();
  calls.at(-1).resolve(detail('Make it 60 fps.')); await writing;
  assert.equal(launched, 1); assert.equal(LZ.task, 'mods');
  assert.match($('modSpecStatus').textContent, /Nobody has written the mod from this spec yet/);
  const done = context.openModsEditor('game', 'fast');
  calls.at(-1).resolve({...detail('Make it 60 fps.'), spec_waiting:false, written:{spec:'Make it 60 fps.', state:'gave_up', summary:'The pacing function has no C yet.', by:'claude-1', at:0}}); await done;
  assert.match($('modSpecStatus').textContent, /could not write the mod from this spec/); assert.equal($('modSpecAgain').hidden, false);
  assert.match($('modSpecSaid').innerHTML, /Why it stopped<\/b><p>The pacing function has no C yet\./);
  context.closeModsEditor();

  // Keeping a spec for the project: its name is asked in the side drawer, the click is acknowledged before its
  // request, a second click does nothing, an error stays in the drawer, and the kept spec is then offered first.
  const part = name => drawer.parts.get(`[data-keep="${name}"]`);
  $('modNewSpec').value = '  '; $('modNewKeep').onclick();
  assert.match($('modNewStatus').textContent, /no spec to keep yet/); assert.equal(drawer.title, undefined);
  $('modNewSpec').value = 'Patch speed_get.'; $('modNewName').value = '60 frames per second'; $('modNewShort').value = '';
  $('modNewKeep').onclick();
  assert.equal(drawer.title, 'Keep as a reusable spec'); assert.equal(part('title').value, '60 frames per second');
  assert.match(part('hint').textContent, /Replaces|Takes the place|New mod will offer it/);
  part('title').value = 'Sixty fps'; part('title').oninput();
  assert.match(part('hint').textContent, /Takes the place of the common spec "60 frames per second"/);
  part('title').value = 'Fast here'; part('title').oninput();
  assert.match(part('hint').textContent, /New mod will offer it under Start from/);
  const keeping = part('save').onclick(), keepCalls = calls.length;
  assert.equal(part('status').textContent, 'Keeping the spec…'); assert.equal(part('save').disabled, true);
  await part('save').onclick(); assert.equal(calls.length, keepCalls);
  assert.deepEqual({...calls.at(-1).options.body}, {slug:'game', action:'keep_spec', title:'Fast here', summary:'', text:'Patch speed_get.'});
  calls.at(-1).reject(Error('A project keeps at most 100 specs')); await keeping;
  assert.equal(part('status').textContent, 'A project keeps at most 100 specs'); assert.equal(part('save').disabled, false);
  assert.equal(drawer.closed, undefined);
  const kept = part('save').onclick();
  calls.at(-1).resolve({spec:'fast_here', title:'Fast here', replaced:false}); await flush();
  const own = {id:'fast_here', title:'Fast here', summary:'For this game.', text:'Patch speed_get.', own:true, common:false};
  calls.at(-1).resolve({...listing([mod]), specs:[own, ...listing([]).specs]}); await kept;
  assert.equal(drawer.closed, 1); assert.match($('modNewStatus').textContent, /Kept "Fast here": New mod offers it/);
  assert.match($('modNewFrom').innerHTML, /<optgroup label="This project's specs"><option value="fast_here">Fast here<\/option><\/optgroup><optgroup label="Common for Nintendo 64 games">/);
  // the kept spec can be removed where it is chosen; a common one can't
  $('modNewFrom').value = 'sixty_fps'; $('modNewFrom').onchange(); assert.equal($('modNewForget').hidden, true);
  $('modNewFrom').value = 'fast_here'; $('modNewFrom').onchange(); assert.equal($('modNewForget').hidden, false);
  assert.match($('modNewFromAbout').textContent, /For this game\. Kept in this project\./);
  const forgetting = $('modNewForget').onclick();
  assert.equal($('modNewStatus').textContent, 'Removing the spec…');
  assert.deepEqual({...calls.at(-1).options.body}, {slug:'game', action:'forget_spec', spec:'fast_here'});
  calls.at(-1).resolve({spec:'fast_here'}); await flush();
  calls.at(-1).resolve(listing([mod])); await forgetting;
  assert.match($('modNewStatus').textContent, /Removed "Fast here"\./); assert.doesNotMatch($('modNewFrom').innerHTML, /optgroup/);
  for (const field of ['modNewSpec', 'modNewName', 'modNewShort', 'modNewFrom']) $(field).value = '';

  // Options: a mod that has some gets a button; the drawer keeps each choice at once, holds the fields while it is
  // saved, shows an error beside them, and follows the manifest's hidden_from and disabled_from.
  assert.doesNotMatch(context.modsListHtml(listing([mod])), /data-mod-options/);
  const aspect = {id:'aspect', name:'Shape', type:'Enum', description:'How wide.', default:'16:9', value:'16:9', choices:['16:9', '21:9']};
  const speed = {id:'speed', name:'Speed', type:'Number', description:'', default:2, value:3, min:1, max:8, step:1, choices:[],
    hidden_from:{id:'aspect', matches:['21:9']}};
  const wide = {id:'wide', name:'Wide', type:'Bool', description:'', default:false, value:false, choices:[], disabled_from:{id:'aspect', matches:['16:9']}};
  const optioned = {...mod, options:[aspect, speed, wide]};
  assert.match(context.modsListHtml(listing([optioned])), /data-mod-options="fast">Options</);
  const listed = context.refreshMods('game'); calls.at(-1).resolve(listing([optioned])); await listed;
  const inputs = [aspect, speed, wide].map((option, index) => ({...node(), dataset:{option:String(index)}}));
  const realDialog = context.dialog;
  context.dialog = (...given) => { const body = realDialog(...given); body.querySelector('[data-options="fields"]').querySelectorAll = () => inputs; return body; };
  context.openModsOptions('game', 'fast'); context.dialog = realDialog;
  const optionPart = name => drawer.parts.get(`[data-options="${name}"]`);
  assert.equal(drawer.title, 'Fast: options'); assert.equal(optionPart('reset').disabled, false);
  assert.match(optionPart('fields').innerHTML, /<option value="16:9" selected>/); assert.match(optionPart('fields').innerHTML, /type="number" data-option="1" min="1" max="8" step="1" value="3"/);
  assert.match(optionPart('fields').innerHTML, /type="checkbox" data-option="2" disabled/);
  inputs[0].value = '21:9'; inputs[0].onchange(); const optionCalls = calls.length;
  assert.equal(optionPart('status').textContent, 'Saving Shape…'); assert.ok(inputs.every(input => input.disabled));
  assert.deepEqual({...calls.at(-1).options.body}, {slug:'game', action:'option', id:'fast', option:'aspect', value:'21:9'});
  inputs[2].checked = true; inputs[2].onchange(); assert.equal(calls.length, optionCalls);
  calls.at(-1).resolve({id:'fast', options:[{...aspect, value:'21:9'}, speed, wide]}); await flush();
  assert.equal(optionPart('status').textContent, 'Saved.'); assert.doesNotMatch(optionPart('fields').innerHTML, /Speed/);
  assert.doesNotMatch(optionPart('fields').innerHTML, /disabled/);
  inputs[1].value = '99'; inputs[1].onchange(); calls.at(-1).reject(Error('Speed: a number from 1 to 8')); await flush();
  assert.equal(optionPart('status').dataset.state, 'error'); assert.match(optionPart('status').textContent, /1 to 8/);
  optionPart('reset').onclick(); assert.equal(calls.at(-1).options.body.value, null); assert.equal(calls.at(-1).options.body.option, 'aspect');
  calls.at(-1).resolve({id:'fast', options:[aspect, speed, wide]}); await flush();
  assert.equal(calls.at(-1).options.body.option, 'speed'); calls.at(-1).resolve({id:'fast', options:[aspect, {...speed, value:2}, wide]}); await flush();
  assert.equal(optionPart('reset').disabled, true);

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
