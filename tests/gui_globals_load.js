'use strict';
// The Globals tab shows its rows as soon as they are listed: learning types from matched code never holds them back.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../src/decompnet/app/static/js/globals.js'),'utf8');
const els={},$=id=>els[id]??={textContent:'',innerHTML:'',addEventListener(){}};
const calls=[],S={slug:'one',tab:'globals'};
const api=url=>new Promise((resolve,reject)=>calls.push({url,resolve,reject}));
const ctx={$,S,api,esc:String,hex8:n=>n.toString(16),plural:(n,w)=>`${n} ${w}${n===1?'':'s'}`,encodeURIComponent};
vm.createContext(ctx);vm.runInContext(source,ctx);
const keys=['name','address','size','kind','preview','original','type','type_source','description','polished'];
const list=(name,type='')=>({supported:true,keys,rows:[[name,16,4,'data','','D_00000010',type,'','',false]]});
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
 ctx.loadGlobals('one');assert.match($('globalsShown').textContent,/Loading/);
 calls.shift().resolve(list('gFirst'));await settle();
 assert.match($('globalsRows').innerHTML,/gFirst/);  // while learning is still running
 const learn=calls.shift();assert.match(learn.url,/learn/);
 // opened again: the rows stay, and learning isn't asked for twice
 ctx.loadGlobals('one');assert.doesNotMatch($('globalsShown').textContent,/Loading/);assert.match($('globalsRows').innerHTML,/gFirst/);
 calls.shift().resolve(list('gFirst'));await settle();assert.equal(calls.length,0);
 // something was learned: the list is read again
 learn.resolve({changed:1});await settle();calls.shift().resolve(list('gFirst','s32'));await settle();
 assert.match($('globalsRows').innerHTML,/s32/);
 // another project: the last one's rows go at once, and its late learning reads nothing
 S.slug='two';ctx.loadGlobals('two');assert.equal($('globalsRows').innerHTML,'');assert.match($('globalsShown').textContent,/Loading/);
 calls.shift().resolve(list('gSecond'));await settle();
 const late=calls.shift();assert.match(late.url,/learn/);
 S.slug='one';late.resolve({changed:1});await settle();assert.equal(calls.length,0);
 // a failed first load says so
 ctx.loadGlobals('one');calls.shift().reject(Error('offline'));await settle();assert.match($('globalsShown').textContent,/offline/);
 console.log('ok');
})().catch(e=>{console.error(e);process.exit(1);});
