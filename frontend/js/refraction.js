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
 const demo={id:'demo',title:'导数与连续性 · 免费示例',subject:'高等数学',chapter:'第二章',readonly:true};
 const readPath=id=>'materials/'+encodeURIComponent(id), fail=e=>{let out=dlg.open?$('lens-error'):null;if(out)out.textContent=e.message;else toast(e.message)};
 const run=task=>Promise.resolve().then(task).catch(fail);
 function modal(title,body){dlg.innerHTML=`<header class="lx-head"><h2 id="lens-title">${h(title)}</h2>${bt('关闭','close')}</header>${body}<p id="lens-error" role="alert"></p>`;if(!dlg.open)dlg.showModal();dlg.scrollTop=0;}
 function go(page,fn){finishVisualChange();dlg.close();next=fn;showPage('page-'+page,undefined,true)}
 function motion(){document.documentElement.dataset.juice=localStorage.luxMotion!=='off'&&!reducedMotion.matches?'on':'off'}
 motion();reducedMotion.addEventListener('change',motion);
 function nav(){for(const sel of ['.rail-nav','.mobile-tabs']){const nav=document.querySelector(sel),active=nav.querySelector('[aria-current]');if(!active){nav.style.setProperty('--mark','0');continue}nav.style.setProperty('--mark','1');nav.style.setProperty('--dy',active.offsetTop+'px');nav.style.setProperty('--dx',active.offsetLeft+active.offsetWidth/2+'px')}}
 window.addEventListener('resize',nav);
 async function catalog(){let c=await get('materials');docs=[...c.materials,demo];return c}
 function mount(id){view=id;const key=++epoch;requestAnimationFrame(nav);const fn=next;next=null;
   if(id!=='page-publish'&&pack)clear();
   if(id!=='page-library')doc=null;
   const area=[lib,prac,settings].find(x=>x.id===id);if(!area)return;
   if(!isSignedIn()&&area!==settings){area.innerHTML=head(area===lib?'私人资料库':'练习中心','登录后即可使用高数示例，无需购买。',bt('登录或注册','login','',true));return}
   area.innerHTML='<p role="status">正在读取…</p>';
   run(async()=>{try{if(isSignedIn())await catalog();if(key!==epoch)return;if(fn)return await fn();if(area===lib)library();else if(area===prac)await center();else await prefs()}catch(e){if(key===epoch)area.innerHTML=panel(h(e.message)+bt('重试','refresh',id))}})
 }
 function library(){doc=null;lib.innerHTML=head('私人资料库','按课程整理，只有主动发布的简介会出现在市场。',bt('＋ 导入资料','import','',true))+bar(field('lx-search','查找课程、章节或标签'),tick('onlyFav','只看收藏'))+'<div id="shelf"></div>'; $('lx-search').oninput=shelf;$('onlyFav').onchange=shelf;shelf()}
 function shelf(){const list=docs.filter(d=>(!check('onlyFav')||d.favorite)&&[d.title,d.subject,d.chapter,d.tags].join(' ').toLowerCase().includes(val('lx-search').toLowerCase()));$('shelf').innerHTML=list.map(d=>`<article class="lx-row"><div>${uiIcon(d.pdf?'file':'book')}</div><div><small>${h([d.subject||'未分类',d.chapter,d.origin?'已获取':d.readonly?'示例':'私密',d.pdf?d.pages+' 页':'文字'].filter(Boolean).join(' / '))}</small><h3>${h(d.title)}</h3><small>${h(d.tags)}</small></div>${bar(d.readonly?'':bt(d.favorite?'已收藏':'收藏','fav',d.id),bt('阅读','read',d.id,true),bt('练习','train',d.id))}</article>`).join('')||panel('没有匹配的资料。')}
 function add(text=''){modal('导入私人资料',field('lx-title','标题','')+field('lx-subject','课程（可稍后整理）')+field('lx-text','粘贴原文 · 每行一个段落',text,true)+bt('保存文字','create','',true)+'<hr><label>带文字层的 PDF · 最大 10 MB<input type="file" id="lx-pdf" accept="application/pdf"></label><p>仅在服务器提取文字。数学公式可能错行，请对照原页核实。</p>'+bt('导入 PDF','upload','',true))}
 async function create(pdf){let r;if(pdf){const file=$('lx-pdf').files[0];if(!file||file.size>10485760)throw Error('请选择 10 MB 以内的 PDF');const form=new FormData();form.append('file',file);const res=await fetch('/api/v1/materials/pdf',{method:'POST',body:form});r=await res.json();if(!res.ok)throw Error(r.detail)}else r=await get('materials',{title:val('lx-title'),subject:val('lx-subject'),content:val('lx-text')});read(r.material.id)}
 function read(id,sid){go('library',async()=>{const key=epoch,d=await get(readPath(id));if(epoch!==key)return;doc=d;focus=id;at=sid?d.sources.findIndex(s=>s.id===sid):d.position;if(at<0)throw Error('未找到该引用');reader();if(sid)source(true)})}
 function reader(){const d=doc,id=d.id;lib.innerHTML=bar(bt('‹ 资料库','shelf'),bt('练习','train',id),bt('知识光谱','map',id),bt('问助手','ask'))+head(d.title,[d.subject,d.chapter,d.grade,d.tags,'版本 '+d.version].filter(Boolean).join(' / '),d.readonly?'':bar(bt('整理','organize','',true),bt('编辑','edit'),d.origin?'':bt('发布学习包','publish')))+`<div class="lx-bar lx-reader-tabs">${bt('原文','pane','src')}${bt('整理稿','pane','notes')}${bt('知识点','pane','links')}</div><div id="reader" data-pane="src"><section id="lx-src" class="lx-panel"></section><section class="lx-panel" id="lx-notes"><h2>整理稿</h2><div id="md">${d.summary?'排版中…':'还没有整理稿。可选择原文范围，生成可编辑草稿。'}</div><div id="lx-links"><h2>知识点 · ${d.points.length}</h2>${d.points.map(k=>bt(k.name,'locate',k.source)).join(' ')}</div></section></div>`+bar(...['md','json'].map(f=>`<a class="lx-btn" download="LuxLearn.${f}" href="/api/v1/${readPath(id)}/export?format=${f}">导出 ${f.toUpperCase()}</a>`),d.pdf?`<a class="lx-btn" href="/api/v1/sources/${id}">下载原 PDF</a>`:'',d.version>1?bt('历史版本','versions'):'');source();if(d.summary||d.supplement||d.practice)run(async()=>{const node=$('md');node.innerHTML=(await get('render',{text:[d.summary,d.supplement&&'## AI 补充\n'+d.supplement,d.practice&&'## 例题\n'+d.practice].filter(Boolean).join('\n\n')})).html})}
 function source(save=false){const s=doc.sources[at];if(!s){$('lx-src').textContent='旧资料没有可读取的文字层';return}$('reader').dataset.pane='src';$('lx-src').innerHTML=bar(bt('上一段','prev'),`<label>段落 <input id="goto" type="number" min="1" max="${doc.sources.length}" value="${at+1}"> / ${doc.sources.length}</label>`,bt('下一段','next'))+`<small>原文摘录 · ${h(s.id)} ${s.page?' / 第 '+s.page+' 页':''}</small><blockquote>${h(s.text)}</blockquote>`+(s.page&&doc.pdf?`<div class="lx-page"><img alt="PDF 第 ${s.page} 页" src="/api/v1/sources/${doc.id}?page=${s.page}">${s.boxes.map(([x,y,w,l])=>`<i style="left:${x*100}%;top:${y*100}%;width:${w*100}%;height:${l*100}%"></i>`).join('')}</div>`:doc.sources.slice(Math.max(0,at-2),at+4).map(x=>`<button class="lx-source ${s===x?'chosen':''}" data-lux="locate" data-key="${x.id}">${h(x.text)}</button>`).join(''));
 $('goto').onchange=e=>jump(+e.target.value-1);if(save&&!doc.readonly)run(()=>patch(doc,{position:at}))}
 function jump(i){if(!Number.isInteger(i)||!doc.sources[i])return;at=i;source(true);$('lx-src').scrollIntoView({block:'nearest'})}
 const patch=(d,p)=>get(readPath(d.id),{version:d.version,...p},'PATCH');
 function organize(){modal('按段落整理',bar(field('from','起始段',1),field('to','结束段',doc.sources.length))+'<p>单次不超过 2 万字。先预览，再决定是否更新整理稿。原文保持不变。</p><div id="range"></div>'+consent('上述范围内的原文')+bt('生成整理草稿','draft','',true));const preview=()=>{const rows=doc.sources.slice(+val('from')-1,+val('to'));$('range').textContent=rows.length+' 段 · '+rows.reduce((a,s)=>a+s.text.length+s.id.length+2,0)+' 字（含引用）'};$('from').oninput=$('to').oninput=preview;preview()}
 const labels={title:'标题',subject:'课程',chapter:'章节',grade:'年级',tags:'标签',summary:'整理稿 · Markdown / LaTeX',supplement:'AI 补充',practice:'例题与解析',description:'发布简介建议'};
 function edit(d){draft=d;modal('编辑 · '+(d.engine||'新版本'),Object.entries(labels).map(([k,t],i)=>field('f-'+k,t,d[k],i>=5)).join('')+`<h3>知识点与上级关联</h3>`+d.points.map((k,i)=>`<details><summary>${h(k.name)} · ${h(k.source)}</summary><blockquote>${h(k.quote)}</blockquote>${field('k'+i,'名称',k.name)}<label>上级<select id="parent${i}">${opt('','课程根节点')+d.points.filter(x=>x!==k).map(x=>opt(x.id,x.name,k.parent)).join('')}</select></label></details>`).join('')+bt('保存为新版本','save','',true))}
 async function save(){const changes=Object.fromEntries(Object.keys(labels).map(k=>[k,val('f-'+k)]));changes.points=draft.points.map((x,i)=>({...x,name:val('k'+i),parent:val('parent'+i)}));const d=await patch(doc,changes);dlg.close();doc=d;reader();toast('已保存版本 '+d.version)}
 function clear(){pack=null;$('share-info').innerHTML=''}
 function publish(){const d=doc;pack={materialId:d.id,version:d.version,share:true};$('share-info').innerHTML=panel(`<strong>交付预览 · ${h(d.title)} v${d.version}</strong><p>${d.pdf?'原始 PDF':'原始文字'} · ${d.sources.length} 段 · ${d.points.length} 个知识点及引用${d.summary?' · 整理稿':''}${d.practice?' · 例题':''}${d.supplement?' · AI 补充':''}。不含个人学习记录。下方简介将公开。</p>`+tick('share-ok','我有权分享并确认交付以上内容')+bt('取消附带学习包','clear'));
 $('p-title').value=d.title;$('p-content').value=d.description||[d.subject,d.chapter,d.tags].filter(Boolean).join(' · ');$('p-practice').value='';for(let f of ['subject','grade']){const el=$('p-'+f);if(d[f]){if(![...el.options].some(o=>o.value===d[f]))el.add(new Option(d[f],d[f]));el.value=d[f]}}dlg.close();openView('page-publish')}
 function delivery(){if(pack&&!check('share-ok')){toast('请先确认分享权限及交付范围');return null}return pack||{}}
 function detail(n){if(!n.package)return;const el=document.createElement('div');el.className='prism lx-panel';el.textContent=['学习包','含原文',n.organized&&'已整理',n.examples&&'含例题',n.hasPractice&&'可练习'].filter(Boolean).join(' · ');$('detail-box').prepend(el);if(isSignedIn())run(async()=>{const c=await catalog(),id=c.published[n.id]||docs.find(d=>d.origin===n.id)?.id;if(id)el.insertAdjacentHTML('beforeend',bar(bt('阅读学习包','read',id),bt('练习','train',id,true)))})}
 async function polish(){if(!requireAccount()||!confirm('将公开简介发送给 DeepSeek 润色？'))return;const r=await api('/api/ai/polish',{method:'POST',body:JSON.stringify({uid:getUid(),content:val('p-content'),consent:true})});if(r.engine==='DeepSeek')$('p-content').value=r.reply;toast(r.engine)}
 const kinds=['单选','判断','填空','简答','计算'];
 function train(id,t='new',kp=''){focus=id;target=kp;tab=t;filters={};go('practice',center)}
 async function center(){const key=epoch;if(!docs.some(d=>d.id===focus))focus='demo';const d=docs.find(d=>d.id===focus);const [p,l]=await Promise.all([get('knowledge/'+focus),get('review')]);if(key!==epoch)return;points=p;log=l;
 prac.innerHTML=head('练习中心','每个知识点只看最近五次有效作答，自查不计分。',bt('旧版练习与打卡','legacy'))+`<div class="lx-tabs">${[['new','自主练习'],['map','知识光谱'],['log','错题本'],['short','简答记录']].map(([k,v])=>bt(v,'tab',k,k===tab)).join('')}</div><label ${['log','short'].includes(tab)?'hidden':''}>练习资料 · 课程 / 章节<select id="lx-doc">${docs.map(x=>opt(x.id,[x.subject,x.chapter,x.title].filter(Boolean).join(' / '),focus)).join('')}</select></label><div id="studio"></div>`;
 $('lx-doc').onchange=e=>train(e.target.value,tab);if(tab==='map')return graph();if(tab==='log')return wrong();if(tab==='short')return shortHistory();
 $('studio').innerHTML=panel(`<label>知识点<select id="lx-kp">${opt('','全部知识点')+points.map(x=>opt(x.id,x.name,target)).join('')}</select></label>`+bar(`<label>题数<select id="qty">${[3,5,10].map(x=>opt(x,x+' 道',5)).join('')}</select></label>`,`<label>难度<select id="level"><option value="1">基础</option><option value="2">进阶</option><option value="3">挑战</option></select></label>`)+bar(...kinds.map((x,i)=>tick('kind'+i,x,true)))+tick('lx-consent','<span id="practice-scope"></span>')+'<p class="lx-caption" id="practice-fee"></p>'+bar(bt('生成练习','start','',true),bt('阅读原文','read',d.id),bt('问助手','ask')))+`<div class="lx-row"><div>${uiIcon('layers')}</div><div><h3>${points.length} 个知识点</h3><p>${points.filter(x=>x.state==='待复习').length} 个待复习 · ${points.filter(x=>x.state==='逐步掌握').length} 个逐步掌握</p></div>${bt('查看光谱','map',focus)}</div>`;if(preselect){$('qty').value=preselect;preselect=''}
 const scope=()=>{
   const short=check('kind3');
   $('practice-scope').textContent='同意将所选知识点摘录发给 DeepSeek 出题'+(short?'，并在交卷时发送简答题、我的作答和评分依据进行批改':'');
   $('practice-fee').textContent=short?'出题和批改可能分别计费。交卷前可取消批改，也可先用本地题库，只在交卷时开启批改。':'默认使用免费本地题库，DeepSeek 出题可能计费。';
 };
 $('kind3').onchange=()=>{if(check('kind3'))$('lx-consent').checked=false;scope()};scope();
 }
 const isShort=x=>x.kind==='简答';
 async function start(old,variant=false){
   const mid=old?old.mid:focus,p=old?{retry:old.id,variant,consent:variant&&check('variant-ai')}:{count:+val('qty'),level:+val('level'),kp:val('lx-kp'),kinds:kinds.filter((x,i)=>check('kind'+i)),consent:check('lx-consent')};
   if(!old&&!p.kinds.length)throw Error('至少选择一种题型');
   const agreed=!old&&p.consent&&p.kinds.includes('简答');
   const key=epoch,set=await get('practice',{mid,...p});if(key!==epoch)return;
   dlg.close();focus=mid;paper=set;
   const n=set.questions.filter(isShort).length;
   const box=n?`<section class="lx-grade">${tick('grade-consent','同意交卷时将 '+n+' 道简答题、我的作答和评分依据发给 DeepSeek 批改（可能计费）',agreed)}<small>只评本组简答，不计入正确率和掌握度。</small></section>`:'';
   prac.innerHTML=head('完成这组练习',set.engine+' · '+set.questions.length+' 道'+(set.requested>set.questions.length?'（可靠题目不足，已按实际数量生成）':''),bt('退出本组','tab','new'))+info(set.notice)+
     set.questions.map((q,i)=>panel(`<small>第 ${i+1} 题 / ${h(q.kind)} · ${h(q.engine)}</small><h3>${h(q.stem)}</h3>`+(q.options.length?q.options.map(o=>`<label class="lx-opt"><input type="radio" name="q${i}" value="${h(o)}">${h(o)}</label>`).join(''):field('q'+i,isShort(q)?'写出判断和理由':'填写数值，不带单位','',isShort(q))))).join('')+box+bt('交卷并核对','submit','',true)+'<p role="status" id="grade-progress"></p>';
   if(n){const sync=()=>prac.querySelector('[data-lux=submit]').textContent=check('grade-consent')?'交卷并请 DeepSeek 批改':'交卷 · 简答自查';$('grade-consent').onchange=sync;sync()}
   window.scrollTo(0,0)
 }
 async function submit(){
   const answers=Object.fromEntries(paper.questions.map((q,i)=>[q.qid,document.querySelector(`input[name=q${i}]:checked`)?.value||val('q'+i)]));
   const key=epoch,box=$('grade-consent'),agreed=check('grade-consent'),progress=$('grade-progress');
   if(box)box.disabled=true;
   if(agreed)progress.textContent=`正在等待 DeepSeek 批改 ${paper.questions.filter(isShort).length} 道简答题…`;
   try{
     const r=await get('practice/'+paper.id+'/submit',{answers,consent:agreed});
     if(key!==epoch)return;showResults(r);refreshMeThen(()=>{});
   }finally{if(box)box.disabled=false;progress.textContent=''}
 }
 function showResults(r){
   log=r.results;
   const total=log.filter(isShort).length,graded=log.filter(x=>isShort(x)&&x.comment).length;
   const ai=total?`<section class="lx-grade" role="status"><strong>DeepSeek 批改 ${graded} / ${total} 道</strong><p>简答评语供参考，不计入正确率和掌握度。</p>${info(r.notice)}${graded<total?bt('补评未批改的 '+(total-graded)+' 道简答','supplement','',true):''}</section>`:'';
   prac.innerHTML=`<section class="lx-done">${head(r.valid?'答对 '+r.right+' / '+r.valid+' · '+Math.round(100*r.right/r.valid)+'%':graded?'简答评语已更新':'已交卷 · 请核对答案',`今日学习光谱已点亮 · 获得 ${r.reward} 铜板 · 计分 ${r.valid} 道`)}${bar(bt('查看知识光谱','map',focus,true),bt('再练一组','train',focus),bt('错题本','tab','log'),...(total?[bt('简答记录','tab','short')]:[]))}</section>`+ai+(log.some(x=>x.correct===false)?tick('variant-ai','允许 DeepSeek 根据错题和知识点生成变式'):'')+log.map(x=>panel(result(x))).join('');window.scrollTo(0,0)
 }
 function shortHistory(){
   const rows=log.filter(isShort);
   $('studio').innerHTML='<p class="lx-caption">按交卷时间倒序排列。补评只发送所选题目，不会再次计分。</p>'+(rows.map(x=>`<details class="lx-panel" id="attempt-${x.id}"><summary>${h(x.comment?'已批改':'未批改')} · ${h(x.title)} · ${new Date(x.ts*1000).toLocaleString()}<br>${h(x.stem)}</summary><div>${shortBody(x)}</div></details>`).join('')||panel('暂无简答作答。先在自主练习中选择简答题。'));
 }
 function shortBody(x,msg=''){return result(x)+info(msg)+(x.comment?'':bt('请 DeepSeek 补评本题','supplement',x.id,true))}
 async function supplement(x){
   if(!confirm(`将${x?'本题':'本组尚未批改的简答题'}的题干、作答和评分依据发送给 DeepSeek 补评？可能计费，不会重复计分。`))return;
   const key=epoch,path=x?(x.paperId||'history'):paper.id;
   const r=await get('practice/'+path+'/grade',{consent:true,attemptId:x?.id});
   if(key!==epoch)return;
   if(!x)return showResults(r);
   Object.assign(x,r.results.find(v=>v.id===x.id));
   $('attempt-'+x.id).querySelector('summary').firstChild.textContent=(x.comment?'已批改':'未批改')+' · '+x.title+' · '+new Date(x.ts*1000).toLocaleString();
   $('attempt-'+x.id).querySelector('div').innerHTML=shortBody(x,x.comment?'':r.notice);
 }
 function result(x){return `<small class="${x.correct===false?'miss':x.correct===true?'hit':'self-check'}">${h(x.reason)} · ${h(x.judge)}</small><h3>${h(x.stem)}</h3><p>你的答案：${h(x.given)}</p>${x.comment?`<div class="lx-grade lx-comment"><b>DeepSeek 评语</b><p>${h(x.comment)}</p></div>`:''}<details ${x.correct===true?'':'open'}><summary>核对答案与解析</summary><p>${h(x.answer)} · ${h(x.explanation)}</p></details><blockquote>${h(x.quote)}</blockquote>`+bar(bt('原文依据','cite',x.id),bt('追问提示','why',x.id),...(x.correct===false?[bt('重做','retry',x.id),bt('变式验证','variant',x.id,true)]:[]))}
 const states=['未学习','练习不足','待复习','逐步掌握'],symbols=['○','◐','△','●'];
 function graph(){zoom=1;const pos=new Map(),depth=(k,seen=new Set())=>{const p=points.find(x=>x.id===k.parent);if(!p||seen.has(p))return 0;seen.add(p);return Math.min(5,1+depth(p,seen))};let width=560;points.forEach((k,i)=>{const x=166+depth(k)*190;pos.set(k.id,[x,i*76+45]);width=Math.max(width,x+196)});const height=Math.max(190,points.length*76+16),root=height/2;
 const paths=points.map(k=>{const [x,y]=pos.get(k.id),[a,b]=pos.get(k.parent)||[-50,root];return `<path d="M${a+156} ${b} C${a+185} ${b},${x-30} ${y},${x} ${y}"/>`}).join('');
 const nodes=points.map((k,i)=>{const [x,y]=pos.get(k.id),j=states.indexOf(k.state);return `<g class="node st${j}" transform="translate(${x},${y})" tabindex="0" role="button" aria-label="${h(k.name+' '+k.state)}" data-lux="node" data-key="${k.id}" style="--i:${Math.min(i,10)}"><rect y="-28" width="156" height="56" rx="6"/><text x="10" y="-4">${symbols[j]} ${h(k.name.slice(0,8))}</text><text x="12" y="17" class="ratio">${k.state} · ${k.right}/${k.total}</text></g>`}).join('');
 $('studio').innerHTML=bar(bt('关系图','draw'),bt('列表','list'),bt('−','out'),bt('＋','in'),bt('聚焦薄弱点','weak'))+`<div id="graph"><svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" xmlns="http://www.w3.org/2000/svg"><g class="rays">${paths}</g><path fill="var(--brand)" d="M12 ${root+24}l46 -66 48 66Z"/><text x="43" y="${root+10}" fill="var(--paper)">课程</text>${nodes}</svg></div><div id="graph-list" hidden>${points.map(k=>`<div class="lx-row"><span>${symbols[states.indexOf(k.state)]}</span><div>${h(k.name)}<p>${k.state} · ${k.right}/${k.total}</p></div>${bt('详情','node',k.id)}</div>`).join('')}</div>`;
 const g=$('graph');let drag;g.onpointerdown=e=>{if(e.target.closest('.node')||e.pointerType==='touch')return;drag=[e.clientX+g.scrollLeft,e.clientY+g.scrollTop];g.setPointerCapture(e.pointerId)};g.onpointermove=e=>{if(drag)g.scrollTo(drag[0]-e.clientX,drag[1]-e.clientY)};g.onlostpointercapture=()=>drag=null;g.onkeydown=e=>{if(['Enter',' '].includes(e.key)&&e.target.dataset.key){e.preventDefault();node(e.target.dataset.key)}};g.onwheel=e=>{if(e.ctrlKey){e.preventDefault();scale(e.deltaY<0?1.15:.87)}};if(mobileLayout.matches)g.scrollLeft=116;
 }
 function scale(v){const svg=$('graph').firstElementChild;zoom=Math.min(2,Math.max(.5,zoom*v));svg.style.width=svg.viewBox.baseVal.width*zoom+'px';svg.style.height=svg.viewBox.baseVal.height*zoom+'px'}
 function node(id){const k=points.find(x=>x.id===id);if(!k)return;modal(k.name,`<p>${k.state} · 最近 ${k.total} 次有效练习，答对 ${k.right} 次</p><blockquote>${h(k.quote)}</blockquote>`+bar(bt('定位原文','backsource',k.source),bt('针对性练习','focus',k.id,true))+'<h3>近期作答</h3>'+(k.history.slice().reverse().map(x=>`<details><summary>${h(x.reason)} · ${h(x.stem)}</summary>${result(x)}</details>`).join('')||'<p>还没有作答记录。</p>'))}
 function weak(){const k=points.filter(x=>x.total).sort((a,b)=>a.right/a.total-b.right/b.total||a.total-b.total)[0];if(k)node(k.id);else toast('还没有有效作答，先试试自主练习。')}
 function wrong(){const seen=new Set(),fixed=new Set(log.filter(x=>x.correct&&x.retry).map(x=>x.retry)),rows=[];for(const x of log){const key=JSON.stringify([x.mid,x.kp,x.stem]);if(seen.has(key)||x.correct!==false)continue;seen.add(key);rows.push({...x,status:fixed.has(x.id)?'已验证':'待重做'})}
 const pick=(key,title,items)=>`<label>${title}<select data-filter="${key}">${opt('','全部')+[...new Set(items.filter(Boolean))].map(v=>opt(v,v,filters[key])).join('')}</select></label>`;
 $('studio').innerHTML=bar(pick('subject','课程',rows.map(x=>x.subject)),pick('kp','知识点',rows.map(x=>x.pointName||x.kp)),pick('status','状态',['待重做','已验证']))+tick('variant-ai','允许 DeepSeek 根据该题与知识点生成变式')+(rows.filter(x=>Object.entries(filters).every(([k,v])=>!v||v===(k==='kp'?x.pointName||x.kp:x[k]))).map(x=>panel(`<small>${h(x.title)} · ${h(x.pointName||x.kp)} · ${x.status}</small><br>`+result(x)+`<details><summary>同题作答历史</summary>${log.filter(y=>y.mid===x.mid&&y.kp===x.kp&&y.stem===x.stem).map(y=>`<p>${new Date(y.ts*1000).toLocaleDateString()} · ${h(y.given)} · ${h(y.reason)}</p>`).join('')}</details>`)).join('')||panel('这里还没有符合条件的错题。'));all('[data-filter]').forEach(el=>el.onchange=()=>{filters[el.dataset.filter]=el.value;wrong()})}
 async function prefs(){const r=await get('ai/status');settings.innerHTML=head('外观与体验','知光 LuxLearn · v0.5.2 折光 · '+(r.build||'本地开发版'))+panel(`<label>主题模式<select id="theme-pick">${[['system','跟随系统'],['light','浅色'],['dark','深色']].map(([k,t])=>opt(k,t,localStorage.lux_theme||'system')).join('')}</select></label>`+tick('juice','增强动效',localStorage.luxMotion!=='off')+'<p>关闭后恢复简洁过渡；系统的减少动态效果设置优先。</p>')+panel(`<h2>知光助手 · ${h(r.state)}</h2><p>${h(r.model)} / 仅在明确同意后发送所选文字。没有可靠结果时使用本地规则。</p>`+bt('刷新状态','refresh','page-settings'))+panel('<h2>LuxLink · 本地只读授权</h2><p>指定外部客户端可读的资料及相关作答，24 小时有效。新授权替换旧凭据。</p>'+(isSignedIn()?docs.map((d,i)=>tick('grant'+i,h(d.title))).join('')+bar(bt('签发只读凭据','grant'),bt('撤销全部授权','revoke')):bt('登录','login')));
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
       <p class="reply-body">${h(r.reply)}</p>
       ${r.quote?`<blockquote>${h(r.quote)}</blockquote>`+bt('回到原文','answer-source',r.source):''}
       ${i===rows.length-1&&r.reply?bar(bt('存成草稿','note'),bt('完整解析','explain')):''}`}</article>`).join('');
   dest.lastElementChild?.scrollIntoView({behavior:document.documentElement.dataset.juice==='on'?'smooth':'instant',block:'start'});
 }
 function ask(x){
   if(!requireAccount())return;
   ctx=x?{materialId:x.mid,source:x.source,low:true}:doc?.sources[at]?{materialId:doc.id,source:doc.sources[at].id}:{};
   selection=x?'题目：'+x.stem+'，我的回答：'+x.given:window.getSelection().toString().trim().slice(0,1500);
   channel=JSON.stringify([getUid(),ctx.materialId,ctx.source,x?.id]);
   modal('知光助手 · '+(pageNames[view]?.[0]||'学习'),
     '<div id="assistant-state" role="status">正在读取模型状态…</div>'+
     (selection?`<blockquote>${h(selection)}</blockquote>`:'')+
     '<div id="reply" aria-live="polite"></div>'+field('ask-text','你的问题',x?'先给我提示和追问，为什么这样判断？':selection?'帮我解释这一段':'',true)+
     consent(ctx.materialId?'本次问题、选区和当前原文段落':'本次问题与选区','ask-consent')+
     bar(bt('获取本地提示','send','',true),bt('查看错题','wrong'),bt('薄弱点','weakest'),bt('一周复习','week'))+
     '<small>回复显示在问题框上方。当前页面会保留最近 5 条，刷新或退出登录后清空。每轮单独授权。</small>');
   const state=$('assistant-state');
   get('ai/status').then(r=>state.textContent='DeepSeek · '+r.state).catch(()=>state.textContent='无法读取服务状态');
   $('ask-text').rows=3;
   $('ask-consent').onchange=()=>dlg.querySelector('[data-lux=send]').textContent=check('ask-consent')?'发送给 DeepSeek':'获取本地提示';
   drawReply();
 }
 async function send(){
   const q=val('ask-text');if(!q)throw Error('请先输入问题');
   if(/^(?:请|帮我)?(?:打开|查看|显示|跳到).*错题/.test(q))return openWrong(q);if(/^(?:(?:打开|查看|显示).*薄弱|我(?:最近)?哪里最?薄弱)/.test(q))return weakest();if(/^(?:一周复习$|(?:帮我|给我)?(?:安排|制定|创建).*一周)/.test(q))return week();if(/存成|保存.*笔记/.test(q)&&reply)return add(reply);if(/^(?:请|帮我|给我|根据第.{1,4}章)?出[一二三四五六七八九十0-9]*道?.{0,3}题/.test(q)){const ch=q.match(/第[一二三四五六七八九十\d]+章/)?.[0];await catalog();const d=ch?docs.find(x=>x.chapter===ch):docs.find(x=>x.id===focus);if(!d)throw Error('找不到对应章节，请在资料库核对。');preselect=/十|10/.test(q)?'10':/三|3/.test(q)?'3':'5';return train(d.id)}
 if(doc&&ctx.materialId===doc.id&&/哪一?页|定位/.test(q)){const k=doc.points.find(x=>q.includes(x.name)||selection.includes(x.name));if(k){dlg.close();return jump(doc.sources.findIndex(s=>s.id===k.source))}if(!selection&&ctx.source){dlg.close();return jump(at)}}

   const rows=messages(),key=channel,consented=check('ask-consent');
   if(rows.at(-1)?.pending)return;
   if(selection.length+q.length+1>2000)throw Error('选区和问题合计请控制在 1999 字以内。');
   const item={question:q,pending:consented?'正在等待 DeepSeek 回复…':'正在查找本地提示…'};
   rows.push(item);threads.set(key,rows.slice(-5));drawReply();
   const consentBox=$('ask-consent'),button=dlg.querySelector('[data-lux=send]');
   consentBox.checked=false;consentBox.disabled=true;
   try{
     const result=await get('assistant',{...ctx,question:[selection,q].filter(Boolean).join('\n'),consent:consented,low:!!ctx.low||/为什么|解析|推导/.test(q)});
     Object.assign(item,result);
   }catch(e){item.engine='请求失败';item.notice=e.message}
   finally{
     delete item.pending;consentBox.disabled=false;
     if(key===channel&&$('reply')){
       drawReply();
       if($('ask-text').value.trim()===q)$('ask-text').value='';
       if(item.engine==='DeepSeek')$('assistant-state').textContent='DeepSeek · 已收到回复';
     }
     button.textContent='获取本地提示';
   }
 }
 function openWrong(q=''){train(focus,'log');if(/高数|高等数学/.test(q))filters.subject='高等数学'}
 function weakest(){go('practice',async()=>{log=await get('review');let latest=new Map();for(let r of log)if(r.correct!==null){let k=r.mid+':'+r.kp;if(!latest.has(k))latest.set(k,[]);if(latest.get(k).length<5)latest.get(k).push(r)}const score=a=>a.filter(r=>r.correct).length/a.length;const bad=[...latest.values()].sort((a,b)=>score(a)-score(b))[0]?.[0];focus=bad?.mid||focus;tab='map';await center();weak()})}
 function week(){modal('一周复习草稿',field('week','确认后添加到本周任务',['浏览原文，圈出条件','整理定义与公式','基础练习 3 题','追溯错题依据','针对薄弱点重练','挑战练习 5 题','复盘光谱，总结易错点'].join('\n'),true)+bt('确认安排','schedule','',true))}
 async function plans(){if(!isSignedIn())return;const data=await get('tasks');let out=$('week-list');if(!out){out=document.createElement('section');out.id='week-list';out.className='prism';$('study-light').after(out)}out.innerHTML=data.length?panel('<h2>本周复习</h2>'+data.map(x=>`<p>${h(x.day)} · ${h(x.title)} ${x.done?'已完成':bt('完成','done',x.id)}</p>`).join('')):''}
 async function action(a,k){const old=log.find(x=>x.id===+k);switch(a){
 case 'refresh':return mount(k);case 'login':return ensureLogin();case 'close':return closeLens();case 'shelf':return mount(lib.id);
 case 'fav':{const d=docs.find(x=>x.id===k);await patch(d,{favorite:!d.favorite});d.favorite=!d.favorite;shelf();const el=all('[data-lux=fav]').find(b=>b.dataset.key===k);if(el&&d.favorite)el.classList.add('saved');return}
 case 'import':return add();case 'create':case 'upload':return create(a==='upload');case 'read':return read(k);
 case 'pane':$('reader').dataset.pane=k;return;case 'prev':return jump(at-1);case 'next':return jump(at+1);case 'locate':return jump(doc.sources.findIndex(x=>x.id===k));
 case 'organize':return organize();case 'edit':return edit(doc);case 'save':return save();case 'draft':{const d=doc,start=+val('from'),end=+val('to');if(!Number.isInteger(start)||start<1||!Number.isInteger(end)||end<start||end>d.sources.length)throw Error('请检查段落范围');const response=await get(readPath(d.id)+'/organize',{start,end,consent:check('lx-consent')});if(d===doc&&dlg.open&&$('range'))edit({...d,...response});return}
 case 'versions':return modal('查看历史版本',Array.from({length:doc.version},(_,i)=>bt('v'+(i+1),'version',i+1)).join(' ')+'<div id="old-version"></div>');case 'version':{const d=await get(readPath(doc.id)+'?v='+k);$('old-version').textContent=d.title+'\n'+d.summary+'\n'+d.practice;return}
 case 'publish':return publish();case 'clear':return clear();case 'legacy':return openView('page-tutor');case 'train':return train(k);case 'map':return train(k,'map');case 'tab':return train(focus,k);case 'focus':return train(focus,'new',k);
 case 'start':return start();case 'retry':case 'variant':return start(old,a==='variant');case 'submit':return submit();case 'supplement':return supplement(old);case 'cite':return read(old.mid,old.source);case 'backsource':return read(focus,k);
 case 'node':return node(k);case 'weak':return weak();case 'in':case 'out':return scale(a==='in'?1.2:1/1.2);case 'draw':case 'list':$('graph').hidden=a==='list';$('graph-list').hidden=a!=='list';return;
 case 'wrong':return openWrong();case 'weakest':return weakest();case 'ask':return ask();case 'why':return ask(old);case 'explain':$('ask-text').value='请给出完整解析，逐步说明依据：'+(messages().at(-1)?.question||'');$('ask-text').focus();return;case 'send':return send();case 'note':return add(reply);case 'answer-source':return read(ctx.materialId,k);case 'week':return week();case 'schedule':await get('tasks',{mid:focus,lines:val('week').split('\n')});dlg.close();return openView('page-workspace');case 'done':await get('tasks/'+k,{});return plans();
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
 document.addEventListener('click',async e=>{const b=e.target.closest('[data-lux]');if(!b||b.ariaBusy==='true')return;const a=b.dataset.lux;const wait=b.matches('button')&&['upload','draft','create','start','submit','supplement','send','save','variant','retry','grant','schedule','explain'].includes(a);const original=b.textContent;if(wait){b.disabled=true;b.ariaBusy='true';b.textContent=a==='draft'?'正在整理并核对引用…':a==='supplement'||(a==='submit'&&check('grade-consent'))?'正在批改…':'处理中…'}try{await action(a,b.dataset.key)}catch(err){fail(err)}finally{if(wait&&b.isConnected){b.disabled=false;b.ariaBusy='false';b.textContent=a==='send'?(check('ask-consent')?'发送给 DeepSeek':'获取本地提示'):original}}});
 return {mount,delivery,detail,polish:()=>run(polish),clear,plans:()=>run(plans)};
})();
