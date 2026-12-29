// The Docs tab (js/docs.js): the saved page first and the fresh one after, a page still being built asked for again,
// another project's late answer ignored, sorting with missing values last, escaping, and the drawer's way back.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../src/decompnet/app/static/js/docs.js'),'utf8');
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
function element(){return {hidden:false,textContent:'',innerHTML:'',value:'',dataset:{},on:{},addEventListener(n,f){this.on[n]=f;},querySelectorAll(){return [];}};}
async function tick(){for(let i=0;i<30;i++)await Promise.resolve();}
const page=(rows,extra={})=>({id:'code',sections:[{title:'T',about:'',sort:'-size',empty:'',more:'',rows,
  columns:[['name','Function','fn'],['size','Size','num'],['users','Used by','fns']]}],unavailable:'',tab:'',...extra});
const row=(name,size,users=[])=>({name,size,users});
function setup(answer){
  const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
  const ctx={$,esc,S:{slug:'game',tab:'docs',fn:'f',map:[{status:'matched',insns:9}],byName:new Map([['a',0]])},location:{hash:''},
    hex8:n=>'0x'+n.toString(16),plural:(n,w)=>`${n} ${w}s`,closeAll(){},drawDiagrams(){},openFn(n){ctx.opened=n;},setTimeout:f=>{ctx.waited=(ctx.waited||0)+1;f();},
    closeDialog(){ctx.closed=true;},
    dialog(t,html){ctx.shown={t,html};const link={dataset:{fn:'a'}},el=element();ctx.link=link;el.querySelectorAll=q=>q==='[data-fn]'?[link]:[];return el;},calls:[],api(url){ctx.calls.push(url);return answer(url);}};
  vm.createContext(ctx);vm.runInContext(source,ctx);
  return {ctx,$};
}
const pages={pages:[{id:'code',title:'Code',about:'A'},{id:'sdk',title:'SDK',about:'B'}],written:[],topics:[]};
const click=(t,dataset)=>t.$('docsBody').on.click({target:{closest:()=>({dataset})}});
async function main(){
  let release,busy=1;const slow=new Promise(r=>{release=r;});
  let t=setup(async url=>!url.includes('page=')?pages:url.includes('cached')?page([row('old',1)]):
    busy--?Promise.reject(Object.assign(new Error('wait'),{status:503})):slow);
  const load=t.ctx.loadDocs('game');await tick();
  assert(t.$('docsBody').innerHTML.includes('old')&&!t.$('docsWork').hidden,'the saved page shows while the fresh one is built');
  assert.equal(t.ctx.waited,1,'a page still being built is asked for again');
  release(page([row('none',null),row('small',2),row('<b>',30,['a','x'])]));await load;
  let html=t.$('docsBody').innerHTML;
  assert(t.$('docsWork').hidden&&!html.includes('<b>')&&html.includes('&lt;b&gt;'));
  const order=()=>['&lt;b&gt;</','small</','none</'].map(n=>t.$('docsBody').innerHTML.indexOf(n));
  let [b,s,n]=order();assert(b<s&&s<n,'largest first, missing last');
  click(t,{docSort:'0:size'});[b,s,n]=order();assert(s<b&&b<n,'the other way, missing still last');
  click(t,{docFns:'0:2:users'});
  assert(t.ctx.shown.html.includes('data-fn="a"')&&t.ctx.shown.html.includes('matched')&&t.ctx.shown.html.includes('data-fn="x"'));
  t.ctx.link.onclick();assert(t.ctx.closed&&t.ctx.opened==='a','the list gives way to the function it opens');
  t.$('docsSearch').value='small';t.$('docsSearch').on.input();
  assert(!t.$('docsBody').innerHTML.includes('&lt;b&gt;</'));

  // another project opened before the answer came
  let late;t=setup(url=>!url.includes('page=')?Promise.resolve(pages):url.includes('cached')?Promise.resolve({cache_miss:true}):new Promise(r=>{late=r;}));
  const old=t.ctx.loadDocs('game');await tick();t.ctx.S.slug='other';late(page([row('stale',1)]));await old;
  assert(!t.$('docsBody').innerHTML.includes('stale'));

  // an error is said, and a page with no source says where to get it
  t=setup(async url=>!url.includes('page=')?pages:url.includes('cached')?{cache_miss:true}:Promise.reject(new Error('disk gone')));
  await t.ctx.loadDocs('game');assert(!t.$('docsError').hidden&&t.$('docsError').textContent.includes('disk gone')&&t.$('docsWork').hidden);
  t=setup(async url=>url.includes('page=')?page([],{sections:[],unavailable:'Not scanned',tab:'rom'}):pages);
  await t.ctx.loadDocs('game');assert.match(t.$('docsBody').innerHTML,/Not scanned.*#\/p\/game\/rom.*ROM Explorer/);

  // a page opened from the drawer never shows the one before it while it loads
  t=setup(url=>!url.includes('page=')?Promise.resolve(pages):url.includes('page=code')?Promise.resolve(page([row('old',1)])):new Promise(()=>{}));
  await t.ctx.loadDocs('game');assert(t.$('docsBody').innerHTML.includes('old'));
  t.ctx.showDocsPage('sdk');await tick();assert(!t.$('docsBody').innerHTML.includes('old'));

  // the drawer: asked once per function and status, hidden when no page has it
  t=setup(async()=>({pages:[{page:'sdk',title:'SDK',what:'"osX"'}]}));
  await t.ctx.renderFunctionDocs('f','open');await t.ctx.renderFunctionDocs('f','open');
  assert.equal(t.ctx.calls.length,1);assert(!t.$('fnDocs').hidden&&t.$('fnDocs').innerHTML.includes('&quot;osX&quot;'));
  t.ctx.S.tab='overview';t.$('fnDocs').on.click({target:{closest:()=>({dataset:{docPage:'sdk'}})}});
  assert.equal(t.ctx.location.hash,'#/p/game/docs');
  t=setup(async()=>({pages:[]}));await t.ctx.renderFunctionDocs('f','open');assert(t.$('fnDocs').hidden);
}
main().catch(e=>{console.error(e);process.exit(1);});
