/* 学习小组使用现有成员、笔记和打卡接口。 */
var groupsRequest=0;
function groupPath(id,action){return '/api/groups/'+encodeURIComponent(id)+'/'+action;}
async function loadGroups(){
  var request=++groupsRequest, button=document.getElementById('group-refresh');
  var list=document.getElementById('group-list'), status=document.getElementById('group-status');
  var expanded=new Set(Array.from(list.querySelectorAll('details[open]'),function(node){return node.dataset.groupId;}));
  button.disabled=true;
  if(!list.childElementCount)status.textContent='正在加载小组…';
  try{
    var data=await api('/api/groups?uid='+encodeURIComponent(getUid()));
    if(request!==groupsRequest)return;
    list.replaceChildren(...data.groups.map(function(group){return groupCard(group,expanded.has(group.id));}));
    status.textContent=data.groups.length?'':'还没有小组。可以先创建一个。';
  }catch(e){if(request===groupsRequest)status.textContent='小组没有加载出来，可以刷新列表再试。';}
  finally{if(request===groupsRequest)button.disabled=false;}
}
function groupCard(group, expanded){
  var entry=learningElement('article',null,'group-entry');
  var meta=[group.subject,group.memberCount+' 人',group.joined?'已加入':''].filter(Boolean).join(' · ');
  entry.append(learningElement('h3',group.name),learningElement('p',meta,'group-meta'));
  if(group.desc)entry.append(learningElement('p',group.desc,'group-desc'));
  var actions=learningElement('div',null,'learning-actions');
  if(group.joined){
    var checkin=learningButton(group.checkedToday?'今天已打卡':'提交打卡',function(){groupCheckin(group.id);},'solid-button');
    checkin.disabled=group.checkedToday;
    actions.append(checkin,learningButton('组内笔记',function(){groupNotes(group.id,group.name);}),learningButton('退出',function(){groupLeave(group.id);}));
  }else actions.append(learningButton('加入小组',function(e){groupJoin(group.id,e.currentTarget);},'solid-button'));
  entry.append(actions);
  if(group.board?.length){
    var board=learningElement('details',null,'group-board');board.open=expanded;board.dataset.groupId=group.id;
    var ranks=learningElement('ol');
    group.board.forEach(function(member){
      var rank=learningElement('li'), row=learningElement('div');
      row.append(learningElement('span',member.nick+(member.uid===getUid()?'（我）':'')),learningElement('span',member.days+' 天'));rank.append(row);ranks.append(rank);
    });
    board.append(learningElement('summary','累计打卡'),ranks);entry.append(board);
  }
  return entry;
}
async function groupJoin(id,button){
  button.disabled=true;
  try{
    await studyPost(groupPath(id,'join'),{uid:getUid(),nickName:getNick()});
    toast('已加入小组');loadGroups();
  }catch(e){toast(e.message);}
  finally{button.disabled=false;}
}
function groupLeave(id){
  showDialog('退出小组','退出后，已有的打卡记录仍会保留。',[
    {t:'取消',c:'d-cancel'},{t:'退出小组',c:'d-ok',fn:async function(e){
      var button=e.currentTarget;button.disabled=true;
      try{await studyPost(groupPath(id,'leave'),{uid:getUid()});closeDialog();toast('已退出小组');loadGroups();}
      catch(err){toast(err.message);button.disabled=false;}
    }}
  ]);
}
function groupCheckin(id,draft){
  showDialog('小组打卡','写下今天复习的内容，至少 10 个字。',[
    {t:'取消',c:'d-cancel'},{t:'提交打卡',c:'d-ok',fn:function(){submitGroupCheckin(id);}}
  ],'<div class="group-fields"><label for="gc-text">学习记录<textarea id="gc-text" class="input" placeholder="可以写一个知识点或一道例题。"></textarea></label></div>');
  document.getElementById('gc-text').value=draft||'';
}
async function submitGroupCheckin(id){
  var text=document.getElementById('gc-text').value.trim();
  if(text.length<10){toast('学习记录至少写 10 个字');return;}
  setCheckinBusy();
  try{
    var verdict=await reviewStudyCheckin(text,'小组打卡。',true);
    if(!verdict.passed){
      showDialog('打卡未通过',verdict.comment||'再补充今天复习的具体内容。',[
        {t:'关闭',c:'d-cancel'},{t:'修改记录',c:'d-ok',fn:function(){groupCheckin(id,text);}}
      ]);return;
    }
    var data=await studyPost(groupPath(id,'checkin'),{uid:getUid(),nickName:getNick(),text:text,passed:true});
    showDialog(data.again?'今天已打卡':'打卡已记录',data.again?'同一天只记录一次。':'本次获得 5 积分。',[{t:'关闭',c:'d-ok'}]);
    refreshMeThen();loadGroups();
  }catch(e){
    showDialog('打卡未提交',e.message,[{t:'关闭',c:'d-cancel'},{t:'返回记录',c:'d-ok',fn:function(){groupCheckin(id,text);}}]);
  }
}
async function groupNotes(id,name){
  try{
    var data=await api(groupPath(id,'notes'));
    showDialog('组内笔记 · '+name,data.notes.length?'':'组员发布的笔记会出现在这里。',[{t:'关闭',c:'d-cancel'}]);
    document.getElementById('d-extra').replaceChildren(...data.notes.map(function(note){
      return learningButton(note.title,function(){closeDialog();goDetail(note.id);},'btn ghost group-note-button');
    }));
  }catch(e){toast(e.message);}
}
function openCreateGroup(){
  showDialog('创建小组','',[{t:'取消',c:'d-cancel'},{t:'创建小组',c:'d-ok',fn:async function(e){
    var name=document.getElementById('cg-name').value.trim();
    if(!name){toast('填写小组名称');document.getElementById('cg-name').focus();return;}
    var payload={reviewConsent:document.getElementById('cg-review').checked,uid:getUid(),nickName:getNick(),name:name,desc:document.getElementById('cg-desc').value.trim(),subject:document.getElementById('cg-subj').value};
    var button=e.currentTarget;button.disabled=true;button.textContent='正在创建…';
    try{
      const result=await studyPost('/api/groups',payload);
      closeDialog();toast(result.group.reviewState==='pending'?'小组待人工复核，暂未公开':'小组已创建，获得 10 积分');loadGroups();
    }catch(err){button.disabled=false;button.textContent='创建小组';toast(err.message);}
  }}],'<div class="group-fields">'+
    '<label for="cg-name">小组名称<input id="cg-name" class="input" placeholder="例如：线性代数期末复习" maxlength="20" required></label>'+
    '<label for="cg-desc">介绍（选填）<input id="cg-desc" class="input" placeholder="写明复习范围或时间安排" maxlength="80"></label>'+
    '<label for="cg-subj">科目<select id="cg-subj" class="input">'+
    ['数学','英语','计算机','物理','化学','考研','其他'].map(function(s){return '<option>'+s+'</option>';}).join('')+'</select></label><label hidden id="cg-review-label"><input type="checkbox" id="cg-review">同意将小组名称、介绍和科目交给 DeepSeek 初筛；不选转人工。</label></div>');
  const label=document.getElementById('cg-review-label');
  api('/api/v1/ai/status').then(r=>label.hidden=!r.reviewAI).catch(()=>{});
}


/* ================= 同学列表 ================= */
var userNotesCache=[];
function renderUsers(){
  api('/api/users?uid='+getUid()).then(function(d){
    document.getElementById('user-total').textContent=d.total;
    var box=document.getElementById('user-list');
    if(!d.users.length){box.innerHTML='<div class="muted">还没有同学加入</div>';return;}
    box.innerHTML=d.users.map(function(u){
      var me=u.uid===getUid();
      return '<div class="convo" onclick="'+(me?'':('userOps(\''+u.uid+'\',\''+esc(u.nickName)+'\')'))+'">'+
        '<div class="avatar2">'+(me?'😎':'🎓')+'</div>'+
        '<div style="flex:1;min-width:0"><div style="font-weight:600">'+esc(u.nickName)+(me?' <span class="tag tag-swap">我</span>':'')+'</div>'+
        '<div class="muted">发布了 '+u.notes+' 份笔记</div></div>'+
        (me?'':'<span class="chev">›</span>')+'</div>';
    }).join('');
  });
}
function userOps(uid,nick){
  showDialog('👤 '+nick,'想和这位同学做什么？',[{t:'取消',c:'d-cancel'}],
    '<button onclick="closeDialog();openP2P(\''+uid+'\',\''+nick+'\')">💬 私聊 TA</button>'+
    '<button onclick="closeDialog();viewUserNotes(\''+uid+'\')">📚 看 TA 发布的笔记</button>'+
    '<button onclick="closeDialog();openReport(\'user\',\''+uid+'\',\''+esc(nick)+'\')">⚠ 举报 TA</button>'+
    '<button onclick="closeDialog();toggleBlock(\''+uid+'\',\''+esc(nick)+'\')">🚫 拉黑 TA</button>',true);
}
function viewUserNotes(uid){
  api('/api/notes?filter=mine&uid='+uid).then(function(d){
    if(!d.notes.length)return toast('TA还没有发布笔记');
    userNotesCache=d.notes;
    showDialog('TA发布的笔记','',[{t:'关闭',c:'d-cancel'}],
      d.notes.map(function(n){return '<button onclick="closeDialog();openUserNote(\''+n.id+'\')">📄 '+esc(n.title)+'</button>';}).join(''),true);
  });
}

/* ================= 内容安全：举报 / 拉黑 / 管理后台 ================= */
function openReport(type,targetId,targetName){
  showDialog('举报', '举报对象：'+(type==='message'?'这条私信（仅此条和理由会交给管理员）':type==='note'?'笔记《'+targetName+'》':'用户 '+targetName)+'\n请描述违规原因（如垃圾广告、不实信息、不当内容等）',
    [{t:'提交',c:'d-ok',fn:function(){
      var v=document.getElementById('report-reason').value.trim();
      if(!v){toast('请填写举报理由');return;}
      api('/api/report',{method:'POST',body:JSON.stringify({uid:getUid(),type:type,targetId:targetId,reason:v})})
      .then(function(){closeDialog();toast('举报已提交，平台会尽快处理');})
      .catch(function(e){closeDialog();toast(e.message);});
    }},{t:'取消',c:'d-cancel'}],
    '<textarea class="nick-input" id="report-reason" maxlength="200" placeholder="填写违规原因（必填）" style="height:80px"></textarea>');
}
function toggleBlock(uid,nick){
  var blocked=meCache&&meCache.blocked||[];
  var fn=blocked.indexOf(uid)!==-1?'/api/unblock':'/api/block';
  var verb=blocked.indexOf(uid)!==-1?'解除拉黑':'拉黑';
  api(fn,{method:'POST',body:JSON.stringify({uid:getUid(),blockUid:uid})})
  .then(function(){toast((verb==='拉黑'?'已拉黑 ':'已解除对 ')+nick+' 的拉黑');refreshMeThen(function(){renderMe();});})
  .catch(function(e){toast(e.message);});
}
function renderAdmin(){
  api('/api/reports?uid='+getUid()).then(d=>{
    const box=document.getElementById('admin-box');
    const labels={note:'笔记',group:'学习小组',message:'被举报私信'};
    const cards=d.listings.map((n,i)=>{
      const reports=d.reports.filter(r=>!r.handled&&r.type===n.kind&&r.target===n.id);
      const status=n.reviewState==='hidden'?'已移除':n.reviewState==='pending'?'待复核':n.sold?'已售出':'正常';
      const action=n.reviewState==='hidden'?'恢复':n.reviewState==='pending'?'通过':'保留';
      const html=`<article class="lx-panel"><small>${labels[n.kind]} · ${status} · ${esc(n.id)}</small><h3>${esc(n.title)}</h3><p>${esc(n.content)}</p>${(n.images||[]).map(v=>`<img loading="lazy" width="80" alt="待审图片" src="/up/${encodeURIComponent(v)}">`).join('')}${reports.map(r=>`<blockquote>${esc(r.reason)}</blockquote>`).join('')}<div class="lx-bar">${reports.length||n.reviewState!=='live'?`<button class="lx-btn" data-review="${i}" value="live">${action}</button>`:''}${n.reviewState!=='hidden'?`<button class="lx-btn" data-review="${i}" value="hidden">${n.kind==='note'?'下架':'移除'}</button>`:''}</div></article>`;
      return {html,pending:reports.length||n.reviewState==='pending',hidden:n.reviewState==='hidden'};
    });
    const section=(title,rows,open=false)=>`<details ${open?'open':''}><summary>${title}（${rows.length}）</summary>${rows.map(x=>x.html).join('')}</details>`;
    box.innerHTML=section('待复核',cards.filter(c=>c.pending),true)+section('全部在架与已处理内容',cards.filter(c=>!c.pending&&!c.hidden))+section('已移除 · 可恢复',cards.filter(c=>!c.pending&&c.hidden))+
      '<h3>反馈与举报</h3>'+d.reports.filter(r=>r.item).map(r=>`<article class="lx-panel"><pre class="lx-code">${esc(r.item.stem)}</pre><p>${r.item.options.map(esc).join(' / ')}</p><p>标答 ${esc(r.item.answer)} · ${esc(r.item.explanation)}</p><p>反馈：${esc(r.reason)}</p><div class="lx-bar"><button class="lx-btn" data-dispute="${encodeURIComponent(r.id)}" value="void">作废此题</button><button class="lx-btn" data-dispute="${encodeURIComponent(r.id)}" value="restore">恢复原判</button></div></article>`).join('')+d.reports.slice().reverse().map(r=>`<p>${esc(r.time)} · ${r.handled?'已处理':'待处理'} · ${esc(r.type)} ${esc(r.target)}：${esc(r.reason)}</p>`).join('')+
      '<h3>处置记录</h3>'+d.audit.slice().reverse().map(r=>`<p>${esc(r.time)} · ${esc(r.actor)} · ${esc(r.target)} ${esc(r.before)} → ${esc(r.after)}：${esc(r.reason)}</p>`).join('');
    for(const b of box.querySelectorAll('[data-dispute]'))b.onclick=async()=>{
      const reason=await Reading.ask('复核题目','请填写复核理由，学生可见',true);if(!reason?.trim())return;
      try{await api('/api/v1/reports/'+b.dataset.dispute+'/resolve',{method:'POST',body:JSON.stringify({decision:b.value,reason})});renderAdmin()}catch(e){toast(e.message)}
    };
    for(const b of box.querySelectorAll('[data-review]'))b.onclick=async()=>{
      const n=d.listings[+b.dataset.review],reason=await Reading.ask('审核'+labels[n.kind],b.textContent+'「'+n.title+'」的理由（写入审核记录）',true);if(!reason?.trim())return;
      try{await api('/api/v1/moderation/'+n.kind+'/'+encodeURIComponent(n.id),{method:'POST',body:JSON.stringify({uid:getUid(),state:b.value,reason})});renderAdmin()}catch(e){toast(e.message)}
    };
  }).catch(e=>document.getElementById('admin-box').textContent=e.message);
}
function tradeWarning(text){
  const urls=String(text).match(/(?:https?:\/\/|www\.)[^\s<>，。！；]+/gi)||[];
  const hosts=urls.map(x=>{try{const u=new URL(x.startsWith('www.')?'https://'+x:x);return u.origin===location.origin&&!u.search?'':u.hostname}catch{return '目标不明'}}).filter(Boolean);
  if(/二维码|收款码|扫码|转账|付款码|站外支付|私下支付/.test(text))return '请勿向陌生人扫码或转账。模拟交易不需要真实付款。';
  return hosts.length?'外部链接：'+hosts.join('、')+'。请核实目标，勿在站外提交密码或付款。':'';
}
function openUserNote(id){
  for(var i=0;i<userNotesCache.length;i++){
    if(userNotesCache[i].id===id){
      var found=false;
      for(var j=0;j<notesCache.length;j++)if(notesCache[j].id===id){found=true;break;}
      if(!found)notesCache.push(userNotesCache[i]);
      goDetail(id);return;
    }
  }
}

/* ================= 私信 ================= */
var chatPeer=null, chatTimer=null;
function contactAuthor(){
  if(!requireAccount())return;
  var note=null;
  for(var i=0;i<notesCache.length;i++)if(notesCache[i].id===curNoteId){note=notesCache[i];break;}
  if(!note)return;
  if(note.authorUid===getUid())return toast('这是你自己发布的笔记');
  openP2P(note.authorUid,note.author,note.id);
}
function openP2P(peerUid,peerNick,noteId){
  chatPeer={uid:peerUid,nick:peerNick,noteId:noteId||''};
  document.getElementById('chat-with').textContent=peerNick;
  showPage('page-chat');
  loadP2P();
  clearInterval(chatTimer);
  chatTimer=setInterval(loadP2P,3000);
}
function loadP2P(){
  if(!chatPeer)return;
  api('/api/msg/'+getUid()+'/'+chatPeer.uid).then(function(d){
    var box=document.getElementById('p2p-msgs');
    if(!d.msgs.length){
      box.innerHTML='<div class="empty"><div class="ico">💬</div>打个招呼，聊聊笔记细节吧</div>';
      return;
    }
    box.innerHTML=d.msgs.map(function(m){
      var mine=m.fromUid===getUid();
      return '<div class="mrow'+(mine?' mine':'')+'">'+
        '<div class="mava">'+(mine?'😎':'🎓')+'</div>'+
        '<div class="mbody">'+
          (mine?'':'<div class="mname">'+esc(m.fromNick)+'</div>')+
          '<div class="msg">'+esc(m.text)+'</div>'+(tradeWarning(m.text)?'<small class="trade-warning">'+esc(tradeWarning(m.text))+'</small>':'')+
          '<div class="mtime">'+esc(m.ts)+(mine?'':' <button class="text-action" data-report-msg="'+encodeURIComponent(m.id)+'">举报</button>')+'</div>'+
        '</div></div>';
    }).join('');
    box.onclick=e=>{const b=e.target.closest('[data-report-msg]');if(b)openReport('message',decodeURIComponent(b.dataset.reportMsg),'')};
    box.scrollTop=box.scrollHeight;
    refreshBadge();
  });
}
async function sendP2P(){
  var inp=document.getElementById('p2p-in');
  var t=inp.value.trim();
  if(!t||!chatPeer)return;
  const peer=chatPeer;
  if(tradeWarning(t)&&!await Reading.ask('交易风险提醒',tradeWarning(t)+' 继续发送？'))return;
  if(peer!==chatPeer||inp.value.trim()!==t)return;
  api('/api/msg',{method:'POST',body:JSON.stringify({
    uid:getUid(),nickName:getNick(),toUid:chatPeer.uid,toNick:chatPeer.nick,
    noteId:chatPeer.noteId,text:t
  })}).then(()=>{if(inp.value.trim()===t)inp.value='';loadP2P()}).catch(function(e){toast(e.message);});
}
function renderMsgPage(){
  api('/api/msg/inbox/'+getUid()).then(function(d){
    var box=document.getElementById('convo-list');
    if(!d.convos.length){
      box.innerHTML='<div class="empty" style="padding:50px 0"><div class="ico">📭</div>暂无消息<br>'+
        '<span class="muted">在笔记详情页点「💬 私聊」即可联系对方</span></div>';
      return;
    }
    box.innerHTML=d.convos.map(function(c){
      return '<div class="convo" onclick="openP2P(\''+c.peerUid+'\',\''+esc(c.peerNick)+'\')">'+
        '<div class="avatar2">🎓'+(c.unread?'<span class="dot">'+c.unread+'</span>':'')+'</div>'+
        '<div style="flex:1;min-width:0">'+
          '<div style="display:flex;justify-content:space-between">'+
            '<span style="font-weight:600">'+esc(c.peerNick)+'</span>'+
            '<span class="muted">'+c.ts+'</span></div>'+
          '<div class="muted" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px">'+esc(c.last)+'</div>'+
        '</div></div>';
    }).join('');
    refreshBadge();
  });
}
function refreshBadge(){
  if(!isSignedIn())return;
  api('/api/msg/inbox/'+getUid()).then(function(d){
    var b=document.getElementById('msg-badge');
    if(d.unreadTotal){
      if(!b)return;
      b.style.display='inline-block';b.textContent=d.unreadTotal;
      if(lastUnread!==null&&d.unreadTotal>lastUnread)toast('💬 收到 '+(d.unreadTotal-lastUnread)+' 条新消息');
    }else if(b)b.style.display='none';
    updateMobileBadge(d.unreadTotal);
    lastUnread=d.unreadTotal;
    renderMsgTip(d.unreadTotal);
  }).catch(function(){});
}
var lastUnread=null;
function renderMsgTip(n){
  var box=document.getElementById('msg-tip');
  if(!box)return;
  box.innerHTML=n?('<div class="msg-tip-card" onclick="showPage(\'page-msg\')">'+
    '<div><div style="font-weight:600;color:var(--red)">💬 你有 '+n+' 条未读消息</div>'+
    '<div class="muted">同学可能在问你笔记的细节</div></div>'+
    '<div style="color:var(--red);font-weight:600">查看 ›</div></div>'):'';
}
setInterval(()=>{if(!document.hidden)refreshBadge()},6000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshBadge()});
