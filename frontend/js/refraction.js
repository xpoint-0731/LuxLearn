/* 折光：视图只保存当前草稿，权限与评分以服务端为准。 */
const Lux=(()=>{
 const $=id=>document.getElementById(id), all=s=>Array.from(document.querySelectorAll(s)), val=id=>$(id)?.value.trim()||'', check=id=>!!$(id)?.checked;
 const h=x=>esc(x??'').replaceAll('"','&quot;').replaceAll("'",'&#39;');
 const get=(path,data,method='POST')=>api('/api/v1/'+path,data===undefined?{}:{method,body:JSON.stringify(data)});
 const bt=(label,action,key='',primary=false)=>`<button type="button" class="lx-btn${primary?' primary':''}" data-lux="${action}" data-key="${h(key)}">${h(label)}</button>`;
 const bar=(...args)=>`<div class="lx-bar">${args.join('')}</div>`, panel=s=>`<div class="lx-panel">${s}</div>`;
 const field=(id,label,value='',area=false)=>`<label>${label}${area?`<textarea rows="5" id="${id}">${h(value)}</textarea>`:`<input id="${id}" value="${h(value)}">`}</label>`;
 const opt=(id,title,current)=>`<option value="${h(id)}" ${id===current?'selected':''}>${h(title)}</option>`;
 const tick=(id,label,yes=false)=>`<label class="lx-check"><input type="checkbox" id="${id}" ${yes?'checked':''}>${label}</label>`;
 const consent=(what,id='lx-consent')=>tick(id,'同意将'+what+'发送给 DeepSeek（可能计费），否则仅本地处理');
 const info=text=>text?`<p role="status" class="lx-info">${h(text)}</p>`:'';
 const head=(title,desc,actions='')=>`<header class="lx-head"><div><h1>${h(title)}</h1><p>${h(desc)}</p></div>${actions}</header>`;
 const dlg=$('lens'),lib=$('page-library'),prac=$('page-practice'),settings=$('page-settings');
 let epoch=0,docs=[],doc,points=[],focus='demo',at=0,tab='new',target='',paper,log=[],draft,pack,selection='',reply='',ctx,view='',next=null,preselect='',filters={},zoom=1;
 let detailNote=null,detailMid='',currentPaper='',busyPaper=false;
 const allowedThreads=new Set(), practiceGrants=new Set();
 // Preserve source text if the formula renderer is unavailable. Never interpret raw HTML.
 function rich(value){
   return String(value??'').split(/(```[^\n]*\n[\s\S]*?```|`[^`\n]+`)/g).map((part,i)=>{
     if(i%2){
       if(part.startsWith('```')){const end=part.indexOf('\n');return `<pre class="lx-code" tabindex="0"><code data-lang="${h(part.slice(3,end).trim().split(/\s/)[0])}">${h(part.slice(end+1,-3).replace(/\n$/,''))}</code></pre>`}
       return `<code>${h(part.slice(1,-1))}</code>`;
     }
     return part.split(/(\${1,2}[^$\n]{1,300}\${1,2})/g).map((t,j)=>j%2?`<span class="lx-math">${h(t)}</span>`:h(t).replaceAll('\n','<br>')).join('');
   }).join('');
 }
 async function typeset(root){
   Reading.decorate(root);
   const nodes=Array.from(root.querySelectorAll('.lx-math:not([data-ready])'));
   if(!nodes.length)return;
   const expressions=[...new Set(nodes.map(n=>n.textContent))];
   for(let i=0;i<expressions.length;i+=40){
     const batch=expressions.slice(i,i+40);
     const r=await get('formulas',{expressions:batch});
     for(const n of nodes){const j=batch.indexOf(n.textContent);if(j>=0&&r.html[j]){n.innerHTML=r.html[j];n.dataset.ready='1'}}
   }
 }
 function formatLater(root){typeset(root).catch(()=>toast('公式排版暂不可用，保留原文'))}
 async function printPaper(withAnswers){
   const data=withAnswers?log:paper.questions;
   const out=document.createElement('article');out.id='lux-print';if(withAnswers&&data.length===3&&data.every(q=>q.stem.includes('```')))out.className='compact';
   out.innerHTML=`<h1>知光 · ${withAnswers?'答案与解析':'练习卷'}</h1><p>${h(docs.find(d=>d.id===focus)?.title)} · ${data.length} 道</p>`+data.map((q,i)=>`<section><b>${i+1} / ${h(q.kind)}</b><div>${rich(q.stem)}</div>${q.options.map((o,j)=>`<div class="print-option">${'ABCD'[j]}. ${rich(o)}</div>`).join('')}${withAnswers?`<p>${q.disputed?'存疑 · 待复核':'<b>答案：</b>'+rich(q.answer)+'<br><b>解析：</b>'+rich(q.explanation)}</p><small><b>依据 ${h(q.source)}：</b>${rich(Reading.sample(q.quote))}</small>`:`<div class="answer-space ${isShort(q)?'long':''}"><i></i><i></i><i></i></div>`}</section>`).join('');
   await typeset(out);document.body.append(out);await document.fonts.ready;
   try{window.print()}finally{out.remove()}
 }
 const demo={id:'demo',title:'导数与连续性 · 免费示例',subject:'高等数学',chapter:'第二章',readonly:true};
 const readPath=id=>'materials/'+encodeURIComponent(id), fail=e=>{let out=dlg.open?$('lens-error'):null;if(out)out.textContent=e.message;else toast(e.message)};
 const run=task=>Promise.resolve().then(task).catch(fail);
 function modal(title,body){dlg.innerHTML=`<header class="lx-head"><h2 id="lens-title">${h(title)}</h2>${bt('关闭','close')}</header>${body}<p id="lens-error" role="alert"></p>`;if(!dlg.open)dlg.showModal();dlg.scrollTop=0;formatLater(dlg);}
 function go(page,fn){finishVisualChange();dlg.close();next=fn;showPage('page-'+page,undefined,true)}
 function motion(){document.documentElement.dataset.juice=localStorage.luxMotion!=='off'&&!reducedMotion.matches?'on':'off'}
 const palettes=[['forest','森屿'],['blue','潮汐'],['clay','陶笺'],['violet','藤雾'],['slate','月岩']];
 function palette(id){
   if(!palettes.some(x=>x[0]===id))id='forest';
   document.documentElement.dataset.palette=id;localStorage.luxPalette=id;window.updateBrand?.();
   for(const b of all('[data-lux=palette]'))b.setAttribute('aria-pressed',String(b.dataset.key===id));
 }
 palette(localStorage.luxPalette);
 function mathPad(id){
   const tools=[['分数','\\frac{□}{}'],['幂','^{□}'],['根号','\\sqrt{□}'],['下标','_{□}'],['π','\\pi '],['∞','\\infty '],['≤','\\le '],['≥','\\ge '],['积分','\\int_{□}^{} '],['求和','\\sum_{□}^{} '],['极限','\\lim_{□} ']];
   return `<details class="math-pad" data-input="${id}"><summary>数学键盘 · LaTeX</summary><div class="lx-bar">${tools.map(([name,tex])=>bt(name,'symbol',tex)).join('')}</div><label>公式 <input class="formula-entry" autocomplete="off" placeholder="x^2 + 1"></label><div class="formula-preview" aria-live="polite"></div>${bt('插入公式','insert-formula')}</details>`;
 }
 document.addEventListener('input',e=>{
   const input=e.target;if(!input.matches('.formula-entry'))return;
   clearTimeout(input.previewTimer);
   input.previewTimer=setTimeout(()=>{const out=input.closest('.math-pad').querySelector('.formula-preview');out.innerHTML=input.value?rich('$'+input.value.slice(0,300)+'$'):'';formatLater(out)},240);
 });
 function insertMath(b,key){
   const pad=b.closest('.math-pad'),input=pad.querySelector('.formula-entry');
   if(b.dataset.lux==='symbol'){
     const at=input.selectionStart,sel=input.value.slice(at,input.selectionEnd);
     input.setRangeText(key.replace('□',()=>sel),at,input.selectionEnd,'end');
     if(key.includes('□')&&!sel)input.setSelectionRange(at+key.indexOf('□'),at+key.indexOf('□'));
     input.focus();input.dispatchEvent(new Event('input',{bubbles:true}));return;
   }
   const value=input.value.trim();if(!value||value.length>300||value.includes('$'))return fail(Error('输入 1–300 字的公式，不用添加 $'));
   const target=$(pad.dataset.input);target.setRangeText('$'+value+'$',target.selectionStart,target.selectionEnd,'end');target.focus();pad.open=false;
 }
 function guide(){
   const where=mobileLayout.matches?'底部导航':'左侧导航';
   modal('知光使用指南',`<p>从${where}开始。可以随时在「设置 → 使用指南」重新查看。</p>`+
   panel('<h3>01　先试一组题</h3><p>到练习中心选择免费示例，点「快速练 3 题」。遇到错题可以回看原文，再换条件验证。</p>'+bt('试试免费示例','train','demo',true))+
   panel('<h3>02　把笔记变成练习</h3><p>市场购买后，点「立即练习」。已有笔记？在资料库导入文字或带文字层的 PDF。未主动发布的资料仅自己可见。</p>'+bt('去资料库','library'))+
   panel('<h3>03　需要帮助时</h3><p>打开顶部棱镜，选中原文提问或制定复习计划。确认授权后才会向 DeepSeek 发送选定内容。</p>')+bt('我知道了','close'));
 }
 function welcome(){const key='luxGuide:'+getUid();if(!localStorage[key]){localStorage[key]='1';guide()}}
 motion();reducedMotion.addEventListener('change',motion);
 function nav(){for(const sel of ['.rail-nav','.mobile-tabs']){const nav=document.querySelector(sel),active=nav.querySelector('[aria-current]');if(!active){nav.style.setProperty('--mark','0');continue}nav.style.setProperty('--mark','1');nav.style.setProperty('--dy',Math.round(active.getBoundingClientRect().top-nav.getBoundingClientRect().top)+'px');nav.style.setProperty('--dx',active.offsetLeft+active.offsetWidth/2+'px')}}
 window.addEventListener('resize',nav);
 let lastCatalog;async function catalog(){let c=await get('materials');lastCatalog=c;docs=[...c.materials,demo,{id:'python-demo',title:'读懂程序执行顺序 · 免费示例',subject:'计算机',chapter:'Python 基础',readonly:true}];return c}
 function mount(id){if(id==='page-publish'){get('ai/status').then(r=>$('review-option').hidden=!r.reviewAI).catch(()=>{});$('review-consent').checked=false;if(pack)$('p-medium').value='digital'}if(id!=='page-detail'){detailNote=null;detailMid=''}view=id;const key=++epoch;requestAnimationFrame(nav);const fn=next;next=null;
   if(id!=='page-publish'&&pack)clear();
   if(id!=='page-library')doc=null;
   const area=[lib,prac,settings].find(x=>x.id===id);if(!area)return;
   if(!isSignedIn()&&area!==settings){area.innerHTML=head(area===lib?'私人资料库':'练习中心','登录后即可使用高数和 Python 示例，无需购买。',bt('登录或注册','login','',true));return}
   area.innerHTML='<p role="status">正在读取…</p>';
   run(async()=>{try{if(isSignedIn())await catalog();if(key!==epoch)return;if(fn)return await fn();if(area===lib)library();else if(area===prac)await center();else await prefs()}catch(e){if(key===epoch)area.innerHTML=panel(h(e.message)+bt('重试','refresh',id))}})
 }
 function library(){doc=null;lib.innerHTML=head('私人资料库','按课程整理，只有主动发布的简介会出现在市场。',bt('＋ 导入资料','import','',true))+bar(field('lx-search','查找课程、章节或标签'),tick('onlyFav','只看收藏'))+'<div id="shelf"></div>'; $('lx-search').oninput=shelf;$('onlyFav').onchange=shelf;shelf()}
 function shelf(){const list=docs.filter(d=>(!check('onlyFav')||d.favorite)&&[d.title,d.subject,d.chapter,d.tags].join(' ').toLowerCase().includes(val('lx-search').toLowerCase()));$('shelf').innerHTML=list.map(d=>`<article class="lx-row"><div>${uiIcon(d.pdf?'file':'book')}</div><div><small>${h([d.subject||'未分类',d.chapter,d.origin?'已获取':d.readonly?'示例':'私密',d.pdf?d.pages+' 页':'文字'].filter(Boolean).join(' / '))}</small><h3>${h(d.title)}</h3><small>${h(d.tags)}</small></div>${bar(d.readonly?'':bt(d.favorite?'已收藏':'收藏','fav',d.id),bt('阅读','read',d.id),bt('练习','train',d.id))}</article>`).join('')||panel('没有匹配的资料。')}
 function add(text=''){modal('导入私人资料',field('lx-title','标题','')+field('lx-subject','课程（可稍后整理）')+field('lx-text','粘贴原文 · 每行一个段落',text,true)+mathPad('lx-text')+bt('保存文字','create','',true)+'<hr><label>带文字层的 PDF · 最大 10 MB<input type="file" id="lx-pdf" accept="application/pdf"></label><p>仅在服务器提取文字。数学公式可能错行，请对照原页核实。</p>'+bt('导入 PDF','upload','',true))}
 async function create(pdf){let r;if(pdf){const file=$('lx-pdf').files[0];if(!file||file.size>10485760)throw Error('请选择 10 MB 以内的 PDF');const form=new FormData();form.append('file',file);const res=await fetch('/api/v1/materials/pdf',{method:'POST',body:form});r=await res.json();if(!res.ok)throw Error(r.detail)}else r=await get('materials',{title:val('lx-title'),subject:val('lx-subject'),content:val('lx-text')});read(r.material.id)}
 function read(id,sid){go('library',async()=>{const key=epoch,d=await get(readPath(id));if(epoch!==key)return;doc=d;focus=id;at=sid?d.sources.findIndex(s=>s.id===sid):d.position;if(at<0)throw Error('未找到该引用');reader();if(sid)source(true)})}
 function reader(){const d=doc,id=d.id;lib.innerHTML=bar(bt('‹ 资料库','shelf'),bt('练习','train',id),bt('知识光谱','map',id),bt('问助手','ask'))+head(d.title,[d.subject,d.chapter,d.grade,d.tags,'版本 '+d.version].filter(Boolean).join(' / '),d.readonly?'':bar(bt('整理','organize','',true),bt('编辑','edit'),d.origin?'':bt('发布学习包','publish')))+`<div class="lx-bar lx-reader-tabs">${bt('原文','pane','src')}${bt('整理稿','pane','notes')}${bt('知识点','pane','links')}</div><div id="reader" data-pane="src"><section id="lx-src" class="lx-panel"></section><section class="lx-panel" id="lx-notes"><h2>整理稿</h2><div id="md">${d.summary?'排版中…':'还没有整理稿。可选择原文范围，生成可编辑草稿。'}</div><div id="lx-links"><h2>知识点 · ${d.points.length}</h2>${d.points.map(k=>bt(k.name,'locate',k.source)).join(' ')}</div></section></div>`+bar(...['md','json'].map(f=>`<a class="lx-btn" download="LuxLearn.${f}" href="/api/v1/${readPath(id)}/export?format=${f}">导出 ${f.toUpperCase()}</a>`),d.pdf?`<a class="lx-btn" href="/api/v1/sources/${id}">下载原 PDF</a>`:'',d.version>1?bt('历史版本','versions'):'');source();if(d.summary||d.supplement||d.practice)run(async()=>{const node=$('md');node.innerHTML=(await get('render',{text:[Reading.sample(d.summary),d.supplement&&'## AI 补充\n'+d.supplement,d.practice&&'## 例题\n'+d.practice].filter(Boolean).join('\n\n')})).html;Reading.decorate(node)})}
 function source(save=false){const s=doc.sources[at];if(!s){$('lx-src').textContent='旧资料没有可读取的文字层';return}$('reader').dataset.pane='src';$('lx-src').innerHTML=bar(bt('上一段','prev'),`<label>段落 <input id="goto" type="number" min="1" max="${doc.sources.length}" value="${at+1}"> / ${doc.sources.length}</label>`,bt('下一段','next'))+`<small>原文摘录 · ${h(s.id)} ${s.page?' / 第 '+s.page+' 页':''}</small>`+(s.page&&doc.pdf?`<blockquote>${h(s.text)}</blockquote><div class="lx-page"><img alt="PDF 第 ${s.page} 页" src="/api/v1/sources/${doc.id}?page=${s.page}">${s.boxes.map(([x,y,w,l])=>`<i style="left:${x*100}%;top:${y*100}%;width:${w*100}%;height:${l*100}%"></i>`).join('')}</div>`:doc.sources.slice(Math.max(0,at-2),at+4).map(x=>`<button class="lx-source ${s===x?'chosen':''}" data-lux="locate" data-key="${x.id}">${Reading.sample(x.text)===x.text||x.text.includes("`")?h(x.text):rich(Reading.sample(x.text))}</button>`).join(''));formatLater($('lx-src'));
 if(save)requestAnimationFrame(()=>document.querySelector('#lx-src .chosen,#lx-src .lx-page i')?.scrollIntoView({block:'nearest'}));
 $('goto').onchange=e=>jump(+e.target.value-1);if(save&&!doc.readonly)run(()=>patch(doc,{position:at}))}
 function jump(i){if(!Number.isInteger(i)||!doc.sources[i])return;at=i;source(true);$('lx-src').scrollIntoView({block:'nearest'})}
 const patch=(d,p)=>get(readPath(d.id),{version:d.version,...p},'PATCH');
 function organize(){modal('按段落整理',bar(field('from','起始段',1),field('to','结束段',doc.sources.length))+'<p>单次不超过 2 万字。先预览，再决定是否更新整理稿。原文保持不变。</p><div id="range"></div>'+consent('上述范围内的原文','organize-consent')+bt('生成整理草稿','draft','',true));const preview=()=>{const rows=doc.sources.slice(+val('from')-1,+val('to'));$('range').textContent=rows.length+' 段 · '+rows.reduce((a,s)=>a+s.text.length+s.id.length+2,0)+' 字（含引用）'};$('from').oninput=$('to').oninput=preview;preview()}
 const labels={title:'标题',subject:'课程',chapter:'章节',grade:'年级',tags:'标签',summary:'整理稿 · Markdown / LaTeX',supplement:'AI 补充',practice:'例题与解析',description:'发布简介建议'};
 function edit(d){draft=d;modal('编辑 · '+(d.engine||'新版本'),Object.entries(labels).map(([k,t],i)=>field('f-'+k,t,d[k],i>=5)+(k==='summary'?mathPad('f-summary'):'')).join('')+`<h3>知识点与上级关联</h3>`+d.points.map((k,i)=>`<details><summary>${h(k.name)} · ${h(k.source)}</summary><blockquote>${h(k.quote)}</blockquote>${field('k'+i,'名称',k.name)}<label>上级<select id="parent${i}">${opt('','课程根节点')+d.points.filter(x=>x!==k).map(x=>opt(x.id,x.name,k.parent)).join('')}</select></label></details>`).join('')+bt('保存为新版本','save','',true))}
 async function save(){const changes=Object.fromEntries(Object.keys(labels).map(k=>[k,val('f-'+k)]));changes.points=draft.points.map((x,i)=>({...x,name:val('k'+i),parent:val('parent'+i)}));const d=await patch(doc,changes);dlg.close();doc=d;reader();toast('已保存版本 '+d.version)}
 function clear(){pack=null;$('share-info').innerHTML=''}
 function publish(){const d=doc;$('p-medium').value='digital';pack={materialId:d.id,version:d.version,share:true};$('share-info').innerHTML=panel(`<strong>交付预览 · ${h(d.title)} v${d.version}</strong><p>${d.pdf?'原始 PDF':'原始文字'} · ${d.sources.length} 段 · ${d.points.length} 个知识点及引用${d.summary?' · 整理稿':''}${d.practice?' · 例题':''}${d.supplement?' · AI 补充':''}。不含个人学习记录。下方简介将公开。</p>`+tick('share-ok','我有权分享并确认交付以上内容')+bt('取消附带学习包','clear'));
 $('p-title').value=d.title;$('p-content').value=d.description||[d.subject,d.chapter,d.tags].filter(Boolean).join(' · ');$('p-practice').value='';for(let f of ['subject','grade']){const el=$('p-'+f);if(d[f]){if(![...el.options].some(o=>o.value===d[f]))el.add(new Option(d[f],d[f]));el.value=d[f]}}dlg.close();openView('page-publish')}
 function delivery(){if(pack&&!check('share-ok')){toast('请先确认分享权限及交付范围');return null}return pack||{}}
 function acquired(c,nid){return c.published[nid]||c.materials.find(d=>d.origin===nid)?.id}
 function delivered(nid){go('library',async()=>{
   const c=lastCatalog;
   const id=acquired(c,nid),d=c.materials.find(x=>x.id===id);library();
   if(!d)return toast('这份订单没有可直接练习的电子资料');
   lib.insertAdjacentHTML('afterbegin',`<section class="lx-delivery"><small>${c.published[nid]?'我的发布 · 原始资料':'已交付 · 存入私人资料库'}</small><h2>${h(d.title)}</h2>${bar(d.count?bt('立即练习','instant',id,true):'',bt('阅读笔记','read',id))}</section>`);
   window.scrollTo(0,0);
 })}
 function detail(n){
   detailNote=n;detailMid='';const el=document.createElement('div');el.className='prism pack-info';
   el.textContent=[n.package?'学习包':'笔记预览',n.package&&'含原文',n.organized&&'已整理',n.examples&&'含例题',n.hasPractice&&'可练习'].filter(Boolean).join(' · ');
   el.insertAdjacentHTML('beforeend',bar(bt('问助手 · 公开简介','ask')));$('detail-box').querySelector('.note-overview').append(el);
   if(isSignedIn())run(async()=>{const c=await catalog();if(detailNote!==n||!el.isConnected)return;
     const id=acquired(c,n.id);if(!id)return;const d=await get(readPath(id));if(detailNote!==n||!d.sources.length)return;detailMid=id;detailNote.firstSource=d.sources[0].id;
     el.querySelector('.lx-bar').outerHTML=bar(bt('阅读学习包','read',id),bt('问助手 · 首段','ask'),d.points?.length?bt('立即练习','instant',id,true):'');
   });
 }
 async function instant(id){train(id,'quick')}
 async function polish(){if(!requireAccount()||!await Reading.ask('润色简介','将公开简介发送给 DeepSeek 润色？可能计费。'))return;const r=await api('/api/ai/polish',{method:'POST',body:JSON.stringify({uid:getUid(),content:val('p-content'),consent:true})});if(r.engine==='DeepSeek')$('p-content').value=r.reply;toast(r.engine)}
 const kinds=['单选','判断','填空','简答','计算'];
 function train(id,t='new',kp=''){focus=id;target=kp;tab=t;filters={};go('practice',center)}
 let lastTab=null;
 async function center(){const key=epoch;if(!docs.some(d=>d.id===focus)){focus='demo';tab='new';target='';toast('原资料不可用，已切到免费示例。')}const d=docs.find(d=>d.id===focus);const [p,l]=await Promise.all([get('knowledge/'+focus),get('review')]);if(key!==epoch)return;points=p;log=l;
 prac.innerHTML=head('练习中心','掌握度按最近 5 次有效作答计算。',bt('复习计划','week'))+`<div class="lx-tabs">${[['new','自主练习'],['map','知识光谱'],['log','错题本'],['short','简答记录']].map(([k,v])=>bt(v,'tab',k,k===tab)).join('')}</div><label ${['log','short'].includes(tab)?'hidden':''}>练习资料 · 课程 / 章节<select id="lx-doc">${docs.map(x=>opt(x.id,[x.subject,x.chapter,x.title].filter(Boolean).join(' / '),focus)).join('')}</select></label><div id="studio"></div>`;
 $('lx-doc').onchange=e=>train(e.target.value,tab);const activeTab=prac.querySelector('.lx-tabs .primary');
 if(activeTab&&document.documentElement.dataset.juice==='on'&&lastTab!==null){
   const delta=(lastTab-activeTab.offsetLeft);if(delta&&Math.abs(delta)<prac.clientWidth)activeTab.animate([{transform:`translateX(${delta}px)`},{transform:'translateX(0)'}],{duration:180,easing:'ease-out',pseudoElement:'::before'});
 }
 lastTab=activeTab?.offsetLeft??null;const quick=tab==='quick';if(quick){tab='new';prac.querySelector('[data-lux=tab][data-key=new]').classList.add('primary')}if(tab==='map')return graph();if(tab==='log')return wrong();if(tab==='short')return shortHistory();
 $('studio').innerHTML=`<section class="lx-fast"><div><strong>快速练习</strong><small><span id="quick-range"></span> · 基础 · 本地出题</small></div>${bt('快速练 3 题','quick','',true)}</section>`+panel(`<h3>自主配置</h3><label>搜索知识点<input type="search" id="kp-search" placeholder="按名称或原文查找"></label><label>知识点<select id="lx-kp">${opt('','全部知识点')+points.map(x=>opt(x.id,x.name,target)).join('')}</select></label>`+bar(`<label>题数<select id="qty">${[3,5,10].map(x=>opt(x,x+' 道',5)).join('')}</select></label>`,`<label>难度<select id="level"><option value="1">基础</option><option value="2">进阶</option><option value="3">挑战</option></select></label>`)+bar(...kinds.map((x,i)=>tick('kind'+i,x,true)))+tick('lx-consent','<span id="practice-scope"></span>')+tick('practice-remember','记住这份资料和批改范围的授权，刷新后清除')+'<p class="lx-caption" id="practice-fee"></p>'+bar(bt('生成练习','start','',true),bt('阅读原文','read',d.id),bt('问助手','ask')))+`<div class="lx-row"><div>${uiIcon('layers')}</div><div><h3>${points.length} 个知识点</h3><p>${points.filter(x=>x.state==='待复习').length} 个待复习 · ${points.filter(x=>x.state==='逐步掌握').length} 个逐步掌握</p></div>${bt('查看光谱','map',focus)}</div>`;if(preselect){$('qty').value=preselect;preselect=''}
 const scope=()=>{
   $('quick-range').textContent=val('lx-kp')?$('lx-kp').selectedOptions[0].textContent:'全部知识点';
   const short=check('kind3');
   $('practice-scope').textContent='同意将所选知识点摘录发给 DeepSeek 出题'+(short?'，并在交卷时发送简答题、我的作答和评分依据进行批改':'');
   $('practice-fee').textContent=short?'出题和批改可能分别计费。交卷前可取消批改，也可先用本地题库，只在交卷时开启批改。':'默认使用免费本地题库，DeepSeek 出题可能计费。';
 };
 $('kp-search').oninput=()=>{const term=val('kp-search').toLowerCase(),matches=points.filter(k=>(k.name+' '+k.quote).toLowerCase().includes(term));$('lx-kp').innerHTML=opt('',term?(matches.length?'请选择搜索结果':'未找到，请换个关键词'):'全部知识点')+matches.map(x=>opt(x.id,x.name)).join('');if(matches.length===1)$('lx-kp').value=matches[0].id;syncGrant()};
 const grantKey=()=>JSON.stringify([getUid(),focus,d.version,val('lx-kp'),check('kind3')]);
 const syncGrant=()=>{const yes=practiceGrants.has(grantKey());$('lx-consent').checked=yes;$('practice-remember').checked=yes;scope()};
 $('practice-remember').onchange=$('lx-consent').onchange=()=>{
   if(check('practice-remember')&&check('lx-consent'))practiceGrants.add(grantKey());else practiceGrants.delete(grantKey());
 };
 $('lx-kp').onchange=$('kind3').onchange=syncGrant;syncGrant();
 if(quick){try{await quickStart()}catch(e){fail(e)}}
 }
 const isShort=x=>x.kind==='简答';
 async function quickStart(){
   return start(null,false,true);
 }
 async function start(old,variant=false,quick=false){
   if(busyPaper)return;
   if(!old&&val('kp-search')&&!val('lx-kp'))throw Error('请选择知识点，或清空搜索后练习全部');
   const mid=old?old.mid:focus,p=old?{retry:old.id,variant,consent:variant&&check('variant-ai')}:{count:+val('qty'),level:+val('level'),kp:val('lx-kp'),kinds:kinds.filter((x,i)=>check('kind'+i)),consent:check('lx-consent')};
   if(quick)Object.assign(p,{count:3,level:1,kinds,consent:false});
   if(!old&&!p.kinds.length)throw Error('至少选择一种题型');
   const agreed=!old&&p.consent&&p.kinds.includes('简答');
   const key=epoch;let set;busyPaper=true;
   try{set=await get('practice',{mid,...p})}finally{busyPaper=false}
   if(key!==epoch)return;currentPaper=set.id;
   dlg.close();focus=mid;paper=set;
   const n=set.questions.filter(isShort).length;
   const box=n?`<section class="lx-grade">${tick('grade-consent','同意交卷时将 '+n+' 道简答题、我的作答和评分依据发给 DeepSeek 批改（可能计费）',agreed)}<small>只评本组简答，不计入正确率和掌握度。</small></section>`:'';
   prac.innerHTML=head(variant?'变式验证':old?'原题订正':'完成这组练习',set.engine+' · '+set.questions.length+' 道'+(set.requested>set.questions.length?'（可靠题目不足，已按实际数量生成）':''),bar(bt('导出空白卷','print'),bt('退出本组','tab','new')))+info(set.notice)+
     set.questions.map((q,i)=>panel(`<small>第 ${i+1} 题 / ${h(q.kind)} · ${h(q.engine)}</small><div class="lx-question">${rich(q.stem)}</div>`+(q.options.length?q.options.map((o,j)=>`<label class="lx-opt"><input type="radio" name="q${i}" value="${h(q.optionIds?.[j]||o)}"><span>${rich(o)}</span></label>`).join(''):field('q'+i,isShort(q)?'写出判断和理由':'填写数值，不带单位','',isShort(q))+(isShort(q)?mathPad('q'+i):'')))).join('')+box+bt('交卷并核对','submit','',true)+'<p role="status" id="grade-progress"></p>';
   formatLater(prac);
   if(n){const sync=()=>prac.querySelector('[data-lux=submit]').textContent=check('grade-consent')?'交卷并请 DeepSeek 批改':'交卷 · 简答自查';$('grade-consent').onchange=sync;sync()}
   window.scrollTo(0,0)
 }
 async function submit(){
   const answers=Object.fromEntries(paper.questions.map((q,i)=>[q.qid,document.querySelector(`input[name=q${i}]:checked`)?.value||val('q'+i)]));
   const key=epoch,box=$('grade-consent'),agreed=check('grade-consent'),progress=$('grade-progress');
   if(box)box.disabled=true;
   if(agreed)progress.textContent=`正在等待 DeepSeek 批改 ${paper.questions.filter(isShort).length} 道简答题…`;
   try{
     const r=await get('practice/'+paper.id+'/submit',{answers,format:'option-id',consent:agreed});
     if(key!==epoch)return;showResults(r);refreshMeThen(()=>{});
   }finally{if(box)box.disabled=false;progress.textContent=''}
 }
 function showResults(r){
   log=r.results;
   const total=log.filter(isShort).length,graded=log.filter(x=>isShort(x)&&x.comment).length;
   const ai=total?`<section class="lx-grade" role="status"><strong>DeepSeek 批改 ${graded} / ${total} 道</strong><p>简答评语供参考，不计入正确率和掌握度。</p>${info(r.notice)}${graded<total?bt('补评未批改的 '+(total-graded)+' 道简答','supplement','',true):''}</section>`:'';
   prac.innerHTML=`<section class="lx-done">${head(r.valid?'答对 '+r.right+' / '+r.valid+' · '+Math.round(100*r.right/r.valid)+'%':graded?'简答评语已更新':'已交卷 · 请核对答案',`今日学习光谱已点亮 · 获得 ${r.reward} 铜板 · 计分 ${r.valid} 道`)}${bar(bt('查看知识光谱','map',focus,true),bt('再练一组','train',focus),bt('导出解析卷','answers'),bt('错题本','tab','log'),...(total?[bt('简答记录','tab','short')]:[]))}</section>`+ai+(log.some(x=>x.correct===false)?tick('variant-ai','允许 DeepSeek 根据错题和知识点生成变式'):'')+log.map(x=>panel(result(x))).join('');formatLater(prac);window.scrollTo(0,0)
 }
 function shortHistory(){
   const rows=log.filter(isShort);
   $('studio').innerHTML='<p class="lx-caption">按交卷时间倒序排列。补评只发送所选题目，不会再次计分。</p>'+(rows.map(x=>`<details class="lx-panel" id="attempt-${x.id}"><summary>${h(x.comment?'已批改':'未批改')} · ${h(x.title)} · ${new Date(x.ts*1000).toLocaleString()}<br>${h(x.stem.split('```')[0])}</summary><div>${shortBody(x)}</div></details>`).join('')||panel('暂无简答作答。先在自主练习中选择简答题。'));formatLater(prac);
 }
 function shortBody(x,msg=''){return result(x)+info(msg)+(x.comment?'':bt('请 DeepSeek 补评本题','supplement',x.id,true))}
 async function supplement(x){
   if(!await Reading.ask('补评简答题',`将${x?'本题':'本组尚未批改的简答题'}的题干、作答和评分依据发送给 DeepSeek 补评？可能计费，不会重复计分。`))return;
   const key=epoch,path=x?(x.paperId||'history'):paper.id;
   const r=await get('practice/'+path+'/grade',{consent:true,attemptId:x?.id});
   if(key!==epoch)return;
   if(!x)return showResults(r);
   Object.assign(x,r.results.find(v=>v.id===x.id));
   $('attempt-'+x.id).querySelector('summary').firstChild.textContent=(x.comment?'已批改':'未批改')+' · '+x.title+' · '+new Date(x.ts*1000).toLocaleString();
   $('attempt-'+x.id).querySelector('div').innerHTML=shortBody(x,x.comment?'':r.notice);formatLater($('attempt-'+x.id));
 }
 function result(x){return `${x.paperId&&!x.disputed&&!x.reviewed&&!isShort(x)?bt('题目有误','flag',x.id):''}<small class="${x.correct===false?'miss':x.correct===true?'hit':'self-check'}">${h(x.reason)}</small> <small class="judge-label">${h(x.judge)}</small><div class="lx-question">${rich(x.stem)}</div><p><b>你的答案：</b>${rich(x.given)}</p>${x.comment?`<div class="lx-grade lx-comment"><b>DeepSeek 评语</b><div>${rich(x.comment)}</div></div>`:''}<details ${x.correct===true?'':'open'}><summary>核对答案与解析</summary><div><b>正确答案：</b>${rich(x.answer)}</div><div><b>解析：</b>${rich(x.explanation)}</div></details><blockquote><b>原文依据：</b>${rich(Reading.sample(x.quote))}</blockquote>`+bar(bt('原文依据','cite',x.id),bt('追问提示','why',x.id),...(x.correct===false?[bt('重做','retry',x.id),bt('变式验证','variant',x.id,true)]:[]))}
 const states=['未学习','练习不足','待复习','逐步掌握'],symbols=['○','◐','△','●'];
 function graph(){zoom=1;
 const ctx=document.createElement('canvas').getContext('2d');ctx.font='600 14px "Microsoft YaHei",sans-serif';
 const w=Math.min(248,Math.max(180,...points.map(k=>Math.ceil(ctx.measureText(k.name).width)+46)));
 function lines(name,max){const out=[''];for(const c of name){if(ctx.measureText(out.at(-1)+c).width>max){if(out.length===2){out[1]=Array.from(out[1]).slice(0,-2).join('')+'…';break}out.push('')}out[out.length-1]+=c}return out.map((t,i)=>`<tspan x="30" dy="${i?18:0}">${h(t)}</tspan>`).join('')}
 const course=docs.find(d=>d.id===focus);const rootLabel=course.subject||course.title;
 const pos=new Map(),depth=(k,seen=new Set())=>{const p=points.find(x=>x.id===k.parent);if(!p||seen.has(p))return 0;seen.add(p);return Math.min(5,1+depth(p,seen))};let width=560;points.forEach((k,i)=>{const x=202+depth(k)*(w+44);pos.set(k.id,[x,i*98+53]);width=Math.max(width,x+w+24)});const height=Math.max(190,points.length*98+16),root=height/2;
 const paths=points.map(k=>{const [x,y]=pos.get(k.id),[a,b]=pos.get(k.parent)||[156-w,root];return `<path d="M${a+w} ${b} C${a+w+24} ${b},${x-30} ${y},${x} ${y}"/>`}).join('');
 const nodes=points.map((k,i)=>{const [x,y]=pos.get(k.id),j=states.indexOf(k.state);return `<g class="node st${j}" transform="translate(${x},${y})" tabindex="0" role="button" aria-label="${h(k.name+' '+k.state)}" data-lux="node" data-key="${k.id}" style="--i:${Math.min(i,10)}"><title>${h(k.name)}</title><rect y="-40" width="${w}" height="80" rx="8"/><text x="10" y="-16">${symbols[j]}${lines(k.name,w-46)}</text><text x="30" y="25" class="ratio">${k.state} · ${k.right}/${k.total}</text></g>`}).join('');
 $('studio').innerHTML=bar(bt('关系图','draw','',true),bt('列表','list'),bt('−','out'),bt('＋','in'),bt('聚焦薄弱点','weak'))+`<div id="graph"><svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" xmlns="http://www.w3.org/2000/svg"><g class="rays">${paths}</g><g transform="translate(0 ${root})"><title>${h(course.title)}</title><rect x="10" y="-34" width="146" height="68" rx="8" fill="var(--solid)"/><text y="-2" font-size="14" fill="var(--solid-text)">${lines(rootLabel,110)}</text></g>${nodes}</svg></div><div id="graph-list" hidden>${points.map(k=>`<div class="lx-row"><span>${symbols[states.indexOf(k.state)]}</span><div>${h(k.name)}<p>${k.state} · ${k.right}/${k.total}</p></div>${bt('详情','node',k.id)}</div>`).join('')}</div>`;
 const g=$('graph');let drag;g.onpointerdown=e=>{if(e.target.closest('.node')||e.pointerType==='touch')return;drag=[e.clientX+g.scrollLeft,e.clientY+g.scrollTop];g.setPointerCapture(e.pointerId)};g.onpointermove=e=>{if(drag)g.scrollTo(drag[0]-e.clientX,drag[1]-e.clientY)};g.onlostpointercapture=()=>drag=null;g.onkeydown=e=>{if(['Enter',' '].includes(e.key)&&e.target.dataset.key){e.preventDefault();node(e.target.dataset.key)}};g.onwheel=e=>{if(e.ctrlKey){e.preventDefault();scale(e.deltaY<0?1.15:.87)}};graphMode('draw');
 const fit=()=>{if(!g.isConnected)return;const compact=g.clientWidth<510;if(compact&&zoom===1)g.scrollLeft=Math.max(0,202-(g.clientWidth-w)/2)};
 fit();const resize=new ResizeObserver(()=>{if(!g.isConnected)resize.disconnect();else fit()});resize.observe(g);
 }
 function graphMode(a){const draw=a==='draw';$('graph').hidden=!draw;$('graph-list').hidden=draw;for(const b of $('studio').querySelectorAll('[data-lux]')){if(['draw','list'].includes(b.dataset.lux)){b.classList.toggle('primary',a===b.dataset.lux);b.setAttribute('aria-pressed',String(a===b.dataset.lux))}if(['in','out'].includes(b.dataset.lux))b.hidden=!draw}}
 function scale(v){const svg=$('graph').firstElementChild;zoom=Math.min(2,Math.max(.5,zoom*v));svg.style.width=svg.viewBox.baseVal.width*zoom+'px';svg.style.height=svg.viewBox.baseVal.height*zoom+'px'}
 function node(id){const k=points.find(x=>x.id===id);if(!k)return;modal(k.name,`<p>${k.state} · 最近 ${k.total} 次有效练习，答对 ${k.right} 次</p><blockquote>${h(k.quote)}</blockquote>`+bar(bt('定位原文','backsource',k.source),bt('针对性练习','focus',k.id,true))+'<h3>近期作答</h3>'+(k.history.slice().reverse().map(x=>`<details><summary>${h(x.reason)} · ${h(x.stem.split('```')[0])}</summary>${result(x)}</details>`).join('')||'<p>还没有作答记录。</p>'))}
 function weak(){const k=points.filter(x=>x.total).sort((a,b)=>a.right/a.total-b.right/b.total||a.total-b.total)[0];if(k)node(k.id);else toast('还没有有效作答，先试试自主练习。')}
 function wrong(){
   const seen=new Set(),rows=[];
   for(const x of log){
     if(x.correct!==false||x.rootAttempt)continue;
     const key=JSON.stringify([x.mid,x.kp,x.stem]);if(seen.has(key))continue;seen.add(key);
     const family=log.filter(y=>y.id===x.id||y.rootAttempt===x.id);
     const last=family.find(y=>y.mode==='variant'&&y.correct!==null);
     const redo=family.find(y=>y.mode==='redo'&&y.correct!==null);
     const status=last?(last.correct?'已验证':'验证未通过'):redo?.correct?'已订正':'待重做';
     rows.push({...x,status,family});
   }
 const pick=(key,title,items)=>`<label>${title}<select data-filter="${key}">${opt('','全部')+[...new Set(items.filter(Boolean))].map(v=>opt(v,v,filters[key])).join('')}</select></label>`;
 $('studio').innerHTML=bar(pick('subject','课程',rows.map(x=>x.subject)),pick('kp','知识点',rows.map(x=>x.pointName||x.kp)),pick('status','状态',['待重做','已订正','验证未通过','已验证']))+tick('variant-ai','允许 DeepSeek 根据该题与知识点生成变式')+(rows.filter(x=>Object.entries(filters).every(([k,v])=>!v||v===(k==='kp'?x.pointName||x.kp:x[k]))).map(x=>panel(`<small>${h(x.title)} · ${h(x.pointName||x.kp)} · ${x.status}</small><br>`+result(x)+`<details><summary>作答与验证历史</summary>${x.family.map(y=>`<p>${y.mode==='variant'?'变式':y.mode==='redo'?'订正':'原题'} · ${rich(y.stem)}<br>${new Date(y.ts*1000).toLocaleDateString()} · ${h(y.given)} · ${h(y.reason)}</p>`).join('')}</details>`)).join('')||panel('这里还没有符合条件的错题。'));formatLater(prac);all('[data-filter]').forEach(el=>el.onchange=()=>{filters[el.dataset.filter]=el.value;wrong()})}
 async function prefs(){const r=await get('ai/status');settings.innerHTML=head('外观与体验','主题保存在当前设备，可随时切换。')+panel(`<label>主题模式<select id="theme-pick">${[['system','跟随系统'],['light','浅色'],['dark','深色']].map(([k,t])=>opt(k,t,localStorage.lux_theme||'system')).join('')}</select></label>`+`<h3>主题色系</h3><div class="lx-palettes">${palettes.map(([key,title])=>`<button class="lx-btn" data-lux="palette" data-key="${key}" aria-pressed="${key===localStorage.luxPalette}"><span class="preview-ui" data-palette="${key}" aria-hidden="true"><i></i><i></i><i></i></span><span>${title}</span><span class="picked" aria-hidden="true">✓</span></button>`).join('')}</div>`+tick('juice','增强动效' ,localStorage.luxMotion!=='off')+'<p>关闭后恢复简洁过渡；系统的减少动态效果设置优先。</p>')+panel(`<h2>AI 服务与授权</h2><h3>知光助手 · ${h(r.state)}</h3><p>${h(r.model)} / 仅在明确同意后发送所选文字。没有可靠结果时使用本地规则。</p>`+bt('刷新状态','refresh','page-settings'))+panel('<h2>LuxLink · 本地只读授权</h2><p>指定外部客户端可读的资料及相关作答，24 小时有效。新授权替换旧凭据。</p>'+(isSignedIn()?docs.map((d,i)=>tick('grant'+i,h(d.title))).join('')+bar(bt('签发只读凭据','grant'),bt('撤销全部授权','revoke')):bt('登录','login')))+panel('<h2>设置与帮助</h2>'+bar(bt('使用指南','guide'),isSignedIn()?bt('制定复习计划','week'):'')+'<h3>关于知光</h3><p>LuxLearn · v0.6.2 明辨 · 精修 / '+h(r.build||'本地开发版')+'</p>');
 $('theme-pick').onchange=e=>{localStorage.lux_theme=e.target.value;syncTheme()};$('juice').onchange=e=>{localStorage.luxMotion=e.target.checked?'on':'off';motion()}}
 // In-memory only. Closing the panel never discards a response still in flight.
 const threads=new Map();
 let channel='';
 function messages(){return threads.get(channel)||[]}
 function drawReply(){
   const dest=$('reply');if(!dest)return;
   const rows=messages(),item=rows.at(-1);reply=item?.reply||'';
   dest.innerHTML=rows.map((r,i)=>`<article><small>${h(r.question)}</small>
     ${r.pending?'<p class="reply-loading" role="status">'+h(r.pending)+'</p>':`
       <strong class="reply-engine">${h(r.engine)}</strong>${info(r.notice)}
       <div class="reply-body">${rich(r.reply)}</div>
       ${r.quote?`<blockquote>${h(r.quote)}</blockquote>`+bt('回到原文','answer-source',r.source):''}
       ${i===rows.length-1&&r.reply?bar(bt('存成草稿','note'),bt('完整解析','explain')):''}`}</article>`).join('');
   formatLater(dest);dest.lastElementChild?.scrollIntoView({behavior:document.documentElement.dataset.juice==='on'?'smooth':'instant',block:'start'});
 }
 function ask(x){
   if(!requireAccount())return;
   ctx=x?{materialId:x.mid,source:x.source,low:true}:doc?.sources[at]?{materialId:doc.id,source:doc.sources[at].id}:{};
   selection=x?'题目：'+x.stem+(x.options?.length?'\n选项：'+x.options.join(' / '):'')+'\n\n我的回答：'+(x.given||'未作答'):window.getSelection().toString().trim().slice(0,1500);
   if(!x&&detailNote){
     if(detailMid){ctx={materialId:detailMid,source:detailNote.firstSource};selection='当前学习包：'+detailNote.title+'（首段）'}
     else selection=('仅参考公开简介，不推测付费正文：'+detailNote.title+' · '+detailNote.content).slice(0,1350);
   }
   channel=JSON.stringify([getUid(),ctx.materialId,ctx.source,x?.id,detailNote?.id]);
   modal('知光助手 · '+(pageNames[view]?.[0]||'学习'),
     '<div id="assistant-state" role="status">正在读取模型状态…</div>'+
     (selection?`<div class="lx-context">${rich(selection)}</div>`:'')+
     '<div id="reply" aria-live="polite"></div>'+field('ask-text','你的问题','',true)+mathPad('ask-text')+
     consent((ctx.materialId?'本次问题、选区和当前原文段落':'本次问题与选区')+'及最近两轮问答','ask-consent')+
     tick('remember-ai','本次对话记住授权（关闭页面后失效）',allowedThreads.has(channel))+
     bar(bt('获取本地提示','send','',true),bt('查看错题','wrong'),bt('薄弱点','weakest'),bt('一周复习','week'))+
     '<small>回复显示在问题框上方。当前页面会保留最近 5 条，刷新或退出登录后清空。切换资料、题目或段落需重新授权。</small>');
   const state=$('assistant-state');
   get('ai/status').then(r=>state.textContent='DeepSeek · '+r.state).catch(()=>state.textContent='无法读取服务状态');
   $('ask-text').rows=3;
   $('ask-text').placeholder=x?'先给我提示和追问，为什么这样判断？':selection||ctx.source?'帮我解释这一段':'请问我正在学什么，再帮我确定今天的学习目标。';
   $('ask-consent').checked=allowedThreads.has(channel);
   const sync=()=>{
     if(check('ask-consent')&&check('remember-ai'))allowedThreads.add(channel);else allowedThreads.delete(channel);
     dlg.querySelector('[data-lux=send]').textContent=check('ask-consent')?'发送给 DeepSeek':'获取本地提示';
   };
   $('remember-ai').onchange=$('ask-consent').onchange=sync;sync();
   drawReply();
 }
 async function send(){
   const input=$('ask-text'),draft=input.value,q=draft.trim()||input.placeholder;
   if(/^(?:请|帮我)?(?:打开|查看|显示|跳到)[^，。！？,!?]{0,15}错题(?:本)?[。！!]?$/.test(q))return openWrong(q);if(/^(?:(?:打开|查看|显示)(?:我的)?薄弱点|我(?:最近)?哪里最?薄弱)[？?。]?$/.test(q))return weakest();if(/^(?:一周复习|(?:帮我|给我)?(?:安排|制定|创建)(?:一个)?一周(?:的)?复习(?:计划)?)[。！!]?$/.test(q))return week();if(/^(?:请|帮我)?(?:把刚才的(?:回答|讲解))?(?:存成|保存为)(?:笔记|草稿)[。！!]?$/.test(q)&&reply)return add(reply);if(!ctx.low&&/^(?:请|帮我|给我|根据第.{1,4}章)?出(?:三|五|十|3|5|10)道(?:练习)?题[。！!]?$/.test(q)){const ch=q.match(/第[一二三四五六七八九十\d]+章/)?.[0];await catalog();const d=ch?docs.find(x=>x.chapter===ch):docs.find(x=>x.id===focus);if(!d)throw Error('找不到对应章节，请在资料库核对。');preselect=/十|10/.test(q)?'10':/三|3/.test(q)?'3':'5';return train(d.id)}
 if(doc&&ctx.materialId===doc.id&&/(?:在哪一?页|定位到原文)[？?。]?$/.test(q)){const k=doc.points.find(x=>q.includes(x.name)||selection.includes(x.name));if(k){dlg.close();return jump(doc.sources.findIndex(s=>s.id===k.source))}if(!selection&&ctx.source){dlg.close();return jump(at)}}

   const rows=messages(),key=channel,consented=check('ask-consent');
   if(rows.at(-1)?.pending)return;
   if(selection.length+q.length+1>2000)throw Error('选区和问题合计请控制在 1999 字以内。');
   const item={question:q,pending:consented?'正在等待 DeepSeek 回复…':'正在查找本地提示…'};
   const context=consented?rows.filter(m=>m.reply).slice(-2).map(m=>({q:m.question.slice(0,2000),a:m.reply.slice(0,2000)})):[];
   rows.push(item);threads.set(key,rows.slice(-5));drawReply();
   const consentBox=$('ask-consent'),button=dlg.querySelector('[data-lux=send]');
   consentBox.checked=allowedThreads.has(key);consentBox.disabled=true;$('remember-ai').disabled=true;
   try{
     const result=await get('assistant',{...ctx,context,selection,question:q,consent:consented,low:!!ctx.low||/为什么|解析|推导/.test(q)});
     if(result.reply&&result.reply===rows.at(-2)?.reply){result.notice=[result.notice,'与上轮提示相同。可以改问具体哪一步，或回到原文核对。'].filter(Boolean).join(' ')}
     Object.assign(item,result);
   }catch(e){item.engine='请求失败';item.notice=e.message}
   finally{
     delete item.pending;consentBox.disabled=false;
     if(key===channel&&$('reply')){$('remember-ai').disabled=false;
       drawReply();
       if(item.reply&&input.isConnected&&input.value===draft)input.value='';
       $('assistant-state').textContent=item.engine==='DeepSeek'?'DeepSeek · 已收到回复':'本轮 · '+(item.engine||'请求失败');
     }
     button.textContent=consentBox.checked?'发送给 DeepSeek':'获取本地提示';
   }
 }
 function openWrong(q=''){train(focus,'log');if(/高数|高等数学/.test(q))filters.subject='高等数学'}
 function weakest(){go('practice',async()=>{log=await get('review');let latest=new Map();for(let r of log)if(r.correct!==null){let k=r.mid+':'+r.kp;if(!latest.has(k))latest.set(k,[]);if(latest.get(k).length<5)latest.get(k).push(r)}const score=a=>a.filter(r=>r.correct).length/a.length;const bad=[...latest.values()].sort((a,b)=>score(a)-score(b))[0]?.[0];focus=bad?.mid||focus;tab='map';await center();weak()})}
 async function week(){
   if(!requireAccount())return;
   const key=epoch;await catalog();if(key!==epoch)return;
   const date=new Date();date.setDate(date.getDate()+7);
   const exam=[date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-');
   modal('考前复习计划',`<label>复习资料<select id="plan-mid">${docs.map(d=>opt(d.id,d.title,(dlg.open&&ctx?.materialId)||focus)).join('')}</select></label>`+
     bar(`<label>考试日期<input id="exam" type="date" value="${exam}"></label>`,`<label>每天可用分钟<input id="minutes" type="number" value="30" min="5" max="180"></label>`)+
     field('goal','目标或难点（选填）')+consent('日期、时长、目标、知识点名称与近期答题统计','plan-ai')+
     '<small>从今天起排到考试前一天，最多 7 天。未授权时按薄弱点生成本地草稿。</small>'+bar(bt('生成草稿','plan-draft','',true))+'<div id="proposal"></div>');
   for(const id of ['exam','minutes','goal','plan-mid','plan-ai'])$(id).oninput=()=>{$('proposal').replaceChildren()};
 }
 async function propose(){
   const params=()=>({mid:val('plan-mid'),exam:val('exam'),minutes:+val('minutes'),goal:val('goal'),consent:check('plan-ai')});
   const dest=$('proposal'),input=params(),r=await get('plan-draft',input);
   if(!dest.isConnected||JSON.stringify(input)!==JSON.stringify(params()))return;
   dest.innerHTML=info(r.engine+' · '+r.lines.length+' 天')+info(r.notice)+field('week','每天一行，可修改后再确认',r.lines.join('\n'),true)+bt('确认安排','schedule',input.mid,true);
   $('week').rows=r.lines.length*2;dest.scrollIntoView({block:'nearest'});
 }
 async function plans(){if(!isSignedIn())return;const data=await get('tasks');let out=$('week-list');if(!out){out=document.createElement('section');out.id='week-list';out.className='prism';$('study-light').after(out)}out.innerHTML=data.length?panel('<h2>本周复习</h2>'+data.map(x=>`<p>${h(x.day)} · ${h(x.title)} ${x.done?'已完成':bt('去练习','train',x.mid)+bt('完成','done',x.id)}</p>`).join('')):''}
 async function action(a,k){const old=log.find(x=>x.id===+k);switch(a){
 case 'palette':return palette(k);case 'guide':return guide();case 'library':return go('library',library);case 'refresh':return mount(k);case 'login':return ensureLogin();case 'close':return closeLens();case 'shelf':return mount(lib.id);
 case 'fav':{const d=docs.find(x=>x.id===k);await patch(d,{favorite:!d.favorite});d.favorite=!d.favorite;shelf();const el=all('[data-lux=fav]').find(b=>b.dataset.key===k);if(el&&d.favorite)el.classList.add('saved');return}
 case 'import':return add();case 'create':case 'upload':return create(a==='upload');case 'read':return read(k);
 case 'pane':$('reader').dataset.pane=k;return;case 'prev':return jump(at-1);case 'next':return jump(at+1);case 'locate':return jump(doc.sources.findIndex(x=>x.id===k));
 case 'organize':return organize();case 'edit':return edit(doc);case 'save':return save();case 'draft':{const d=doc,start=+val('from'),end=+val('to');if(!Number.isInteger(start)||start<1||!Number.isInteger(end)||end<start||end>d.sources.length)throw Error('请检查段落范围');const response=await get(readPath(d.id)+'/organize',{start,end,consent:check('organize-consent')});if(d===doc&&dlg.open&&$('range'))edit({...d,...response});return}
 case 'versions':return modal('查看历史版本',Array.from({length:doc.version},(_,i)=>bt('v'+(i+1),'version',i+1)).join(' ')+'<div id="old-version"></div>');case 'version':{const d=await get(readPath(doc.id)+'?v='+k);$('old-version').textContent=d.title+'\n'+d.summary+'\n'+d.practice;return}
 case 'publish':return publish();case 'clear':return clear();case 'legacy':return openView('page-tutor');case 'train':return train(k);case 'map':return train(k,'map');case 'tab':return train(focus,k);case 'focus':return train(focus,'new',k);
 case 'delivery':{const c=await catalog(),id=acquired(c,k);if(!id)throw Error('资料不可用，请在订单中核对');return instant(id)}case 'instant':return instant(k);case 'quick':return quickStart();
 case 'print':case 'answers':return printPaper(a==='answers');
 case 'flag':{
   const reason=await Reading.ask('题目有误？','提交题干、选项、标答与解析给管理员，不含你的作答。该题暂不计分，已发铜板不变。',true);if(!reason?.trim())return;
   const page=epoch,data=await get('review/'+k+'/flag',{reason});if(epoch!==page)return;dlg.close();
   if(prac.querySelector('.lx-done')&&currentPaper===old.paperId)showResults(data);else await center();toast('已提交复核，本题暂不计分');return
 }
 case 'start':return start();case 'retry':case 'variant':return start(old,a==='variant');case 'submit':return submit();case 'supplement':return supplement(old);case 'cite':return read(old.mid,old.source);case 'backsource':return read(focus,k);
 case 'node':return node(k);case 'weak':return weak();case 'in':case 'out':return scale(a==='in'?1.2:1/1.2);case 'draw':case 'list':return graphMode(a);
 case 'wrong':return openWrong();case 'weakest':return weakest();case 'ask':return ask();case 'why':return ask(old);case 'explain':$('ask-text').value='请给出完整解析，逐步说明依据：'+(messages().at(-1)?.question||'');$('ask-text').focus();return;case 'send':return send();case 'note':return add(reply);case 'answer-source':return read(ctx.materialId,k);case 'week':return week();case 'plan-draft':return propose();case 'schedule':await get('tasks',{mid:k,lines:val('week').split('\n')});dlg.close();return openView('page-workspace');case 'done':await get('tasks/'+k,{});return plans();
 case 'grant':{const ids=docs.filter((d,i)=>check('grant'+i)).map(x=>x.id);if(!ids.length)throw Error('请勾选授权资料');const data=await get('link/grant',{ids});modal('只显示一次 · 请妥善保管','<p>仅放在可信客户端的 LUX_LINK_TOKEN 中，不要发到聊天或代码库。</p><textarea readonly>'+h(data.token)+'</textarea>');return}
 case 'revoke':await get('link/revoke',{});toast('已撤销只读凭据');return;
 }}
 function closeLens(){
   if(document.documentElement.dataset.juice!=='on')return dlg.close();
   const header=$('lens-title');
   const exit=dlg.animate([{opacity:1,translate:'0'},{opacity:0,translate:'24px 0'}],{duration:150,easing:'ease-in'});
   exit.onfinish=()=>{if(header===$('lens-title'))dlg.close()};
 }
 dlg.onclose=()=>{if(!dlg.open)dlg.replaceChildren()};
 document.addEventListener('click',async e=>{const b=e.target.closest('[data-lux]');if(!b||b.ariaBusy==='true')return;const a=b.dataset.lux;if(a==='symbol'||a==='insert-formula')return insertMath(b,b.dataset.key);const wait=b.matches('button')&&['upload','draft','create','start','quick','flag','plan-draft','submit','supplement','send','save','variant','retry','grant','schedule','explain'].includes(a);const original=b.textContent;if(wait){b.disabled=true;b.ariaBusy='true';b.textContent=a==='draft'?'正在整理并核对引用…':a==='supplement'||(a==='submit'&&check('grade-consent'))?'正在批改…':'处理中…'}try{await action(a,b.dataset.key)}catch(err){fail(err)}finally{if(wait&&b.isConnected){b.disabled=false;b.ariaBusy='false';b.textContent=a==='send'?(check('ask-consent')?'发送给 DeepSeek':'获取本地提示'):original}}});
 return {mount,delivery,detail,delivered,welcome,polish:()=>run(polish),clear,plans:()=>run(plans)};
})();
