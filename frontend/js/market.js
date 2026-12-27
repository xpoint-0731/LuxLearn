/* ================= 首页 ================= */
var marketDelay, marketRequest=0, marketNotes=new Map();
function debouncedHome(){clearTimeout(marketDelay);marketDelay=setTimeout(renderHome,250);}
function renderHome({entering=false}={}){
  var kw=document.getElementById('kw').value.trim();
  var box=document.getElementById('note-list');
  var count=document.getElementById('market-count');
  var request=++marketRequest;
  var options=marketOptions;
  var hasCriteria=Boolean(document.getElementById("market-medium").value||kw||options.grade||options.track||options.subject||options.filter);
  prepareMarketHighlights(!hasCriteria&&options.sort==='hot');
  // 导航只播切页动效；停在市场页搜索、筛选时再播结果动效。
  box.classList.toggle('animate-results',!entering);
  box.setAttribute('aria-busy','true');
  if(!box.firstElementChild)box.innerHTML='<div class="market-empty">正在加载笔记…</div>';
  return api('/api/notes?'+new URLSearchParams({kw:kw,filter:options.filter||'all',sort:options.sort||'latest',subject:options.subject,grade:options.grade,track:options.track}))
  .then(function(d){
    if(request!==marketRequest)return;
    const medium=document.getElementById('market-medium').value;
    notesCache=(d.notes||[]).filter(n=>!medium||(n.medium||'digital')===medium);
    rememberMarketNoteOptions(notesCache);
    notesCache.forEach(function(n){marketNotes.set(n.id,n);});
    count.textContent=notesCache.length+' 份';
    if(!notesCache.length){
      box.innerHTML='<div class="market-empty">'+uiIcon('file')+'<strong>'+(hasCriteria?'没有找到笔记':'还没有人发布笔记')+'</strong><span>'+(hasCriteria?'换个关键词，或清除筛选条件。':'有想分享的笔记？点「发布笔记」。')+'</span></div>';
      return;
    }
    box.innerHTML=notesCache.map(function(n){
      var thumb=n.images&&n.images[0]?'<img alt="" loading="lazy" src="/up/'+encodeURIComponent(n.images[0])+'">':uiIcon('file')+'<span class="row-cover-subject">'+esc(n.subject||'笔记')+'</span>';
      var price=n.type==='sell'?'¥ '+esc(n.price):'可互换';
      return '<button type="button" class="market-row" data-note="'+encodeURIComponent(n.id)+'"><span class="row-cover">'+thumb+'</span><span class="row-data"><span class="row-kind">'+(n.medium==='paper'?'纸质':n.type==='sell'?'电子':'互换')+'</span><strong>'+esc(n.title)+(n.package?' · 学习包':'')+'</strong><span class="row-meta">'+[n.subject,n.grade,n.author].filter(Boolean).map(esc).join(' / ')+'</span></span><span class="row-price">'+price+(d.heat?.[n.id]!=null?'<small class="heat-line">'+uiIcon('flame')+' 热度 '+esc(d.heat[n.id])+'</small>':'')+'</span></button>';
    }).join('');
  }).catch(function(){
    if(request===marketRequest)box.innerHTML='<div class="market-empty"><strong>笔记加载失败</strong><button type="button" class="text-action" data-retry-market>重新加载 '+uiIcon('arrow')+'</button></div>';
  }).finally(function(){if(request===marketRequest)box.removeAttribute('aria-busy');});
}

let mobileMarketRequest=0;
function prepareMarketHighlights(isDefault){
  const extras=document.getElementById('mobile-market-extras');
  const ranking=document.getElementById('mobile-ranking');
  const fold=document.getElementById('rank-fold');
  const mobile=matchMedia('(max-width:780px)').matches;
  const host=document.querySelector(mobile?'.market-stream':'.market-aside');
  if(extras.parentElement!==host)host.insertBefore(extras,mobile?host.querySelector('.market-heading'):host.firstChild);
  fold.open=!mobile;
  const list=document.getElementById('mobile-ranking-list');
  const request=++mobileMarketRequest;
  const show=isDefault;
  extras.hidden=!show;
  if(!show)return;

  api('/api/hot-notes?limit=5').then(function(data){
    if(request!==mobileMarketRequest)return;
    const notes=data.notes||[];
    ranking.hidden=extras.hidden=notes.length<2;
    list.innerHTML=notes.slice(0,3).map(function(note,i){
      return '<li><button type="button" data-note="'+encodeURIComponent(note.id)+'"><span class="mobile-rank-number" aria-hidden="true">'+(i+1)+
        '</span><span class="mobile-rank-title">'+esc(note.title)+'</span><span class="mobile-rank-heat">'+
        '<svg class="icon" aria-hidden="true"><use href="/assets/icons.svg?v=328a9aa655#flame"/></svg>热度 <strong>'+
        esc(note.heat)+'</strong></span></button></li>';
    }).join('');
  }).catch(function(){
    if(request!==mobileMarketRequest)return;
    ranking.hidden=extras.hidden=true;list.replaceChildren();
  });
}

/* 手机和桌面共用筛选状态与表单。 */
const marketDefaults={medium:'',sort:'hot',track:'',grade:'',subject:'',filter:''};
let marketOptions={...marketDefaults};
const mobileFilterSheet=document.getElementById('mobile-filter-sheet');
const mobileFilterForm=document.getElementById('mobile-filter-form');
const mobileFilterTrigger=document.getElementById('mobile-filter-trigger');
const mobileActiveFilters=document.getElementById('mobile-active-filters');
const optionsFromSelect=id=>new Map([...document.getElementById(id).options].filter(o=>o.value).map(o=>[o.value,o.textContent]));
const marketFilterValues={
  medium:optionsFromSelect('market-medium'),
  sort:new Map([['hot','热门'],['latest','时间']]),
  track:optionsFromSelect('p-track'),
  grade:optionsFromSelect('p-grade'),
  filter:new Map([['sell','出售'],['swap','可互换']]),
  subject:optionsFromSelect('p-subject')
};
function rememberMarketNoteOptions(notes){
  for(const note of notes)for(const key of ['grade','subject']){
    const value=note[key];
    if(typeof value==='string'&&value.trim())marketFilterValues[key].set(value,value);
  }
}
function syncMobileFilterTags(){
  const tags=[];
  for(const key of ['sort','track','grade','subject','filter','medium']){
    const value=marketOptions[key];
    if(!value||(key==='medium'&&!matchMedia('(max-width:780px)').matches))continue;
    const title=marketFilterValues[key].get(value)||value;
    const tag=document.createElement('button');
    tag.type='button';tag.dataset.removeFilter=key;tag.className='mobile-filter-tag';
    tag.setAttribute('aria-label','取消'+title);
    const text=document.createElement('span');text.textContent=title;
    const close=document.createElement('span');close.textContent='×';close.setAttribute('aria-hidden','true');
    tag.append(text,close);tags.push(tag);
  }
  mobileActiveFilters.replaceChildren(...tags);
}
function updateMobileFilters(options){
  marketOptions=options;document.getElementById('market-medium').value=options.medium||'';
  clearTimeout(marketDelay);
  syncMobileFilterTags();
  renderHome();
}
function renderMobileFilterFields(values){
  for(const [key,options] of Object.entries(marketFilterValues)){
    const choices=key==='sort'?[['','不指定'],...options]:[['','不限'],...options];
    const elements=choices.map(([value,title])=>{
      const label=document.createElement('label');
      const input=document.createElement('input');input.type='radio';input.name=key;input.value=value;
      input.checked=values[key]===value;
      const text=document.createElement('span');text.textContent=title;
      label.append(input,text);return label;
    });
    document.getElementById('mobile-'+key+'-options').replaceChildren(...elements);
  }
}
syncMobileFilterTags();
document.getElementById('market-medium').onchange=e=>updateMobileFilters({...marketOptions,medium:e.target.value});
matchMedia('(max-width:780px)').addEventListener('change',syncMobileFilterTags);
mobileFilterTrigger.addEventListener('click',function(){
  renderMobileFilterFields(marketOptions);
  mobileFilterSheet.showModal();
});
document.getElementById('mobile-filter-close').addEventListener('click',()=>mobileFilterSheet.close());
document.getElementById('mobile-filter-reset').addEventListener('click',function(){
  renderMobileFilterFields({medium:'',sort:'',track:'',grade:'',subject:'',filter:''});
  this.focus();
});
mobileFilterSheet.addEventListener('click',function(e){if(e.target===mobileFilterSheet)mobileFilterSheet.close();});
mobileFilterForm.addEventListener('submit',function(e){
  e.preventDefault();
  const values=Object.fromEntries(new FormData(mobileFilterForm));
  mobileFilterSheet.close();
  mobileActiveFilters.scrollLeft=0;
  updateMobileFilters(values);
});
document.getElementById('mobile-market-all').addEventListener('click',function(){
  document.getElementById('kw').value='';document.getElementById('market-medium').value='';
  mobileActiveFilters.scrollLeft=0;
  updateMobileFilters({...marketDefaults});
});
mobileActiveFilters.addEventListener('click',function(e){
  const tag=e.target.closest('[data-remove-filter]');if(!tag)return;
  const keyboard=e.detail===0;
  const next=tag.nextElementSibling?.dataset.removeFilter||tag.previousElementSibling?.dataset.removeFilter;
  updateMobileFilters({...marketOptions,[tag.dataset.removeFilter]:''});
  if(keyboard)(mobileActiveFilters.querySelector(`[data-remove-filter="${next}"]`)||mobileFilterTrigger).focus();
});
document.querySelector('[data-market-hot]').addEventListener('click',function(){
  const heading=document.querySelector('#page-home .market-heading h2');
  heading.focus({preventScroll:true});
  heading.scrollIntoView({block:'start',behavior:reducedMotion.matches?'instant':'smooth'});
});

/* ================= 发布 ================= */
function setType(t){
  if(t==='swap'&&document.getElementById('p-medium').value==='paper')return toast('纸质单件目前仅支持出售');
  curType=t;
  var sell=t==='sell';
  var sellBtn=document.getElementById('t-sell'),swapBtn=document.getElementById('t-swap');
  sellBtn.classList.toggle('on',sell);swapBtn.classList.toggle('on',!sell);
  sellBtn.setAttribute('aria-pressed',String(sell));swapBtn.setAttribute('aria-pressed',String(!sell));
  sellBtn.parentElement.dataset.type=t;
  var price=document.getElementById('price-box');
  price.classList.toggle('is-collapsed',!sell);price.inert=!sell;
}
function updateFee(){
  var p=parseFloat(document.getElementById('p-price').value)||0;
  document.getElementById('fee-tip').textContent=
    '模拟到账：'+(Math.round(p*(1-FEE_RATE)*100)/100)+' 元（已扣 4% 手续费）';
}
var pImages=[];
function uploadImg(el){
  if(!requireAccount()){el.value='';return;}
  var file=el.files[0];el.value='';
  if(!file)return;
  if(pImages.length>=3)return toast('最多添加3张图片');
  if(file.size>5*1024*1024)return toast('图片不能超过5MB');
  var fd=new FormData();fd.append('f',file);
  toast('图片上传中…');
  fetch('/api/upload?uid='+getUid(),{method:'POST',body:fd})
  .then(function(r){return r.json();}).then(function(d){
    if(d.error)throw new Error(d.error);
    pImages.push(d.name);renderImgs();toast('图片已添加');
  }).catch(function(e){toast('上传失败：'+e.message);});
}
function renderImgs(){
  document.getElementById('img-row').innerHTML=pImages.map(function(n,i){
    return '<div style="position:relative">'+
      '<img src="/up/'+n+'" style="width:72px;height:72px;object-fit:cover;border-radius:10px">'+
      '<span onclick="pImages.splice('+i+',1);renderImgs()" style="position:absolute;top:-6px;right:-6px;background:rgba(0,0,0,.6);color:#fff;border-radius:50%;width:18px;height:18px;font-size:11px;text-align:center;line-height:18px;cursor:pointer">✕</span></div>';
  }).join('');
}
function submitNote(){
  if(!requireAccount())return;
  var title=document.getElementById('p-title').value.trim();
  var content=document.getElementById('p-content').value.trim();
  var price=parseFloat(document.getElementById('p-price').value);
  if(!title)return toast('请填写标题');
  if(!content)return toast('请填写简介');
  if(curType==='sell'&&(!price||price<=0))return toast('请填写正确价格');
  const delivery=Lux.delivery();if(!delivery)return;
  if(document.getElementById('p-medium').value==='paper'&&(delivery.materialId||document.getElementById('p-practice').value.trim()))return toast('纸质单件请取消学习包并清空练习素材');
  var btn=document.getElementById('btn-pub');
  btn.disabled=true;btn.textContent='发布中…';
  api('/api/notes',{method:'POST',body:JSON.stringify({
    ...delivery,medium:document.getElementById('p-medium').value,reviewConsent:document.getElementById('review-consent').checked,uid:getUid(),nickName:getNick(),title:title,content:content,
    practiceText:document.getElementById('p-practice').value.trim(),
    subject:document.getElementById('p-subject').value,
    grade:document.getElementById('p-grade').value,
    track:document.getElementById('p-track').value,
    type:curType,price:curType==='sell'?price:0,images:pImages
  })}).then(function(r){
    document.getElementById('review-consent').checked=false;document.getElementById('p-medium').value='digital';
    Lux.clear();document.getElementById('p-title').value='';
    document.getElementById('p-content').value='';
    document.getElementById('p-practice').value='';
    document.getElementById('p-price').value='';
    document.getElementById('p-track').value='';
    pImages=[];renderImgs();
    toast(r.note.reviewState==='pending'?'已提交人工复核，暂未公开':'笔记已发布');
    setTimeout(function(){showPage('page-home');},700);
  }).catch(function(e){toast(e.message);})
  .finally(function(){btn.disabled=false;btn.textContent='确认发布';});
}

/* ================= 详情 ================= */
function goDetail(id){
  curNoteId=id;
  var note=marketNotes.get(id)||notesCache.find(function(n){return n.id===id;});
  if(!note){
    return api('/api/notes').then(function(d){
      (d.notes||[]).forEach(function(n){marketNotes.set(n.id,n);});
      if(marketNotes.has(id))return goDetail(id);
      showPage('page-home');toast('笔记不存在或已下架');
    }).catch(function(){toast('暂时无法打开笔记');});
  }
  api('/api/notes/'+encodeURIComponent(id)+'/view',{method:'POST'}).catch(function(){});
  note.views=(note.views||0)+1;

  var isOwner=note.authorUid===getUid();
  var owned=meCache&&meCache.owned.indexOf(id)!==-1;
  var html='';
  if(note.images&&note.images.length){
    html+='<div class="d-imgs">'+note.images.map(function(img){
      const src='/up/'+encodeURIComponent(img);
      return '<a href="'+src+'" target="_blank" rel="noopener noreferrer"><img alt="笔记预览" src="'+src+'"></a>';
    }).join('')+'</div>';
  }else{
    html+='<div class="d-banner">'+
      '<div style="font-size:22px;font-weight:700">'+esc(note.subject)+'笔记</div>'+
      '<div style="font-size:12px;opacity:.7;margin-top:4px">'+esc(note.grade)+'适用</div></div>';
  }
  html+='<div class="card note-overview">'+
    '<div><span class="tag tag-gray">'+(note.medium==='paper'?'纸质':'电子')+'</span><span class="tag '+(note.type==='sell'?'tag-sell':'tag-swap')+'">'+(note.type==='sell'?'出售':'互换')+'</span>'+
    '<span class="tag tag-gray">'+esc(note.subject)+'·'+esc(note.grade)+'</span></div>'+
    '<div class="ntitle" style="font-size:18px;margin-top:8px">'+esc(note.title)+'</div>'+
    '<div class="nmeta" style="margin-top:8px">'+note.time+' · '+note.views+'人看过'+(note.type==='sell'?' · 已售'+note.sold+'份':'')+'</div>'+
    '<div class="detail-content">'+esc(note.content.replace(/^模拟学习包｜/,''))+'</div>'+
    (tradeWarning(note.content)?'<p class="trade-warning">'+esc(tradeWarning(note.content))+'</p>':'')+
    (note.medium==='paper'?'<p>纸质单件 · 预订保留 15 分钟。模拟成交后自动下架，在订单中联系对方线下交付。</p>':note.package||note.hasPractice==null?'':'<p class="muted">'+(note.hasPractice?'含练习素材，获取后可做题。':'未附练习素材，仅供阅读。')+'</p>')+'</div>';
  html+='<div class="card author-card">'+
    '<div class="avatar2">'+uiIcon('user')+'</div>'+
    '<div style="flex:1"><div style="font-weight:600">'+esc(note.author)+'</div>'+
    '<div class="muted">笔记分享者</div></div>'+
    (isOwner?'':'<button type="button" class="text-action" data-detail="report">举报</button>')+'</div>';
  if(isOwner)html+='<div class="card note-status">这是你发布的笔记'+
    '<div style="margin-top:8px"><span style="color:var(--red);font-weight:500;font-size:13px" onclick="delNote()">删除这条笔记</span></div></div>';
  else if(owned){
    var hasTx=false;
    if(meCache&&meCache.transactions){for(var k=0;k<meCache.transactions.length;k++){if(meCache.transactions[k].noteId===id){hasTx=true;break;}}}
    var myPlan=null;
    if(meCache&&meCache.plans){for(var k2=0;k2<meCache.plans.length;k2++){if(meCache.plans[k2].noteId===id){myPlan=meCache.plans[k2];break;}}}
    var planHtml='';
    if(myPlan){
      planHtml=myPlan.status==='done'
        ?'<div style="margin-top:8px;font-size:13px">学习计划已完成，学有所成！</div>'
        :(myPlan.overdue
          ?'<div style="margin-top:8px;font-size:13px;color:var(--red);font-weight:600">AI 督学：该计划已逾期 '+(-myPlan.daysLeft)+' 天，快去打卡！</div>'
          :'<div style="margin-top:8px;font-size:13px">学习计划进行中：'+myPlan.passedCount+'/'+(myPlan.goal||3)+'，剩 '+myPlan.daysLeft+' 天</div>')+
        '<div style="margin-top:6px;color:var(--brand-d);font-weight:500;font-size:13px" data-detail="viewPlan">查看计划 / 去打卡 ›</div>';
    }else{
      planHtml='<div style="margin-top:8px;color:var(--brand-d);font-weight:600;font-size:13px" data-detail="makePlan">制定 7 天学习计划</div>';
    }
    html+='<div class="card note-status">你已获取这份笔记'+
      (hasTx?'<div style="margin-top:8px;color:var(--brand-d);font-weight:500;font-size:13px" data-detail="viewNoteTx">查看交易</div>':'')+
      planHtml+'</div>';
  }
  const box=document.getElementById('detail-box');box.innerHTML=html;
  box.onclick=e=>{
    const action=e.target.closest('[data-detail]')?.dataset.detail;
    if(action==='report')openReport('note',note.id,note.title);
    if(action==='viewPlan'&&myPlan)viewPlan(myPlan.id);
    if(action==='makePlan')makePlan(id);
    if(action==='viewNoteTx')viewNoteTx(id);
  };
  Lux.detail(note);
  for(const img of document.querySelectorAll('#detail-box .d-imgs img'))checkTradeImage(img);

  var bar=document.getElementById('actbar');
  if(isOwner||owned){bar.style.display='none';}
  else{
    bar.style.display='flex';
    if(note.type==='sell'){
      bar.innerHTML='<div><span class="price" style="font-size:22px"><small>¥</small>'+note.price+'</span>'+
        '<div class="muted">模拟支付 · 抽成4%</div></div>'+
        '<div><button class="bbtn ghost" onclick="contactAuthor()">联系作者</button>'+
        '<button class="bbtn" onclick="buy()">模拟购买</button></div>';
    }else{
      bar.innerHTML='<div><span style="font-size:15px;font-weight:600;color:var(--brand-d)">笔记互换</span>'+
        '<div class="muted">发一份自己的笔记申请互换</div></div>'+
        '<div><button class="bbtn ghost" onclick="contactAuthor()">联系作者</button>'+
        '<button class="bbtn" onclick="startSwap()">发起互换</button></div>';
    }
  }
  showPage('page-detail');
}

/* ================= 购买 ================= */
function delNote(){
  showDialog('删除笔记','删除后不可恢复，确定要删除这条笔记吗？',
    [{t:'取消',c:'d-cancel'},{t:'删除',c:'d-ok',fn:function(){
      api('/api/notes/'+curNoteId+'/delete',{method:'POST',body:JSON.stringify({uid:getUid()})})
      .then(function(){closeDialog();toast('已删除');showPage('page-home');})
      .catch(function(e){closeDialog();toast(e.message);});
    }}]);
}
function buy(){
  if(!requireAccount())return;
  var note=marketNotes.get(curNoteId)||notesCache.find(function(n){return n.id===curNoteId;});
  if(!note)return;
  api('/api/notes/'+note.id+'/buy',{method:'POST',
    body:JSON.stringify({uid:getUid(),nickName:getNick()})})
  .then(function(r){
    var fee=r.fee,income=r.income;
    showDialog('确认支付（模拟）',
      '订单已生成，请确认支付：\n\n商品：'+note.title+'\n订单金额：¥'+r.amount+
      '\n平台手续费（4%）：¥'+fee+'\n卖家实收：¥'+income+
      '\n\n演示版不产生真实扣款，但订单、结算、交付将完整记录在云端，可在「我的-交易记录」查看',
      [{t:'取消订单',c:'d-cancel',fn:function(){cancelTx(r.tid);}},
       {t:'确认支付',c:'d-ok',fn:function(){payTx(r.tid,note.id);}}]);
  }).catch(function(e){toast(e.message);});
}
function payTx(tid,noteId){
  api('/api/transactions/'+tid+'/pay',{method:'POST',
    body:JSON.stringify({uid:getUid(),nickName:getNick()})})
  .then(function(){
    closeDialog();toast('模拟购买已完成');
    refreshMeThen(function(){if(txFind(tid)?.medium==='paper'||marketNotes.get(noteId)?.hasPractice===false)openTx(tid);else Lux.delivered(noteId);});
  }).catch(function(e){closeDialog();toast(e.message);});
}
function cancelTx(tid){
  api('/api/transactions/'+tid+'/cancel',{method:'POST',
    body:JSON.stringify({uid:getUid(),nickName:getNick()})})
  .then(function(){
    closeDialog();toast('订单已取消');renderMe();
  }).catch(function(e){closeDialog();toast(e.message);});
}
/* ================= 交易记录 ================= */
function txRoleTag(t){
  var m={buyer:'我买的',seller:'我卖的',initiator:'我发起',receiver:'我收到'};
  return '<span class="tag-role">'+(m[t.role]||'')+'</span>';
}
function txStatusTag(t){
  var m={pending:['tag-warn','待支付'],completed:['tag-ok','已完成'],cancelled:['tag-gray','已取消']};
  var x=m[t.status]||['tag-gray',t.status];
  return '<span class="'+x[0]+'">'+x[1]+'</span>';
}
function txItem(t){
  var title=t.type==='buy'?esc(t.noteTitle):('用「'+esc(t.noteTitle)+'」换「'+esc(t.otherTitle)+'」');
  var amt=t.type==='buy'
    ?'<span class="tx-amt">¥'+t.amount+'</span>'
    :'<span class="tx-amt free">以物换物</span>';
  return '<div class="tx-item" onclick="openTx(\''+t.id+'\')">'+
    '<div class="tx-top"><span class="tx-title">'+title+'</span>'+amt+'</div>'+
    '<div class="tx-sub">'+txRoleTag(t)+'<span>与 '+esc(t.peer)+'</span>'+
      txStatusTag(t)+'<span>'+t.createTime+'</span></div></div>';
}
function txFind(tid){
  if(!meCache||!meCache.transactions)return null;
  for(var i=0;i<meCache.transactions.length;i++)if(meCache.transactions[i].id===tid)return meCache.transactions[i];
  return null;
}
function viewNoteTx(noteId){
  if(!meCache||!meCache.transactions)return;
  for(var i=0;i<meCache.transactions.length;i++){
    if(meCache.transactions[i].noteId===noteId){openTx(meCache.transactions[i].id);return;}
  }
  toast('未找到该笔记的交易记录');
}

function openTx(tid){
  var t=txFind(tid);if(!t)return;
  var summary=t.type==='buy'
    ? '购买「'+t.noteTitle+'」'+(t.status==='completed'?'已完成并交付':'待支付确认')
    : '与 '+t.peer+' 的笔记互换'+(t.status==='completed'?'已完成':'');
  var detail='';
  detail+='<div class="kv"><span class="k">交易编号</span><span class="v">'+esc(t.id)+'</span></div>';
  detail+='<div class="kv"><span class="k">类型</span><span class="v">'+(t.type==='buy'?'购买':'互换')+' '+txRoleTag(t)+'</span></div>';
  if(t.type==='buy'){
    detail+='<div class="kv"><span class="k">商品</span><span class="v">'+esc(t.noteTitle)+'</span></div>';
    detail+='<div class="kv"><span class="k">订单金额</span><span class="v">¥'+t.amount+'</span></div>';
    detail+='<div class="kv"><span class="k">平台手续费(4%)</span><span class="v">¥'+t.fee+'</span></div>';
    detail+='<div class="kv"><span class="k">'+(t.role==='buyer'?'卖家实收':'你实收')+'</span><span class="v">¥'+t.income+'</span></div>';
  }else{
    detail+='<div class="kv"><span class="k">你方笔记</span><span class="v">'+esc(t.noteTitle)+'</span></div>';
    detail+='<div class="kv"><span class="k">对方笔记</span><span class="v">'+esc(t.otherTitle)+'</span></div>';
    detail+='<div class="kv"><span class="k">交易性质</span><span class="v">以物换物 · 无金额</span></div>';
  }
  detail+='<div class="kv"><span class="k">对方</span><span class="v">'+esc(t.peer)+'</span></div>';
  detail+='<div class="kv"><span class="k">当前状态</span><span class="v">'+txStatusTag(t)+'</span></div>';
  // 流程时间线：下单 → 支付/完成（取消则显示取消节点）
  var step2Name=t.type==='buy'?'支付完成':'互换完成';
  var step2Time=t.status==='completed'?t.doneTime:'—';
  var s2dot=t.status==='completed'?'on':'off';
  var s2cls=t.status==='completed'?'':'pending';
  var html='<div class="tl">'+
    '<div class="tl-step"><div class="tl-dot on"></div><div class="tl-body">'+
      '<div class="tl-name">下单成功</div><div class="tl-time">'+t.createTime+'</div></div></div>'+
    (t.status==='cancelled'
      ? '<div class="tl-step"><div class="tl-dot off"></div><div class="tl-body">'+
        '<div class="tl-name pending">订单已取消</div><div class="tl-time">'+t.doneTime+'</div></div></div>'
      : '<div class="tl-step"><div class="tl-dot '+s2dot+'"></div><div class="tl-body">'+
        '<div class="tl-name '+s2cls+'">'+step2Name+'</div><div class="tl-time">'+step2Time+'</div></div></div>')+
    '</div>';
  var ops=[{t:'关闭',c:'d-cancel'}];
  if(t.status==='pending'&&t.role==='buyer'){
    ops=[{t:'取消订单',c:'d-cancel',fn:function(){cancelTx(t.id);}},
         {t:'去支付',c:'d-ok',fn:function(){payTx(t.id,t.noteId);}}];
  }
  if(t.medium==='paper'&&t.status==='completed'){
    ops.push({t:t.role==='buyer'?'联系卖家':'联系买家',c:'d-ok',fn:()=>{closeDialog();openP2P(t.role==='buyer'?t.bUid:t.aUid,t.peer,t.noteId)}});
  }else if(t.status==='completed'){
    const nid=t.type==='buy'||t.role==='receiver'?t.noteId:t.otherNoteId;
    ops.push({t:'查看学习资料',c:'d-ok',fn:()=>{closeDialog();nid?Lux.delivered(nid):openView('page-library')}});
  }
  showDialog('交易详情',summary,ops,detail);
}

async function checkTradeImage(img){
  const mark=document.createElement('small');mark.className='trade-warning';img.after(mark);
  mark.textContent='图片未经核验，遇到收款码请勿扫码付款。';
  if(!window.BarcodeDetector)return;
  try{
    await img.decode();
    const rows=await new BarcodeDetector({formats:['qr_code']}).detect(img);
    if(!rows.length){mark.remove();return}
    const warnings=rows.map(row=>tradeWarning(row.rawValue)||'二维码目标未核实，请勿扫码付款。');
    mark.textContent=warnings.join(' ');
  }catch{/* Unsupported decoders retain the warning. */}
}
