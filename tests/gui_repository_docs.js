// The Docs tab (js/docs.js): a repository's own docs, read-only, credited, with links that open here; and the writer
// started to draft pages from what is known.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const js=n=>fs.readFileSync(path.join(__dirname,'../src/decompnet/app/static/js/',n),'utf8');
const markdown=js('transcripts.js').match(/^function transcriptMarkdown[\s\S]*?^}/m)[0];
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const tick=async()=>{for(let i=0;i<40;i++)await Promise.resolve();};
const element=()=>({hidden:false,textContent:'',innerHTML:'',value:'',dataset:{},on:{},addEventListener(n,f){this.on[n]=f;},querySelectorAll(){return [];},querySelector(){return null;}});
const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);},asked=[];
const repository={name:'some/<decomp>',url:'https://github.com/some/decomp',total:30,pages:[{id:'repo:docs/engine.md',title:'The <engine>'}]};
const body='# Engine\n[`formats`](formats/a.md#x) and [the C](../src/main.c), [up](../../..//etc), [here](#top), ![pic](x.png) [js](javascript:alert(1)) [web](https://e.x/y)\n`func_a()` `docs/formats/a.md` `gone` <script>x</script>\n```\n[no](formats/a.md) func_a\n```';
const answers={'':{pages:[{id:'code',title:'Code',about:'A'}],topics:[],written:[],facts_waiting:0,to_draft:3,repository},
  '&repository=docs%2Fengine.md':{title:'The <engine>',file:'docs/engine.md',body,cut:true,name:repository.name,url:repository.url,original:repository.url+'/blob/HEAD/docs/engine.md',files:['docs/engine.md','docs/formats/a.md']},
  '&repository=':{title:'All',about:'What they wrote',name:repository.name,url:repository.url,sections:[{title:'Files',about:'',columns:[['title','Page','page'],['file','File','code'],['size','Size','bytes']],rows:[{title:'A',page:'repo:docs/formats/a.md',file:'docs/formats/a.md',size:3}],sort:'file'}]}};
const ctx={$,esc,S:{slug:'game',tab:'docs',map:[],byName:new Map([['func_a',0]])},location:{hash:''},hex8:n=>'0x'+n.toString(16),plural:(n,w)=>`${n} ${w}${n===1?'':'s'}`,
  LIVE:['working'],LZ:{},showLaunch(){ctx.launched=true;},closeAll(){},closeDialog(){},openFn(n){ctx.opened=n;},drawDiagrams(){},setTimeout:f=>f(),dialog(){return element();},toast(){},
  api(url){const more=url.replace('/api/docs?slug=game','');asked.push(more);return Promise.resolve(answers[more]||{id:'code',sections:[],unavailable:'',tab:''});}};
vm.createContext(ctx);vm.runInContext(markdown+js('docs.js')+';globalThis.D=D;',ctx);
const press=(box,dataset)=>$(box).on.click({target:{closest:q=>q==='button'||dataset[q.slice(6,-1).replace(/-(.)/g,(_,c)=>c.toUpperCase())]!==undefined?{dataset}:null}});
const html=()=>$('docsBody').innerHTML;
async function main(){
  await ctx.loadDocs('game');await tick();
  // the writer can start with no fact kept, from the page of what is known
  assert(html().includes('data-writer="draft">Draft 3 pages<')&&!html().includes('data-writer="start"'));
  press('docsBody',{writer:'draft'});assert(ctx.launched&&ctx.LZ.task==='docs'&&ctx.LZ.draftPages===true);
  press('docsBody',{writer:'start'});assert.equal(ctx.LZ.draftPages,false,'a start for the facts drafts nothing');
  ctx.S.sessions=[{id:'w',label:'W',task:'docs',state:'working',draft_pages:true}];ctx.renderDocs();
  assert(html().includes('Still to draft: 3 pages')&&html().includes('data-writer="stop"')&&!html().includes('data-writer="draft"'));
  ctx.S.sessions=[];

  const nav=$('docsNav').innerHTML;
  assert(nav.includes('From some/&lt;decomp&gt;')&&nav.includes('The &lt;engine&gt;')&&nav.includes('data-doc-page="repo:"')&&nav.includes('All 30 files'));
  press('docsNav',{docPage:'repo:docs/engine.md'});await tick();
  assert(html().includes('data-doc-page="repo:docs/formats/a.md"><code>formats</code></button>'),'a link to another of the docs opens here');
  assert(html().includes('href="https://github.com/some/decomp/blob/HEAD/src/main.c"')&&html().includes('href="https://e.x/y"'));
  assert(html().includes('data-fn="func_a"')&&html().includes('data-doc-page="repo:docs/formats/a.md"><code>docs/formats/a.md</code>')&&html().includes('<code>gone</code>')&&html().includes('[no](formats/a.md) func_a'));
  assert(!html().includes('<script>')&&!html().includes('href="javascript')&&!html().includes('<img'));
  assert(html().includes('some/&lt;decomp&gt;')&&html().includes('/blob/HEAD/docs/engine.md')&&html().includes('too long to show'));
  assert($('docsTools').hidden&&$('docsSearch').hidden,'nothing to edit');

  press('docsNav',{docPage:'repo:'});await tick();
  assert(html().includes('data-doc-page="repo:docs/formats/a.md">A<')&&!$('docsSearch').hidden);
  answers['&repository=docs%2Fformats%2Fa.md']={...answers['&repository=docs%2Fengine.md'],title:'Formats A',file:'docs/formats/a.md'};
  press('docsBody',{docPage:'repo:docs/formats/a.md'});await tick();
  assert($('docsNav').innerHTML.includes('class="on" aria-current="page">Formats A'),'an open file the list leaves out is named in it');

  // a project with no repository of its own to read
  answers['']={...answers[''],repository:null,to_draft:0};ctx.S.slug='game';await ctx.loadDocs('game');await tick();
  assert.equal(ctx.D.page,'code');assert(!$('docsNav').innerHTML.includes('repo:')&&!html().includes('data-writer'));
}
main().catch(e=>{console.error(e);process.exit(1);});
