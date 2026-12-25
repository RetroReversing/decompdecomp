// The inline assembly switches (js/inline-asm.js) with delayed requests: immediate feedback, one request per click,
// errors that put the switch back, another project's answer ignored, and the drawer's sorting and escaping.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const read=f=>fs.readFileSync(path.join(__dirname,'../src/decompnet/app/static/js/'+f),'utf8');
const base=read('base.js'),source=read('inline-asm.js');
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function deferred(){let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};}
async function tick(){for(let i=0;i<20;i++)await Promise.resolve();}
function element(){return {disabled:false,hidden:false,checked:false,textContent:'',innerHTML:'',title:'',dataset:{},
  setAttribute(){},append(){},before(c){if(c.className==='workbar')this.bar=c;},remove(){this.removed=true;},
  querySelector(){return null;}};}
function setup(api){
  const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
  const calls=[],toasts=[],ctx={esc,$,document:{createElement:element},toast:t=>toasts.push(t),refreshFn(){ctx.refreshed=(ctx.refreshed||0)+1;},
    openFn(n){ctx.opened=n;},setHtmlIfChanged(el,html){el.innerHTML=html;},hex8:n=>'0x'+n.toString(16).toUpperCase().padStart(8,'0'),since:()=>'1h ago',S:{slug:'game',fnDetail:null,ov:null},plural:(n,w)=>`${n} ${w}${n===1?'':'s'}`,
    disclosureContext:(id,t)=>{$(id).textContent='— '+t;},api:(url,opts)=>{calls.push({url,opts});return api(url,opts);}};
  vm.createContext(ctx);
  vm.runInContext(base.slice(base.indexOf('function beginWork('),base.indexOf("/* A job's progress snapshot")),ctx);
  ctx.showJobError=(log,message)=>{log.error=message;};
  vm.runInContext(source,ctx);
  return {ctx,$,calls,toasts};
}
const report=(extra={})=>({project:false,functions:0,matched:0,rows:[],...extra});
async function main(){
  // the function's switch
  for(const outcome of ['saved','failed']){
    const wait=deferred(),t=setup(()=>wait.promise),d={name:'f',status:'open',inline_asm:{allowed:'',limit:12,used:0}};
    t.ctx.S.fnDetail=d;t.ctx.renderFunctionAsm(d);
    assert(!t.$('fnInlineAsm').hidden&&!t.$('fnAsmAllow').checked&&t.$('fnAsmMark').hidden);
    t.$('fnAsmAllow').checked=true;const done=t.$('fnAsmAllow').onchange();
    assert(t.$('fnAsmAllow').disabled&&t.$('fnAsmLog').bar,'feedback before the request answers');
    t.ctx.renderFunctionAsm(d);assert(t.$('fnAsmAllow').disabled&&t.$('fnAsmAllow').checked,'a poll keeps the pending choice');
    await t.$('fnAsmAllow').onchange();assert.equal(t.calls.length,1,'one request for two clicks');
    assert.deepEqual({...t.calls[0].opts.body},{slug:'game',allow:true,name:'f'});
    if(outcome==='saved')wait.resolve(report({functions:1}));else wait.reject(new Error('Busy, try again'));
    await done;
    assert(!t.$('fnAsmAllow').disabled&&t.$('fnAsmLog').bar.removed&&t.ctx.refreshed===1);
    assert.equal(t.$('fnAsmAllow').checked,outcome==='saved');
    if(outcome==='failed')assert.equal(t.$('fnAsmLog').error,'Busy, try again');
  }
  // allowed for the whole project: its own switch only shows it; a match that uses it is marked
  let t=setup(async()=>report());
  t.ctx.renderFunctionAsm({name:'f',status:'matched',inline_asm:{allowed:'project',limit:12,used:3}});
  assert(t.$('fnAsmAllow').checked&&t.$('fnAsmAllow').disabled&&!t.$('fnAsmWhole').hidden&&t.$('fnAsmMark').hidden&&t.$('fnAsmGiveBack').hidden);
  assert.match(t.$('fnAsmContext').textContent,/Inline asm function, 3 instructions/);
  assert.equal(t.ctx.asmMark(0),'');assert.match(t.ctx.asmMark(1),/inline asm/);
  // an agent's evidence: shown escaped, waiting for the user, who can give the function back
  const evidence={agent:'claude-1',insns:2,t:1,notes:'<n>',attempt:'int f(void){}',groups:[{at:[0x8001234,0x8001236],text:['mov r3, r3','nop'],reason:'no_effect',why:'<delay>'}]};
  for(const outcome of ['saved','failed']){
    const wait=deferred();t=setup(url=>url==='/api/reopen'?wait.promise:Promise.resolve(report({waiting:0,held:0})));
    const d={name:'f',status:'open',inline_asm:{allowed:'',limit:12,used:0,evidence}};
    t.ctx.S.fnDetail=d;t.ctx.S.ov={inline_asm:{project:false,functions:0,matched:0,waiting:1,held:1}};t.ctx.renderFunctionAsm(d);
    assert(!t.$('fnAsmMark').hidden&&!t.$('fnAsmGiveBack').hidden&&!t.$('fnAsmEvidence').hidden);
    assert.match(t.$('fnAsmContext').textContent,/needs 2 instructions · waiting for you/);
    const html=t.$('fnAsmEvidence').innerHTML;
    assert(html.includes('0x08001234  mov r3, r3')&&html.includes('&lt;delay&gt;')&&html.includes('&lt;n&gt;')&&!html.includes('<delay>'));
    const done=t.$('fnAsmGiveBack').onclick();
    assert(t.$('fnAsmGiveBack').disabled&&t.$('fnAsmLog').bar,'feedback before the request answers');
    await t.$('fnAsmGiveBack').onclick();assert.equal(t.calls.length,1,'one request for two clicks');
    if(outcome==='saved')wait.resolve({ok:true});else wait.reject(new Error('Busy, try again'));
    await done;
    assert.equal(t.ctx.S.ov.inline_asm.held,outcome==='saved'?0:1);
    if(outcome==='failed')assert.equal(t.$('fnAsmLog').error,'Busy, try again');
  }
  t.ctx.S.ov={inline_asm:{project:false,functions:0,matched:0,waiting:2,held:1}};t.ctx.renderProjectAsm();
  assert.match(t.$('inlineAsmContext').textContent,/1 waiting for you/);assert(!t.$('asmProjectList').hidden);
  // the project's switch: an answer for a project the user left changes nothing here
  const wait=deferred();t=setup(()=>wait.promise);
  t.ctx.S.ov={inline_asm:{project:false,functions:0,matched:0}};t.ctx.renderProjectAsm();
  assert.equal(t.$('inlineAsmContext').textContent,'— off');assert(t.$('asmProjectList').hidden);
  t.$('asmProjectAllow').checked=true;const done=t.$('asmProjectAllow').onchange();
  t.ctx.S.slug='other';t.ctx.S.ov={inline_asm:{project:false,functions:2,matched:1}};t.ctx.renderProjectAsm();
  wait.resolve(report({project:true}));await done;await tick();
  assert.equal(t.ctx.S.ov.inline_asm.project,false);assert.match(t.$('inlineAsmContext').textContent,/on for 2 functions · 1 Inline asm function/);
  // the drawer's table
  const rows=[{name:'<b>',status:'open',insns:9,best:null,allowed:true,asm:0},{name:'a',status:'matched',insns:40,best:0,allowed:false,asm:2},{name:'c',status:'matched',insns:20,best:0,allowed:true,asm:5}];
  for(const descending of [true,false]){
    const html=t.ctx.asmTableHTML(rows,{key:'asm',descending});
    assert(!html.includes('<b>')&&html.includes(`aria-sort="${descending?'descending':'ascending'}"`));
    assert(html.indexOf('&lt;b&gt;')>html.indexOf('data-fn="a"'),'missing values last');
    assert.equal(html.indexOf('data-fn="c"')<html.indexOf('data-fn="a"'),descending);
  }
  // one that waits: its actions, and none for the others
  const waits=t.ctx.asmTableHTML([{name:'w',status:'open',insns:9,best:3,allowed:false,asm:0,needs:4,by:'claude-1'},rows[1]]);
  assert(waits.includes('data-asm-allow="w"')&&waits.includes('data-asm-back="w"')&&!waits.includes('data-asm-back="a"')&&waits.includes('needs it, says claude-1'));
  assert(!t.ctx.asmTableHTML([{name:'w',status:'open',insns:9,allowed:false,needs:4}],undefined,true).includes('data-asm-allow'));
  console.log('ok');
}
main().catch(error=>{console.error(error);process.exit(1);});
