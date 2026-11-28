/* ================= 跨校备考小组 ================= */
var SUBJ_ICON_G={'数学':'📐','英语':'🔤','计算机':'💻','物理':'🧲','化学':'🧪','考研':'🎓','其他':'📚'};
function loadGroups(){
  var box=document.getElementById('group-list');
  box.innerHTML='<div class="empty" style="padding:40px 0">加载中…</div>';
  api('/api/groups?uid='+getUid()).then(function(d){
    if(!d.groups.length){box.innerHTML='<div class="empty">还没有小组，点上方创建一个吧</div>';return;}
    box.innerHTML=d.groups.map(function(g){
      var joined=g.joined;
      var board=g.board&&g.board.length?('<div class="board"><div class="muted" style="margin-bottom:4px">🏆 打卡榜（累计天数）</div>'+
        g.board.map(function(m,i){
          var cls=i===0?'gold':(i===1?'silver':(i===2?'bronze':''));
          return '<div class="board-row"><span class="board-no '+cls+'">'+(i+1)+'</span>'+
            '<span class="board-name">'+esc(m.nick)+(m.uid===getUid()?'（我）':'')+'</span>'+
            '<span class="board-days">'+m.days+' 天</span></div>';
        }).join('')+'</div>'):'';
      var ops='<div class="grp-ops">';
      if(joined){
        ops+='<button class="gbtn '+(g.checkedToday?'gho':'pri')+'" onclick="groupCheckin(\''+g.id+'\')">'+
             (g.checkedToday?'✅ 今日已打卡':'📍 今日打卡')+'</button>';
        ops+='<button class="gbtn gho" onclick="groupNotes(\''+g.id+'\',\''+esc(g.name)+'\')">📚 组内笔记</button>';
        ops+='<button class="gbtn gho" onclick="groupLeave(\''+g.id+'\')">退出</button>';
      }else{
        ops+='<button class="gbtn pri" onclick="groupJoin(\''+g.id+'\')">＋ 加入小组</button>';
      }
      ops+='</div>';
      return '<div class="grp-card">'+
        '<div class="grp-hd"><div class="grp-ico">'+(SUBJ_ICON_G[g.subject]||'📚')+'</div>'+
        '<div style="flex:1"><div class="grp-name">'+esc(g.name)+'</div>'+
        '<div class="grp-meta"><span>'+esc(g.subject)+'</span><span>👥 '+g.memberCount+' 人</span>'+
        (g.myDays?('<span>我已打卡 '+g.myDays+' 天</span>'):'')+'</div></div></div>'+
        '<div class="grp-desc">'+esc(g.desc)+'</div>'+board+ops+'</div>';
    }).join('');
  }).catch(function(e){box.innerHTML='<div class="empty">加载失败：'+esc(e.message)+'</div>';});
}
function groupJoin(gid){
  api('/api/groups/'+gid+'/join',{method:'POST',body:JSON.stringify({uid:getUid(),nickName:getNick()})})
  .then(function(){toast('加入成功！');loadGroups();}).catch(function(e){toast(e.message);});
}
function groupLeave(gid){
  showDialog('退出小组','确定退出这个小组吗？打卡记录会保留。',[
    {t:'取消',c:'d-cancel'},{t:'确定',c:'d-ok',fn:function(){closeDialog();
      api('/api/groups/'+gid+'/leave',{method:'POST',body:JSON.stringify({uid:getUid()})})
      .then(function(){toast('已退出');loadGroups();}).catch(function(e){toast(e.message);});}}
  ]);
}
function groupCheckin(gid){
  showDialog('小组打卡 📝','写下今天学了什么（至少10字），AI 教练检查通过才算打卡成功、获得铜板奖励。',[
    {t:'取消',c:'d-cancel'},
    {t:'提交打卡',c:'d-ok',fn:function(){submitGroupCheckin(gid);}}
  ],'<textarea id="gc-text" class="nick-input" placeholder="例如：今天复习了正态分布的标准化，掌握了 Z=(X-μ)/σ 服从标准正态分布…" style="width:100%;min-height:90px"></textarea>');
}
function submitGroupCheckin(gid){
  var txt=(document.getElementById('gc-text').value||'').trim();
  if(txt.length<10)return toast('至少写 10 个字，认真点！');
  document.getElementById('d-ops').innerHTML='<button class="d-ok" disabled style="opacity:.6">AI 教练检查中…</button>';
  var judge=function(passed,comment){
    api('/api/groups/'+gid+'/checkin',{method:'POST',body:JSON.stringify({uid:getUid(),nickName:getNick(),text:txt,passed:passed})})
    .then(function(d){
      if(!d.passed){showDialog('🙅 打卡未通过','AI 教练：'+(comment||'学习成果还不够扎实，再具体写写！'),[{t:'继续学习',c:'d-cancel'}]);return;}
      closeDialog();
      showDialog('✅ 打卡成功','AI 教练：'+(comment||'不错，继续保持！')+'\n\n🪙 打卡奖励 +'+(d.coinReward||5)+' 铜板，已到账！',[{t:'知道了',c:'d-ok'}]);
      meCache=null;loadGroups();
    }).catch(function(e){closeDialog();toast(e.message);});
  };
  var cfg=loadAiCfg();
  if(cfg.provider==='campus'){
    callAI([
      {role:'system',content:'你是严格的AI督学教练。判断学生是否认真完成今日学习。第一行只输出「通过」或「不通过」，第二行一两句点评。'},
      {role:'user',content:'今日学习成果：'+txt}
    ]).then(function(r){
      var head=r.trim().slice(0,6);
      judge(head.indexOf('通过')===0&&r.trim().indexOf('不通过')!==0, r.trim().split('\n').slice(1).join('\n'));
    }).catch(function(){judge(txt.length>=20,'（AI 暂不可用，按字数判定）');});
    return;
  }
  var passed=txt.length>=20;
  judge(passed,passed?'不错，认真写就有收获！':'写得太少啦，具体写出今天理解的概念、公式或易错点。');
}
function groupNotes(gid,name){
  api('/api/groups/'+gid+'/notes').then(function(d){
    var extra=d.notes.length?('<div class="grp-notes">'+d.notes.map(function(n){
      return '<div class="gn" onclick="closeDialog();goDetail(\''+n.id+'\')"><span>📒 '+esc(n.title)+'</span>'+
        '<span class="muted">'+esc(n.subject)+' ›</span></div>';
    }).join('')+'</div>'):'<div class="muted" style="padding:12px 0">组内暂时还没有共享笔记，成员发布笔记后会自动出现在这里。</div>';
    showDialog('《'+name+'》组内笔记','以下为本组成员发布的笔记，点击可查看。',
      [{t:'关闭',c:'d-cancel'}],extra);
  }).catch(function(e){toast(e.message);});
}
function openCreateGroup(){
  var extra='<input id="cg-name" class="nick-input" placeholder="小组名称，如：线代期末突击队" maxlength="20">'+
    '<input id="cg-desc" class="nick-input" placeholder="一句话介绍（选填）" maxlength="80" style="margin-top:8px">'+
    '<select id="cg-subj" class="nick-input" style="margin-top:8px">'+
    ['数学','英语','计算机','物理','化学','考研','其他'].map(function(s){return '<option>'+s+'</option>';}).join('')+'</select>';
  showDialog('创建备考小组','拉上战友一起打卡，建组奖励 +10 积分。',[
    {t:'取消',c:'d-cancel'},{t:'创建',c:'d-ok',fn:function(){
      var name=(document.getElementById('cg-name').value||'').trim();
      if(!name){toast('请填写小组名称');return;}
      closeDialog();
      api('/api/groups',{method:'POST',body:JSON.stringify({uid:getUid(),nickName:getNick(),
        name:name,desc:document.getElementById('cg-desc').value,subject:document.getElementById('cg-subj').value})})
      .then(function(){toast('创建成功，+10 积分！');loadGroups();}).catch(function(e){toast(e.message);});
    }}
  ],extra);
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
