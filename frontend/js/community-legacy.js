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
    var payload={uid:getUid(),nickName:getNick(),name:name,desc:document.getElementById('cg-desc').value.trim(),subject:document.getElementById('cg-subj').value};
    var button=e.currentTarget;button.disabled=true;button.textContent='正在创建…';
    try{
      await studyPost('/api/groups',payload);
      closeDialog();toast('小组已创建，获得 10 积分');loadGroups();
    }catch(err){button.disabled=false;button.textContent='创建小组';toast(err.message);}
  }}],'<div class="group-fields">'+
    '<label for="cg-name">小组名称<input id="cg-name" class="input" placeholder="例如：线性代数期末复习" maxlength="20" required></label>'+
    '<label for="cg-desc">介绍（选填）<input id="cg-desc" class="input" placeholder="写明复习范围或时间安排" maxlength="80"></label>'+
    '<label for="cg-subj">科目<select id="cg-subj" class="input">'+
    ['数学','英语','计算机','物理','化学','考研','其他'].map(function(s){return '<option>'+s+'</option>';}).join('')+'</select></label></div>');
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
  showDialog('⚠ 举报', '举报对象：'+(type==='note'?'笔记《'+targetName+'》':'用户 '+targetName)+'\n请描述违规原因（如垃圾广告、不实信息、不当内容等）',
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
  api('/api/reports?uid='+getUid()).then(function(d){
    var box=document.getElementById('admin-box');
    if(!d.reports.length){box.innerHTML='<div class="muted">暂无举报</div>';return;}
    var order=d.reports.slice().reverse();
    box.innerHTML=order.map(function(r){
      var handled=r.handled?'<span class="tag tag-gray">已处理</span>':'<span class="tag tag-swap">待处理</span>';
      var act=(r.type==='note'&&!r.handled)
        ?'<span class="op no" onclick="adminDel(\''+r.target+'\')">删除该笔记</span>':'';
      return '<div style="padding:10px 0;border-bottom:1px solid #f2f3f5">'+
        '<div style="font-size:13px">['+(r.type==='note'?'笔记':'用户')+'] '+esc(r.target)+' '+handled+'</div>'+
        '<div class="muted" style="font-size:12px;margin:3px 0">'+esc(r.reason)+' · '+r.time+'</div>'+act+'</div>';
    }).join('');
  }).catch(function(e){document.getElementById('admin-box').innerHTML='<div class="muted">'+e.message+'</div>';});
}
function adminDel(noteId){
  showDialog('删除违规笔记','确认删除该被举报的笔记？',
    [{t:'取消',c:'d-cancel'},{t:'删除',c:'d-ok',fn:function(){
      api('/api/notes/'+noteId+'/admin-delete',{method:'POST',body:JSON.stringify({uid:getUid()})})
      .then(function(){closeDialog();toast('已删除');renderAdmin();})
      .catch(function(e){closeDialog();toast(e.message);});
    }}]);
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
          '<div class="msg">'+esc(m.text)+'</div>'+
          '<div class="mtime">'+m.ts+'</div>'+
        '</div></div>';
    }).join('');
    box.scrollTop=box.scrollHeight;
    refreshBadge();
  });
}
function sendP2P(){
  var inp=document.getElementById('p2p-in');
  var t=inp.value.trim();
  if(!t||!chatPeer)return;
  inp.value='';
  api('/api/msg',{method:'POST',body:JSON.stringify({
    uid:getUid(),nickName:getNick(),toUid:chatPeer.uid,toNick:chatPeer.nick,
    noteId:chatPeer.noteId,text:t
  })}).then(loadP2P).catch(function(e){toast(e.message);});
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
      if(d.unreadTotal>lastUnread)toast('💬 收到 '+(d.unreadTotal-lastUnread)+' 条新消息');
    }else if(b)b.style.display='none';
    updateMobileBadge(d.unreadTotal);
    lastUnread=d.unreadTotal;
    renderMsgTip(d.unreadTotal);
  }).catch(function(){});
}
var lastUnread=0;
function renderMsgTip(n){
  var box=document.getElementById('msg-tip');
  if(!box)return;
  box.innerHTML=n?('<div class="msg-tip-card" onclick="showPage(\'page-msg\')">'+
    '<div><div style="font-weight:600;color:var(--red)">💬 你有 '+n+' 条未读消息</div>'+
    '<div class="muted">同学可能在问你笔记的细节</div></div>'+
    '<div style="color:var(--red);font-weight:600">查看 ›</div></div>'):'';
}
setInterval(refreshBadge,6000);
