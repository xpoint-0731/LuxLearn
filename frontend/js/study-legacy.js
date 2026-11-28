/* ================= AI 督学：学习计划 ================= */
function planFind(pid){
  if(!meCache||!meCache.plans)return null;
  for(var i=0;i<meCache.plans.length;i++)if(meCache.plans[i].id===pid)return meCache.plans[i];
  return null;
}
function planItem(p){
  var st;
  if(p.status==='done')st='<span class="tag tag-ok">✅ 已完成</span>';
  else if(p.overdue)st='<span class="tag tag-red">已逾期 '+(-p.daysLeft)+' 天</span>';
  else st='<span class="tag tag-warn">剩 '+p.daysLeft+' 天</span>';
  var act=(p.status==='active')
    ?(p.checkedToday?'<span class="tag tag-ok">今日已打卡 ✓</span>'
      :'<span class="op ok" onclick="event.stopPropagation();planCheckin(\''+p.id+'\')">📝 今日打卡</span>')
    :'';
  var pct=Math.min(100,Math.round(p.passedCount/(p.goal||3)*100));
  return '<div class="tx-item" onclick="viewPlan(\''+p.id+'\')">'+
    '<div class="tx-top"><span class="tx-title">'+esc(p.noteTitle)+'</span>'+st+'</div>'+
    '<div class="tx-sub">'+act+'<span>进度 '+p.passedCount+'/'+(p.goal||3)+' 次通过打卡</span></div>'+
    '<div class="pbar"><i style="width:'+pct+'%"></i></div></div>';
}
function viewPlan(pid){
  var p=planFind(pid);if(!p)return;
  var info='<div class="kv"><span class="k">笔记</span><span class="v">'+esc(p.noteTitle)+'</span></div>'+
    '<div class="kv"><span class="k">周期</span><span class="v">7 天（截止 '+p.deadline+'）</span></div>'+
    '<div class="kv"><span class="k">进度</span><span class="v">'+p.passedCount+'/'+(p.goal||3)+' 次通过打卡</span></div>';
  var stepsHtml=p.steps.map(function(s,i){
    var done=i<p.passedCount;
    return '<div class="tl-step"><div class="tl-dot '+(done?'on':'off')+'"></div><div class="tl-body">'+
      '<div class="tl-name'+(done?'':' pending')+'">'+(done?'✓ ':'')+'第'+(i+1)+'步 · '+esc(s)+'</div>'+
      '<div class="tl-time">'+(done?'已完成':'未完成')+'</div></div></div>';
  }).join('');
  var ops=[{t:'关闭',c:'d-cancel'}];
  if(p.status==='active')
    ops=[{t:'关闭',c:'d-cancel'},{t:(p.checkedToday?'明天再来':'今日打卡'),c:'d-ok',fn:function(){
      closeDialog();p.checkedToday?toast('今天已经打过卡了，明天再来'):planCheckin(pid);}}];
  showDialog('🎯 学习计划',p.noteTitle,ops,info+'<div class="tl">'+stepsHtml+'</div>');
}
function makePlan(noteId){
  api('/api/plan',{method:'POST',body:JSON.stringify({uid:getUid(),nickName:getNick(),noteId:noteId})})
  .then(function(r){
    refreshMeThen(function(){
      toast(r.reuse?'这份笔记已有进行中的学习计划':'学习计划已生成，AI 开始督学 ⏰');
      viewPlan(r.plan.id);
    });
  }).catch(function(e){toast(e.message);});
}
function planGuide(){
  api('/api/notes?uid='+getUid()).then(function(nd){
    var ownedNotes=(meCache&&meCache.owned)?nd.notes.filter(function(n){return meCache.owned.indexOf(n.id)!==-1;}):[];
    if(ownedNotes.length){
      var listHtml=ownedNotes.map(function(n){
        return '<div class="row" style="cursor:pointer" onclick="closeDialog();makePlan(\''+n.id+'\')"><span>'+esc(n.title)+'</span><span class="rt">制定计划 ›</span></div>';
      }).join('');
      showDialog('🎯 AI 督学','点一份已获取的笔记，让 AI 制定学习计划督促你学：',
        [{t:'关闭',c:'d-cancel'}],listHtml);
    }else{
      showDialog('🎯 AI 督学是什么？',
        '一句话：买了笔记不学？AI 天天催你学。\n\n'+
        '· 第一步：先获取一份笔记（购买或互换）\n'+
        '· 第二步：在笔记详情页点「让 AI 督我学习」，AI 生成 7 天学习计划\n'+
        '· 第三步：每天提交学习打卡，AI 检查质量，敷衍不给过\n'+
        '· 3 次通过打卡即完成，奖励 20 积分\n\n'+
        '逾期不学，首页会一直挂着 AI 的红/黄牌催办横幅。',
        [{t:'关闭',c:'d-cancel'},{t:'去挑一份笔记',c:'d-ok',fn:function(){closeDialog();showPage('page-home');}}]);
    }
  }).catch(function(e){toast(e.message);});
}
function planCheckin(pid){
  var p=planFind(pid);if(!p)return;
  if(p.checkedToday)return toast('今天已经打过卡了，明天再来');
  var step=p.steps[p.passedCount]||p.steps[p.steps.length-1]||'复习这份笔记';
  var extra='<div style="background:#fff7e8;border-radius:10px;padding:12px;font-size:13px;color:#8a5a00;margin-bottom:10px;line-height:1.6">'+
    '📌 今日任务：'+esc(step)+'<br>⚠️ AI 教练会检查你的提交，敷衍不给过！</div>'+
    '<textarea id="ck-text" class="input" style="width:100%;min-height:90px;box-sizing:border-box" placeholder="写下你今天学了什么、理解了哪些知识点（AI 会检查质量）"></textarea>';
  showDialog('📝 今日打卡','完成今日任务后，提交学习成果给 AI 教练检查',
    [{t:'取消',c:'d-cancel'},{t:'提交给 AI 检查',c:'d-ok',fn:function(){doCheckin(pid);}}],extra);
}
function doCheckin(pid){
  var p=planFind(pid);if(!p)return;
  var txt=document.getElementById('ck-text').value.trim();
  if(txt.length<10)return toast('至少写 10 个字，认真点！');
  document.getElementById('d-ops').innerHTML='<button class="d-ok" disabled style="opacity:.6">AI 教练检查中…</button>';
  var judge=function(passed,comment){
    api('/api/plan/'+pid+'/checkin',{method:'POST',
      body:JSON.stringify({uid:getUid(),text:txt,passed:passed})})
    .then(function(r){
      if(r.reuse){closeDialog();toast(r.msg||'今天已经打过卡了');return;}
      if(!r.passed){
        showDialog('🙅 打卡未通过','AI 教练：'+(comment||'这次的学习成果还不够扎实，回去再学一遍，改好再交！'),
          [{t:'继续学习',c:'d-cancel',fn:function(){closeDialog();planCheckin(pid);}}]);
        return;
      }
      closeDialog();
      var s=(r.streak&&r.streak>=2)?'\n\n🔥 连续打卡 '+r.streak+' 天，连胜别断！':'';
      showDialog('📝 打卡通过 ✅',
        (comment?('AI 教练：'+comment+'\n\n'):'')+
        (r.completed?'🎉 计划完成！+20 积分':'打卡成功 +5 积分')+s,
        [{t:'知道了',c:'d-ok'}]);
      renderMe();
    }).catch(function(e){closeDialog();toast(e.message);});
  };
  var cfg=loadAiCfg();
  if(cfg.provider==='campus'){
    callAI([
      {role:'system',content:'你是严格的AI督学教练。判断学生是否认真完成今日学习任务。第一行只输出「通过」或「不通过」，第二行用一两句话点评。'},
      {role:'user',content:'笔记：'+p.noteTitle+'（'+p.subject+'）\n今日任务：'+(p.steps[p.passedCount]||p.steps[0])+'\n学生提交的学习成果：'+txt}
    ]).then(function(r){
      var head=r.trim().slice(0,6);
      judge(head.indexOf('通过')===0,r.trim().split('\n').slice(1).join('\n'));
    }).catch(function(e){judge(txt.length>=20,'（AI 联系不上，按字数规则判定。）');});
    return;
  }
  if(cfg.provider==='demo'||!cfg.key){
    var passed=txt.length>=20;
    judge(passed,passed?'不错，认真写就有收获，继续保持！':'写得太少啦！把今天理解到的知识点具体写出来，比如概念、公式、易错点。');
  }else{
    callAI([
      {role:'system',content:'你是严格的AI督学教练，负责督促大学生完成学习计划。判断学生是否认真完成了今日学习任务。要求：第一行只输出「通过」或「不通过」，第二行用一两句话点评（通过时鼓励，不通过时督促并指出问题）。'},
      {role:'user',content:'笔记：'+p.noteTitle+'（'+p.subject+'）\n今日任务：'+(p.steps[p.passedCount]||p.steps[0])+'\n学生提交的学习成果：'+txt}
    ]).then(function(r){
      var head=r.trim().slice(0,6);
      var passed=head.indexOf('通过')===0;
      var comment=r.trim().split('\n').slice(1).join('\n');
      judge(passed,comment);
    }).catch(function(e){
      judge(txt.length>=20,'（AI 暂时联系不上：'+e.message+'，本次按字数规则判定。）');
    });
  }
}
/* ================= AI 督学中心页 ================= */
var quizState={quizId:null,qs:[],ans:{},mode:'note',idx:0,combo:0,maxCombo:0,score:0,graded:false};
var adviceState={action:'quiz',kp:''}, wrongCache=[];
function loadTutor(){
  var uid=getUid();
  if(!uid){toast('请先登录');showPage('page-me');return;}
  refreshMeThen(function(){
    api('/api/ai/daily?uid='+encodeURIComponent(uid)).then(function(d){
      renderTutor(d);
      loadWrongBook();
    }).catch(function(e){toast(e.message);});
  });
}
function renderTutor(d){
  var plans=(meCache&&meCache.plans)?meCache.plans.filter(function(p){return p.status==='active';}):[];
  var due=plans.filter(function(p){return !p.checkedToday;});
  var weak=(meCache&&meCache.weakPoints)||[];
  var sm=(d&&d.msg)?d.msg:'';
  var m=sm.match(/连续[^0-9]*(\d+)\s*天/);
  var streak=(_quizStreak&&_quizStreak.current)||(m?parseInt(m[1]):0);
  document.getElementById('tutor-streak').textContent=streak;
  document.getElementById('tutor-due').textContent=due.length;
  document.getElementById('tutor-weak').textContent=weak.length;
  // 成长感：按连续打卡天数升级（借鉴Gizmo「连续天数不能断」）
  renderGrowth(streak);
  // 学习力画像（掌握度环形）
  var mastery=100;
  if(weak.length){
    var tt=weak.reduce(function(s,w){return s+(w.total||0);},0);
    var wr=weak.reduce(function(s,w){return s+(w.wrong||0);},0);
    mastery=tt?Math.round(100*(1-wr/tt)):100;
  }
  var ring=document.getElementById('mastery-ring');
  ring.style.setProperty('--deg',(mastery*3.6)+'deg');
  document.getElementById('mastery-val').textContent=mastery;
  // 本周打卡热力（从所有计划的 checkins 汇总 date）
  renderHeat(plans);
  // 今日攻克建议
  var adv=(d&&d.advice)||{title:'继续巩固',desc:'做一轮笔记抽查，检验掌握程度',action:'quiz'};
  adviceState={action:adv.action||'quiz',kp:adv.kp||''};
  document.getElementById('tutor-advice').innerHTML=
    '<div class="adv-title">'+esc(adv.title)+'</div>'+
    '<div class="adv-desc">'+esc(adv.desc)+'</div>'+
    '<span class="adv-go">立即前往 ›</span>';
  var todayBox=document.getElementById('tutor-today');
  if(!plans.length){
    todayBox.innerHTML='<div class="muted">还没有学习计划。去一份笔记详情页点「让 AI 督我学习」，AI 帮你排 7 天计划。</div>';
  }else if(due.length){
    var p=due[0];
    var step=p.steps[p.passedCount]||p.steps[p.steps.length-1]||'复习这份笔记';
    todayBox.innerHTML='<div class="today-task">'+esc(p.noteTitle)+' · 今日第 '+(p.passedCount+1)+' 步<br><b>'+esc(step)+'</b></div>'+
      '<button class="btn" onclick="planCheckin(\''+p.id+'\')">📝 去打卡</button>';
  }else{
    todayBox.innerHTML='<div class="today-task" style="background:#eafaf0;border-color:#bfe9cd;color:#0a7a45">✅ 今日打卡已完成，保持节奏！</div>';
  }
  document.getElementById('tutor-plan-count').textContent=plans.length;
  document.getElementById('tutor-plans').innerHTML=plans.length?plans.map(planItem).join(''):'<div class="muted">暂无进行中计划</div>';
  var owned=meCache&&meCache.ownedNotes?meCache.ownedNotes:[];
  document.getElementById('tutor-quiz-note').textContent=owned.length?('将基于你已购的《'+(owned[0].title)+'》等笔记出题'):'先去集市获取一份笔记，才能出题';
  document.getElementById('gen-quiz-btn').style.display=owned.length?'':'none';
  renderWeak();
  renderWrongBook();
}
/* ===== 连续闯关（核心动力钩子）===== */
var _quizStreak = {current:0, best:0, todayCleared:false, total:0};
function renderGrowth(streak){
  var bar=document.getElementById('growth-bar');
  if(!bar)return;
  // 等级门槛：0/3/7/15/30 天
  var tiers=[
    {d:0,  lv:'🌱 新手上路', next:'再打卡 %n% 天，升级 📖 看书人'},
    {d:3,  lv:'📖 看书人',   next:'再打卡 %n% 天，升级 🔥 学习达人'},
    {d:7,  lv:'🔥 学习达人', next:'再打卡 %n% 天，升级 ⚡ 自律学霸'},
    {d:15, lv:'⚡ 自律学霸', next:'再打卡 %n% 天，升级 👑 笔记大师'},
    {d:30, lv:'👑 笔记大师', next:'已登顶！保持节奏，别断连 🔥'}
  ];
  var idx=0;
  for(var i=0;i<tiers.length;i++){if(streak>=tiers[i].d)idx=i;}
  var cur=tiers[idx], nxt=tiers[idx+1];
  document.getElementById('growth-lv').textContent=cur.lv+(streak>0?(' · '+streak+'天'):'');
  var fill=document.getElementById('growth-fill');
  if(nxt){
    var span=nxt.d-cur.d, done=streak-cur.d;
    fill.style.width=Math.max(0,Math.min(100,done/span*100))+'%';
    document.getElementById('growth-next').textContent=cur.next.replace('%n%',Math.max(0,nxt.d-streak));
  }else{
    fill.style.width='100%';
    document.getElementById('growth-next').textContent=cur.next;
  }
}
function renderHeat(plans){
  var days=[],base=new Date();
  for(var i=6;i>=0;i--){var dt=new Date(base);dt.setDate(base.getDate()-i);
    days.push(dt.getFullYear()+'-'+String(dt.getMonth()+1).padStart(2,'0')+'-'+String(dt.getDate()).padStart(2,'0'));}
  var cnt={};days.forEach(function(d){cnt[d]=0;});
  plans.forEach(function(p){(p.checkins||[]).forEach(function(c){if(cnt[c.date]!==undefined)cnt[c.date]++;});});
  var wd=['日','一','二','三','四','五','六'];
  document.getElementById('week-heat').innerHTML=days.map(function(d,i){
    var c=cnt[d],lv=c>=3?'l3':(c===2?'l2':(c===1?'l1':''));
    var isToday=(i===6)?' today':'';
    return '<div class="wh-cell '+lv+isToday+'" title="'+d+'：'+c+' 次打卡">'+wd[new Date(d).getDay()]+'</div>';
  }).join('');
}
function runAdvice(){
  var a=adviceState.action;
  if(a==='redo'){redoWrong(adviceState.kp||null);}
  else if(a==='quiz'){document.getElementById('gen-quiz-btn').click();}
  else{showPage('page-home');}
}
function renderWeak(){
  var weak=(meCache&&meCache.weakPoints)||[];
  var box=document.getElementById('tutor-weak-list');
  if(!weak.length){box.innerHTML='<div class="muted">暂无薄弱点，继续保持 👍</div>';return;}
  box.innerHTML=weak.slice(0,6).map(function(w){
    var wrongRate=w.total?Math.round(w.wrong/w.total*100):0;
    var level=w.level||(wrongRate>=60?'high':(w.wrong>=1?'mid':'low'));
    var color= level==='high'?'#e64340':(level==='mid'?'#ff9500':'#34c759');
    var tag= level==='high'?'🔴 重点补':(level==='mid'?'🟡 需巩固':'🟢 已掌握');
    var master=100-wrongRate;
    return '<div class="weak-item"><span style="min-width:92px">'+esc(w.kp)+'</span>'+
      '<div class="weak-bar"><i style="width:'+Math.max(6,master)+'%;background:'+color+'"></i></div>'+
      '<span style="font-size:11px;color:'+color+';white-space:nowrap">'+tag+'</span></div>';
  }).join('');
}
function renderWrongBook(){
  var box=document.getElementById('wrong-list');
  if(!box)return;
  if(!wrongCache.length){
    box.innerHTML='<div class="muted">错题本是空的 👍 做抽查时答错的题会自动收进来</div>';
    document.getElementById('wrong-count').textContent='0';
    document.getElementById('redo-btn').style.display='none';
    document.getElementById('wrong-clear').style.display='none';
    return;
  }
  document.getElementById('wrong-count').textContent=wrongCache.length;
  document.getElementById('redo-btn').style.display='';
  document.getElementById('wrong-clear').style.display='';
  box.innerHTML=wrongCache.slice(0,8).map(function(w){
    return '<div class="wrong-item"><span class="wi-badge">错'+(w.wrong||1)+'次</span>'+
      '<div class="wi-body"><div class="wi-stem">'+esc((w.stem||'').replace(/\n/g,' '))+'</div>'+
      '<div class="wi-meta">'+esc(w.kp||'综合')+' · '+esc(w.noteTitle||'')+'</div></div></div>';
  }).join('');
}
function loadWrongBook(cb){
  api('/api/ai/wrongbook?uid='+encodeURIComponent(getUid())).then(function(d){
    wrongCache=d.items||[];renderWrongBook();if(cb)cb();
  }).catch(function(){});
}
function clearWrong(){
  showDialog('清空错题本','确定清空全部错题吗？此操作不可恢复。',
    [{t:'取消',c:'d-cancel'},{t:'确定清空',c:'d-ok',fn:function(){
      api('/api/ai/wrongbook/clear',{method:'POST',body:JSON.stringify({uid:getUid()})}).then(function(){
        closeDialog();wrongCache=[];renderWrongBook();toast('错题本已清空');
      });
    }}]);
}
function redoWrong(kp){
  var btn=document.getElementById('redo-btn');
  if(btn){btn.disabled=true;btn.textContent='生成中…';}
  api('/api/ai/quiz/redo',{method:'POST',body:JSON.stringify({uid:getUid(),kp:kp||''})})
  .then(function(r){
    if(btn){btn.disabled=false;btn.textContent='🔁 重练错题';}
    if(!r.ok){toast(r.error||'暂无错题可练');return;}
    startQuiz(r,'redo');
    document.getElementById('tutor-quiz').scrollIntoView({behavior:'smooth',block:'start'});
  }).catch(function(e){if(btn){btn.disabled=false;btn.textContent='🔁 重练错题';}toast(e.message);});
}
function choiceText(q,letter){
  if(q.type!=='choice')return letter;
  var o=(q.options||[]).filter(function(x){return x.charAt(0)===String(letter).charAt(0).toUpperCase();})[0];
  return o||letter;
}
function genQuiz(){
  var btn=document.getElementById('gen-quiz-btn');
  btn.disabled=true;btn.textContent='生成中…';
  api('/api/ai/quiz/generate',{method:'POST',body:JSON.stringify({uid:getUid()})})
  .then(function(r){
    btn.disabled=false;btn.textContent='⚔️ 再闯一关';
    if(!r.ok){toast(r.error||'生成失败，点重试');return;}
    startQuiz(r,'note');
  }).catch(function(e){btn.disabled=false;btn.textContent='⚔️ 开始闯关';toast(e.message);});
}
// 统一启动闯关（笔记出题 / 错题重练都走这里）
function startQuiz(r,mode){
  quizState={quizId:r.quizId,qs:r.questions||[],ans:{},mode:mode||'note',idx:0,combo:0,maxCombo:0,score:0,graded:false};
  document.getElementById('quiz-progress').style.display='';
  document.getElementById('gen-quiz-btn').style.display='none';
  renderCurrentQ();
  // 自动滚动到闯关区，避免用户不知道往下看
  var qz=document.getElementById('quiz-progress');
  if(qz&&qz.scrollIntoView)setTimeout(function(){qz.scrollIntoView({behavior:'smooth',block:'start'});},100);
}
// 逐关渲染：一次只显示一题
function renderCurrentQ(){
  var box=document.getElementById('tutor-quiz');
  var qs=quizState.qs, i=quizState.idx, q=qs[i];
  if(!q){box.innerHTML='';return;}
  var pct=Math.round(i/qs.length*100);
  document.getElementById('qp-fill').style.width=pct+'%';
  document.getElementById('qp-pos').textContent='第 '+(i+1)+' / '+qs.length+' 关';
  updateComboUI();
  var body;
  if(q.type==='choice'){
    body=q.options.map(function(o){
      var letter=o.charAt(0);
      var sel=(quizState.ans[q.id]===letter)?' sel':'';
      return '<div class="quiz-opt'+sel+'" data-q="'+q.id+'" data-l="'+letter+'" onclick="pickOpt(\''+q.id+'\',\''+letter+'\',this)">'+esc(o)+'</div>';
    }).join('');
  }else{
    body='<textarea class="quiz-saq" id="saq-'+q.id+'" placeholder="写下你的解答…">'+
      esc(quizState.ans[q.id]||'')+'</textarea>';
  }
  var last=(i>=qs.length-1);
  box.innerHTML='<div class="quiz-card"><div class="qh"><span class="qno">⚔️ 第 '+(i+1)+' 关</span>'+
    '<span class="qkp">'+(q.type==='choice'?'选择题':'简答题')+' · '+esc(q.kp)+'</span></div>'+
    '<div class="qstem">'+esc(q.stem)+'</div>'+body+'</div>'+
    (i>0?'<button class="ai-btn" style="margin-right:8px" onclick="prevQ()">‹ 上一关</button>':'')+
    '<button class="btn" onclick="'+(last?'submitQuiz()':'nextQ()')+'">'+(last?'🏁 提交评阅':'下一关 ›')+'</button>';
}
function saveCurrentAnswer(){
  var q=quizState.qs[quizState.idx];
  if(q&&q.type==='saq'){var t=document.getElementById('saq-'+q.id);if(t)quizState.ans[q.id]=t.value.trim();}
}
function nextQ(){saveCurrentAnswer();if(quizState.idx<quizState.qs.length-1){quizState.idx++;renderCurrentQ();}}
function prevQ(){saveCurrentAnswer();if(quizState.idx>0){quizState.idx--;renderCurrentQ();}}
function pickOpt(qid,letter,el){
  document.querySelectorAll('.quiz-opt[data-q="'+qid+'"]').forEach(function(o){o.classList.remove('sel');});
  el.classList.add('sel');
  quizState.ans[qid]=letter;
}
function updateComboUI(){
  var c=document.getElementById('qp-combo'),s=document.getElementById('qp-score');
  if(c)c.textContent=quizState.combo>=2?('🔥 '+quizState.combo+' 连击'):'';
  if(s)s.textContent=quizState.score+' 分';
}
function submitQuiz(){
  saveCurrentAnswer();
  if(!quizState.quizId)return toast('请先生成题目');
  var btn=document.querySelector('#tutor-quiz .btn');
  if(btn){btn.disabled=true;btn.textContent='评阅中…';}
  api('/api/ai/quiz/grade',{method:'POST',body:JSON.stringify({uid:getUid(),quizId:quizState.quizId,answers:quizState.ans})})
  .then(function(r){
    quizState.graded=true;
    renderQuizResult(r.results,r.mastery);
    document.getElementById('qp-fill').style.width='100%';
    refreshMeThen(function(){renderWeak();loadWrongBook();
      var weak=(meCache&&meCache.weakPoints)||[];
      document.getElementById('tutor-weak').textContent=weak.length;
      // 掌握度同步到 hero
      var tt=weak.reduce(function(s,w){return s+(w.total||0);},0),wr=weak.reduce(function(s,w){return s+(w.wrong||0);},0);
      var mv=tt?Math.round(100*(1-wr/tt)):100;
      document.getElementById('mastery-val').textContent=mv;
      document.getElementById('mastery-ring').style.setProperty('--deg',(mv*3.6)+'deg');
    });
    var _cr=r.coinReward||0;if(_cr)showDialog('🎉 闯关完成','本关获得 +'+_cr+' 铜板 🪙，已到账！错题已计入错题本，继续加油！',[{t:'继续加油',c:'d-ok'}]);else toast('闯关完成，错题已计入错题本');
  }).catch(function(e){if(btn){btn.disabled=false;btn.textContent='🏁 提交评阅';}toast(e.message);});
}
function renderQuizResult(results,mastery){
  var box=document.getElementById('tutor-quiz');
  var map={};results.forEach(function(r){map[r.qid]=r;});
  var correctN=results.filter(function(r){return r.correct;}).length;
  // 计算连击与得分（选择题每题20分，简答题每题20分，全对额外连击奖励）
  var combo=0,maxCombo=0,score=0;
  quizState.qs.forEach(function(q){var r=map[q.id];
    if(r&&r.correct){combo++;maxCombo=Math.max(maxCombo,combo);score+=20+(combo>=2?5:0);}
    else combo=0;
  });
  quizState.combo=0;quizState.maxCombo=maxCombo;quizState.score=score;
  var grade=correctN===results.length?'S':(correctN>=results.length*0.8?'A':(correctN>=results.length*0.6?'B':'C'));
  var title=grade==='S'?'🏆 完美通关！':(grade==='A'?'🎉 表现优秀！':(grade==='B'?'👍 继续加油':'💪 再多练几次'));
  var html='<div class="quiz-clear"><div class="qc-title">'+title+'</div>'+
    '本关 '+correctN+'/'+results.length+' 正确 · 最高 '+maxCombo+' 连击 · <b>'+score+' 分</b> · 评级 '+grade+
    (typeof mastery==='number'?(' · 综合掌握度 '+mastery+'%'):'')+'</div>';
  quizState.qs.forEach(function(q,i){
    var r=map[q.id];if(!r)return;
    var fb=r.correct
      ?'<div class="quiz-fb"><span class="ok">✅ 答对 +'+(20)+' 分</span></div>'
      :'<div class="quiz-fb"><span class="no">❌ 答错</span> <span class="ans">正确答案：'+esc(choiceText(q,r.correctAnswer))+'</span>'+
        (r.explanation?('<br>解析：'+esc(r.explanation)):'')+'</div>';
    var body;
    if(q.type==='choice'){
      body=q.options.map(function(o){
        var letter=o.charAt(0),cls='quiz-opt';
        if(letter===String(r.correctAnswer).charAt(0).toUpperCase())cls+=' ok';
        else if(letter===String(quizState.ans[q.id]||'').charAt(0).toUpperCase()&&!r.correct)cls+=' no';
        return '<div class="'+cls+'">'+esc(o)+'</div>';
      }).join('');
    }else{
      body='<div class="quiz-saq" style="background:#fafbfc">'+esc(quizState.ans[q.id]||'(未作答)')+'</div>';
    }
    html+='<div class="quiz-card"><div class="qh"><span class="qno">第 '+(i+1)+' 关</span>'+
      '<span class="qkp">'+(q.type==='choice'?'选择题':'简答题')+' · '+esc(q.kp)+'</span></div>'+
      '<div class="qstem">'+esc(q.stem)+'</div>'+body+fb+'</div>';
  });
  html+='<button class="ai-btn" style="margin-right:8px" onclick="genQuiz()">🔄 再来一组</button>'+
    '<button class="btn" onclick="resetQuiz()">返回督学首页</button>';
  box.innerHTML=html;
}
function resetQuiz(){
  document.getElementById('quiz-progress').style.display='none';
  document.getElementById('tutor-quiz').innerHTML='';
  var b=document.getElementById('gen-quiz-btn');if(b)b.style.display='';
  loadTutor();
}
