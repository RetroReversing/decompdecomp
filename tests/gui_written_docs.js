// The Docs tab's written pages (js/docs.js): links made buttons and everything else escaped, one save per click with the
// text kept when it fails, a draft that survives other pages, and a deleted page put back.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const js=n=>fs.readFileSync(path.join(__dirname,'../src/decompnet/app/static/js/',n),'utf8');
const markdown=js('transcripts.js').match(/^function transcriptMarkdown[\s\S]*?^}/m)[0];
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const tick=async()=>{for(let i=0;i<40;i++)await Promise.resolve();};
function element(){return {hidden:false,textContent:'',innerHTML:'',value:'',dataset:{},on:{},addEventListener(n,f){this.on[n]=f;},querySelectorAll(){return [];},querySelector(){return null;}};}
function setup(answer){
  const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);},posts=[],toasts=[];
  const ctx={$,esc,S:{slug:'game',tab:'docs',map:[],byName:new Map()},location:{hash:''},hex8:n=>'0x'+n.toString(16),plural:(n,w)=>`${n} ${w}${n===1?"":"s"}`,
    LIVE:['starting','working','waiting'],LZ:{count:4},showLaunch(){ctx.launched=true;},closeAll(){},closeDialog(){},openFn(n){ctx.opened=n;},drawDiagrams(){},setTimeout:f=>f(),dialog(){return element();},toast:t=>toasts.push(t),
    api(url,o={}){if(o.method==='POST'){posts.push(o.body);return answer.post(o.body);}return Promise.resolve(url.includes('&doc=')?answer.doc():
      url.includes('page=')?{id:'code',sections:[],unavailable:'',tab:''}:{pages:[{id:'code',title:'Code',about:'A'}],topics:[{id:'mechanics',title:'Game mechanics'}],written:answer.written});}};
  vm.createContext(ctx);vm.runInContext(markdown+js('docs.js')+';globalThis.D=D;',ctx);
  const field=()=>({value:'',checked:false,disabled:false});
  const form={elements:Object.assign([field(),field(),field(),field()],{}),notice:element(),button:{textContent:'Save page'},isConnected:true,querySelector:q=>q==='.notice'?form.notice:form.button};
  ['title','topic','body','open'].forEach((n,i)=>{form.elements[n]=form.elements[i];});
  $('docsBody').querySelector=()=>$('docsBody').innerHTML.includes('docs-editor')?form:null;
  return {ctx,$,posts,toasts,form};
}
const press=(t,box,dataset)=>{const b={dataset,textContent:'x',disabled:false};t.$(box).on.click({target:{closest:q=>q==='button'||dataset[q.slice(6,-1).replace(/-(.)/g,(_,c)=>c.toUpperCase())]!==undefined?b:null}});return b;};
const page={id:'laps',title:'Laps',topic:'mechanics',author:'opus',changed:[],facts:[],revision:3,updated_at:1,open_to_agents:true,
  body:'# <img>\n[[func_a]] and [[gone]], [[page:tyres]], [[page:code]]',cites:{func_a:{kind:'function'},'page:tyres':{kind:'page',title:'Ty<res'}}};
async function main(){
  let result=()=>Promise.reject(new Error('disk <full>'));
  const answer={written:[{id:'laps',title:'Laps',topic:'mechanics'}],doc:()=>page,post:b=>result(b)};
  const t=setup(answer);t.ctx.D.page='doc:laps';await t.ctx.loadDocs('game');
  let html=t.$('docsBody').innerHTML;
  assert(html.includes('data-fn="func_a"')&&html.includes('data-doc-page="doc:tyres">Ty&lt;res')&&html.includes('data-doc-page="code"'));
  assert(!html.includes('<img>')&&!html.includes('data-fn="gone"')&&html.includes('Not in this project now'));
  assert(t.$('docsNav').innerHTML.includes('Game mechanics')&&!t.$('docsTools').hidden);

  press(t,'docsTools',{docAct:'edit'});
  assert(t.$('docsBody').innerHTML.includes('docs-editor')&&t.$('docsTools').hidden);
  Object.assign(t.form.elements.title,{value:'Laps'});t.form.elements.topic.value='mechanics';t.form.elements.body.value='longer';t.form.oninput();
  t.form.onsubmit({preventDefault(){}});t.form.onsubmit({preventDefault(){}});
  assert.equal(t.posts.length,1,'one save however often it is pressed');assert(t.form.elements.body.disabled);
  assert.equal(t.posts[0].revision,3);assert.equal(t.posts[0].body,'longer');
  await tick();
  assert(!t.form.notice.hidden&&t.form.notice.textContent.includes('disk <full>')&&!t.form.elements.body.disabled,'the text stays, the error is said');

  press(t,'docsNav',{docPage:'code'});await tick();
  assert(t.$('docsNav').innerHTML.includes('Unsaved: Laps')&&!t.$('docsBody').innerHTML.includes('docs-editor'));
  press(t,'docsNav',{docNew:''});assert.equal(t.ctx.D.drafts.game.body,'longer','the draft is still there');
  result=async()=>page;t.form._draft=null;t.ctx.renderDocs();t.form.onsubmit({preventDefault(){}});await tick();
  assert.equal(t.ctx.D.drafts.game,undefined);assert.equal(t.ctx.D.page,'doc:laps');

  result=async b=>b.action==='delete'?{deleted:'laps',title:'Laps'}:page;
  const b=press(t,'docsTools',{docAct:'delete'});assert(b.disabled&&b.textContent==='Deleting…');await tick();
  assert(t.$('docsBody').innerHTML.includes('Put it back'));
  press(t,'docsBody',{docAct:'undelete'});await tick();
  assert.deepEqual({...t.posts.at(-1)},{action:'restore',page:'laps',revision:0});assert(t.$('docsBody').innerHTML.includes('docs-written'));

  // a page whose code changed says so until it is looked at again
  result=async b=>({...page,changed:[]});t.ctx.D.doc.changed=["func_a's code changed"];t.ctx.renderDocs();
  assert(t.$('docsBody').innerHTML.includes('func_a\'s code changed'));
  press(t,'docsBody',{docAct:'checked'});await tick();assert(!t.$('docsBody').innerHTML.includes('code changed'));

  // facts: what each rests on, escaped; one click, one request; the list that comes back is what shows
  const fact={id:7,text:'[[func_a]] <b>counts</b>',evidence:'its loop',cites:{func_a:{kind:'function'}},basis_title:'Matched C',status:'proposed',author:'opus',updated_at:1,page:'',changed:[]};
  t.ctx.D.facts=[fact,{...fact,id:8,status:'kept',text:'Other',changed:['func_a is gone']}];t.ctx.D.page='facts';t.ctx.renderDocs();
  html=t.$('docsBody').innerHTML;
  assert(html.includes('Matched C')&&html.includes('data-fn="func_a"')&&!html.includes('<b>counts')&&html.includes('func_a is gone')&&html.includes('To review (1)'));
  t.$('docsBody').on.change({target:{id:'docFactsShown',value:'proposed'}});assert(!t.$('docsBody').innerHTML.includes('Other'));
  const at=t.posts.length,b7={dataset:{fact:'7',factAct:'keep'},textContent:'Keep',disabled:false};b7.closest=q=>q==='button'?b7:q==='.doc-fact'?{querySelectorAll:()=>[b7]}:null;
  let fail=true;result=async()=>{if(fail)throw new Error('busy');return {facts:[{...fact,status:'kept'}]};};
  t.$('docsBody').on.click({target:b7});assert(b7.disabled);await tick();assert(!b7.disabled&&b7.textContent==='Keep'&&t.toasts.at(-1).includes('busy'));
  fail=false;t.$('docsBody').on.click({target:b7});await tick();assert.equal(t.posts.length,at+2);
  assert(t.$('docsBody').innerHTML.includes('No fact matches')&&t.ctx.D.factsWaiting===0);

  // the writer: offered only for kept facts on no page yet; started once, shown working, stopped once
  const box=()=>t.$('docsBody').innerHTML,kept={...fact,status:'kept'};
  t.ctx.D.factsShown='all';t.ctx.D.facts=[kept,{...kept,id:9,written:true,page:'laps'},{...kept,id:10,aside:'<too> odd'},{...kept,id:11,written:true,page:'zapped'}];t.ctx.renderDocs();
  assert(box().includes('>Write up 1 fact<')&&box().includes('data-doc-page="doc:laps">Laps')&&box().includes('&lt;too&gt; odd')&&box().includes('its page was deleted'));
  press(t,'docsBody',{writer:'start'});assert(t.ctx.launched&&t.ctx.LZ.task==='docs'&&t.ctx.LZ.count===1);
  t.ctx.S.sessions=[{id:'w',label:'Writer <1>',task:'docs',state:'working'}];t.ctx.renderDocs();
  assert(box().includes('Writer &lt;1&gt;')&&!box().includes('data-writer="start"')&&box().includes('workbar'));
  let stop=Promise.reject(new Error('gone'));result=()=>stop;const before=t.posts.length;
  press(t,'docsBody',{writer:'stop'});press(t,'docsBody',{writer:'stop'});assert(box().includes('Stopping…'));assert.equal(t.posts.length,before+1);
  await tick();assert(!box().includes('Stopping…')&&t.toasts.at(-1).includes('gone'));
  t.ctx.D.writing=true;const editor=box();t.ctx.S.sessions=[];await t.ctx.docsWriterChanged();t.ctx.D.writerSeen='w/1';await t.ctx.docsWriterChanged();
  assert.equal(box(),editor,'a page being edited is left alone');t.ctx.D.writing=false;

  // a marked page: the writer is offered where agents may change it; what a check found shows, escaped
  t.ctx.D.facts=[];answer.written=[{id:'laps',title:'Laps',topic:'mechanics',changed:true,open_to_agents:true},{id:'mine',title:'Mine',topic:'mechanics',changed:true,open_to_agents:false}];
  t.ctx.D.written=answer.written;t.ctx.D.page='facts';t.ctx.renderDocs();assert(box().includes('>Check 1 page<'));
  t.ctx.D.page='doc:laps';t.ctx.D.doc={...page,slug:'game',page:'doc:laps',changed:["func_a's code changed"]};t.ctx.renderDocs();assert(box().includes('Have the writer check it'));
  t.ctx.D.doc.open_to_agents=false;t.ctx.renderDocs();assert(!box().includes('Have the writer check it')&&box().includes('still right'));
  const looked={...page,updated_at:2,checked:{by:'opus',at:2,why:'[[func_a]] <i>still</i> counts'}};answer.doc=()=>looked;answer.written=[{...answer.written[0],changed:false,updated_at:2}];
  t.ctx.D.writerSeen='w/0';t.ctx.S.sessions=[];await t.ctx.docsWriterChanged();await tick();
  assert(box().includes('Checked again by opus')&&!box().includes('<i>still')&&!box().includes('needs another look'),'the page on screen shows the check at once');
  answer.doc=()=>page;

  // the click that opens Start agents from here goes on to the popover's click-outside handler, which must leave it open
  const agents=js('agents.js'),pop={hidden:true,querySelector:()=>null},click={composedPath:()=>[]};let outside;
  const launch={$:id=>id==='launchPop'?pop:{...element(),setAttribute(){},focus(){},querySelector:()=>null},S:{st:{settings:{}},slug:'game'},LZ:{},window:{event:click},renderLauncher(){},document:{addEventListener:(n,f)=>{outside=f;}}};
  vm.createContext(launch);vm.runInContext(agents.match(/^let launchOpener[\s\S]*?^}\nfunction hideLaunch[\s\S]*?^}/m)[0]+agents.match(/^document\.addEventListener\("click", \(e\) => \{\n  if \(e !== launchOpener[\s\S]*?^}\);/m)[0],launch);
  launch.showLaunch();outside(click);assert(!pop.hidden);outside({composedPath:()=>[]});assert(pop.hidden,'any other click outside closes it');

  t.ctx.D.page='doc:laps';answer.written=[];await t.ctx.loadDocs('game');assert.equal(t.ctx.D.page,'code','a page that went away gives way to one that is there');
}
main().catch(e=>{console.error(e);process.exit(1);});
