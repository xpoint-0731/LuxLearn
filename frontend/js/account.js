/* ================= 互换 ================= */
function startSwap(){
  var note=null;
  for(var i=0;i<notesCache.length;i++)if(notesCache[i].id===curNoteId){note=notesCache[i];break;}
  api('/api/notes?filter=mine&uid='+getUid()).then(function(d){
    var mine=d.notes.filter(function(n){return n.id!==note.id&&n.medium!=='paper';});
    if(!mine.length){
      showDialog('没有可交换的笔记','互换需要用你自己发布的笔记来换，先去发布一条吧',
        [{t:'取消',c:'d-cancel'},{t:'去发布',c:'d-ok',fn:function(){closeDialog();showPage('page-publish');}}]);
      return;
    }
    showDialog('选择你用来交换的笔记','',[{t:'取消',c:'d-cancel'}],
      mine.map(function(n){return '<button onclick="doSwap(\''+n.id+'\')">'+esc(n.title)+'</button>';}).join(''),true);
  });
}
function doSwap(myId){
  api('/api/swap',{method:'POST',body:JSON.stringify({
    uid:getUid(),nickName:getNick(),fromNote:myId,toNote:curNoteId})})
  .then(function(){
    closeDialog();
    showDialog('互换请求已发出','等待对方确认。对方在「我的-互换请求」里就能看到你的请求。',
      [{t:'知道了',c:'d-ok',fn:closeDialog}]);
  }).catch(function(e){closeDialog();toast(e.message);});
}

/* ================= 我的 ================= */
function refreshMeThen(cb){
  api('/api/me/'+getUid()+'?nick='+encodeURIComponent(getNick())).then(function(d){
    meCache=d;FEE_RATE=d.feeRate||0.04;
    if(d.nickName&&d.nickName!==getNick())setNick(d.nickName);
    if(cb)cb();
  }).catch(function(e){toast(e.message);});
}
function renderMe(){
  refreshMeThen(function(){
    var d=meCache;
    if(d.admin){
      document.getElementById('admin-entry').style.display='block';
      renderAdmin();
    }else{
      document.getElementById('admin-entry').style.display='none';
    }
    document.getElementById('me-nick').textContent=d.nickName;
    document.getElementById('me-id').textContent=(getUid().indexOf('p')===0)?'已登录账号':getUid();
    document.getElementById('me-points').textContent=d.points;
    document.getElementById('me-balance').textContent=d.balance;
    updateAccountLabel();
    document.getElementById('swap-count').textContent=d.swaps.length;
    document.getElementById('swap-list').innerHTML=d.swaps.length?d.swaps.map(function(s){
      var incoming=s.toUid===getUid();
      var line=incoming
        ?'收到 · '+esc(s.fromNick)+' 用「'+esc(s.fromTitle)+'」换我的「'+esc(s.toTitle)+'」'
        :'发出 · 我用「'+esc(s.fromTitle)+'」换「'+esc(s.toTitle)+'」';
      var st=s.status==='pending'?'<span class="tag tag-swap">'+(incoming?'待我处理':'待对方确认')+'</span>':
        (s.status==='done'?'<span class="tag tag-swap">已完成</span>':'<span class="tag tag-gray">已拒绝</span>');
      var ops=(s.status==='pending'&&incoming)
        ?'<span class="op ok" onclick="acceptSwap(\''+s.id+'\')">同意互换</span>'+
         '<span class="op no" onclick="rejectSwap(\''+s.id+'\')">拒绝</span>':'';
      return '<div class="swap-item"><div class="swap-line">'+line+'</div>'+
        '<div class="muted">'+s.time+'</div><div class="swap-ops">'+st+ops+'</div></div>';
    }).join(''):'<div class="muted">暂无互换请求</div>';

    document.getElementById('wd-list').innerHTML=d.withdraws.length?d.withdraws.map(function(w){
      return '<div class="row"><span>提现 ¥'+w.amount+'</span><span class="rt">'+w.time+'</span></div>';
    }).join(''):'<div class="muted">暂无提现记录</div>';

    document.getElementById('tx-count').textContent=d.transactions.length;
    document.getElementById('stat-tx').textContent=d.transactions.length;
    document.getElementById('tx-list').innerHTML=d.transactions.length?d.transactions.map(txItem).join(''):'<div class="muted">还没有交易记录</div>';

    var actPlans=d.plans.filter(function(p){return p.status==='active';});
    document.getElementById('plan-count').textContent=actPlans.length;
    document.getElementById('plan-list').innerHTML=d.plans.length?d.plans.map(planItem).join(''):'<button type="button" class="text-action" onclick="planGuide()">制定学习计划</button>';

    api('/api/notes?uid='+getUid()).then(function(nd){
      var mine=nd.notes.filter(function(n){return n.authorUid===getUid();});
      var owned=nd.notes.filter(function(n){return d.owned.indexOf(n.id)!==-1;});
      document.getElementById('mine-count').textContent=mine.length;
      document.getElementById('owned-count').textContent=owned.length;
      document.getElementById('stat-mine').textContent=mine.length;
      document.getElementById('stat-owned').textContent=owned.length;
      document.getElementById('mine-list').innerHTML=mine.length?mine.map(function(n){
        return (n.hasPractice?'<button class="lx-btn study-entry" data-lux="delivery" data-key="'+esc(n.id)+'">去练习</button>':'')+'<div class="row" onclick="goDetail(\''+n.id+'\')"><span>'+esc(n.title)+'</span>'+
          '<span class="rt">'+(n.type==='sell'?'¥'+n.price+' · 已售'+n.sold:'互换')+' ›</span></div>';
      }).join(''):'<div class="muted">还没有发布过笔记</div>';
      document.getElementById('owned-list').innerHTML=owned.length?owned.map(function(n){
        return (n.hasPractice?'<button class="lx-btn study-entry" data-lux="delivery" data-key="'+esc(n.id)+'">去练习</button>':'')+'<div class="row" onclick="goDetail(\''+n.id+'\')"><span>'+esc(n.title)+'</span><span class="rt">查看 ›</span></div>';
      }).join(''):'<div class="muted">购买或互换到的笔记会出现在这里</div>';
    });
  });
}
function withdraw(){
  if(!meCache||meCache.balance<=0)return toast('没有可提现余额');
  showDialog('确认提现','将 ¥'+meCache.balance+' 提现到微信零钱（模拟操作）',
    [{t:'取消',c:'d-cancel'},{t:'确认',c:'d-ok',fn:function(){
      api('/api/me/'+getUid()+'/withdraw',{method:'POST'})
      .then(function(r){closeDialog();toast('提现已受理 ¥'+r.amount);renderMe();})
      .catch(function(e){closeDialog();toast(e.message);});
    }}]);
}
function acceptSwap(id){
  api('/api/swap/'+id+'/accept',{method:'POST',body:JSON.stringify({uid:getUid()})})
  .then(function(){const swap=meCache?.swaps.find(x=>x.id===id);toast('互换成功');refreshMeThen(()=>swap?Lux.delivered(swap.fromNote):renderMe());}).catch(function(e){toast(e.message);});
}
function rejectSwap(id){
  api('/api/swap/'+id+'/reject',{method:'POST',body:JSON.stringify({uid:getUid()})})
  .then(function(){renderMe();}).catch(function(e){toast(e.message);});
}
function changeNick(){
  showDialog('修改昵称','新昵称会同步更新到你已发布的所有笔记上',
    [{t:'取消',c:'d-cancel'},{t:'保存',c:'d-ok',fn:function(){
      var v=document.getElementById('nick-in').value.trim();
      if(!v){toast('请输入昵称');return;}
      api('/api/me/'+getUid()+'/nick',{method:'POST',body:JSON.stringify({nickName:v})})
      .then(function(){setNick(v);closeDialog();toast('已改名');renderMe();})
      .catch(function(e){toast(e.message);});
    }}],
    '<input class="nick-input" id="nick-in" maxlength="12" placeholder="输入新昵称" value="'+esc(getNick())+'">');
}
function switchIdentity(){
  showDialog('退出登录','退出后可以用你的昵称+密码随时重新登录，你的笔记、余额、计划都会保留在账号里。\n\n如果只是想换个昵称，用「修改昵称」更方便。',
    [{t:'取消',c:'d-cancel'},{t:'退出登录',c:'d-ok',fn:function(){
      api('/api/auth/logout',{method:'POST'}).then(()=>{localStorage.removeItem(UID_KEY);localStorage.removeItem(NICK_KEY);location.replace(location.pathname+'#market');location.reload();}).catch(e=>toast(e.message));
    }}]);
}

/* ================= 弹窗与提示 ================= */
function showDialog(title,content,ops,extraHtml,isSheet){
  document.getElementById('d-title').textContent=title;
  document.getElementById('d-content').textContent=content;
  document.getElementById('d-extra').innerHTML=isSheet?'<div class="sheet-list">'+extraHtml+'</div>':(extraHtml||'');
  var box=document.getElementById('d-ops');box.innerHTML='';
  ops.forEach(function(o){
    var b=document.createElement('button');
    b.textContent=o.t;b.className=o.c;b.onclick=o.fn||closeDialog;
    box.appendChild(b);
  });
  setOverlay('mask',true);
  if(box.firstElementChild)box.firstElementChild.focus();
}
function closeDialog(){setOverlay('mask',false);}
var toastTimer;
function toast(t){
  var el=document.getElementById('toast');
  clearTimeout(toastTimer);
  el.textContent=t;el.classList.add('on');
  toastTimer=setTimeout(function(){el.classList.remove('on');},1850);
}
