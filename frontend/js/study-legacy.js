/* 学习计划和笔记练习。保留原来的计划、出题和评阅接口。 */
function studyPost(path, payload){
  return api(path,{method:'POST',body:JSON.stringify(payload)});
}
function learningButton(label, handler, style){
  var button=document.createElement('button');
  button.type='button';button.className=style||'text-action';button.textContent=label;
  button.addEventListener('click',handler);
  return button;
}
function learningElement(tag,text,style){
  var node=document.createElement(tag);if(style)node.className=style;if(text!=null)node.textContent=text;return node;
}
function planFind(pid){
  return meCache?.plans?.find(function(p){return p.id===pid;});
}
function planStep(p){
  return p.steps?.[p.passedCount]||p.steps?.at(-1)||'复习这份笔记';
}
function planItem(p){
  var item=learningElement('div',null,'tx-item');
  var row=learningElement('div',null,'tx-top');
  var title=learningElement('button',p.noteTitle,'text-action');
  title.type='button';title.dataset.planId=p.id;row.append(title);
  var status=p.status==='done'?'已完成':p.overdue?'逾期 '+(-p.daysLeft)+' 天':'剩 '+p.daysLeft+' 天';
  row.append(learningElement('span',status,'tag '+(p.status==='done'?'tag-ok':p.overdue?'tag-red':'tag-warn')));
  var progress=learningElement('div','通过 '+p.passedCount+' / '+(p.goal||3)+' 次','tx-sub');
  if(p.status==='active'&&p.checkedToday)progress.append(learningElement('span','今天已打卡'));
  item.append(row,progress);
  return item.outerHTML;
}
document.addEventListener('click',function(event){
  var button=event.target.closest('button[data-plan-id]');if(button)viewPlan(button.dataset.planId);
});
function viewPlan(pid){
  var p=planFind(pid);if(!p)return;
  var steps=(p.steps||[]).map(function(step,i){
    return '<li>'+esc(step)+(i<p.passedCount?' <span class="muted">已完成</span>':'')+'</li>';
  }).join('');
  var actions=[{t:'关闭',c:'d-cancel'}];
  if(p.status==='active'&&!p.checkedToday)actions.push({t:'提交打卡',c:'d-ok',fn:function(){planCheckin(pid);}});
  showDialog('学习计划',p.noteTitle+'\n截止 '+p.deadline+' · 已通过 '+p.passedCount+' / '+(p.goal||3)+' 次',actions,'<ol class="plan-steps">'+steps+'</ol>');
}
function makePlan(noteId){
  if(!requireAccount())return;
  studyPost('/api/plan',{uid:getUid(),nickName:getNick(),noteId:noteId}).then(function(r){
    refreshMeThen(function(){toast(r.reuse?'这份笔记已有学习计划':'学习计划已创建');viewPlan(r.plan.id);});
  }).catch(function(e){toast(e.message);});
}
function planGuide(){
  var notes=meCache?.ownedNotes||[];
  if(!notes.length){
    showDialog('制定学习计划','先在笔记市场获取一份笔记，再从笔记详情页制定计划。',[
      {t:'取消',c:'d-cancel'},{t:'去笔记市场',c:'d-ok',fn:function(){closeDialog();openView('page-home');}}
    ]);
    return;
  }
  showDialog('制定学习计划','选择一份笔记。计划为期 7 天，通过 3 次打卡即可完成。',[{t:'取消',c:'d-cancel'}]);
  document.getElementById('d-extra').replaceChildren(...notes.map(function(note){
    return learningButton(note.title,function(){closeDialog();makePlan(note.id);},'btn ghost group-note-button');
  }));
}
function planCheckin(pid, draft){
  var p=planFind(pid);if(!p)return;
  if(p.checkedToday){toast('今天已经打过卡了');return;}
  showDialog('计划打卡','今天的任务：'+planStep(p),[
    {t:'取消',c:'d-cancel'},{t:'提交打卡',c:'d-ok',fn:function(){doCheckin(pid);}}
  ],'<div class="group-fields"><label for="ck-text">学习记录<textarea id="ck-text" class="input" placeholder="写下今天复习的内容，至少 10 个字。"></textarea></label></div>');
  document.getElementById('ck-text').value=draft||'';
}
async function reviewStudyCheckin(text, context, groupOnly){
  var cfg=loadAiCfg();
  if(cfg.provider==='campus'||(!groupOnly&&cfg.provider!=='demo'&&cfg.key)){
    try{
      var response=await callAI([
        {role:'system',content:'检查学习记录是否写明了具体的复习内容。第一行只写「通过」或「不通过」，第二行简短说明原因。不要使用 emoji、口号或鼓励语。'},
        {role:'user',content:context+'\n学习记录：'+text}
      ]);
      var lines=response.trim().split('\n');
      return {passed:lines[0].trim().startsWith('通过'),comment:lines.slice(1).join('\n').trim()};
    }catch(e){
      return {passed:text.length>=20,comment:'AI 暂不可用，本次按 20 字的规则检查。'};
    }
  }
  return {passed:text.length>=20,comment:text.length>=20?'':'当前按字数检查，请写满 20 个字。'};
}
function setCheckinBusy(){
  var button=document.querySelector('#d-ops .d-ok');button.disabled=true;button.textContent='正在检查…';
}
async function doCheckin(pid){
  var p=planFind(pid);if(!p)return;
  var text=document.getElementById('ck-text').value.trim();
  if(text.length<10){toast('学习记录至少写 10 个字');return;}
  setCheckinBusy();
  try{
    var verdict=await reviewStudyCheckin(text,'笔记：'+p.noteTitle+'\n任务：'+planStep(p),false);
    var r=await studyPost('/api/plan/'+encodeURIComponent(pid)+'/checkin',{uid:getUid(),text:text,passed:verdict.passed});
    if(r.reuse){closeDialog();toast('今天已经打过卡了');return;}
    if(!r.passed){
      showDialog('打卡未通过',verdict.comment||'再补充一个具体的知识点或例题。',[
        {t:'关闭',c:'d-cancel'},{t:'修改记录',c:'d-ok',fn:function(){planCheckin(pid,text);}}
      ]);return;
    }
    showDialog(r.completed?'计划已完成':'打卡已记录',(r.completed?'本次获得 25 积分，其中 20 积分是完成计划的奖励。':'本次获得 5 积分。')+(verdict.comment?'\n'+verdict.comment:''),[{t:'关闭',c:'d-ok'}]);
    if(document.getElementById('page-tutor').classList.contains('on'))loadTutor();
    else if(document.getElementById('page-me').classList.contains('on'))renderMe();
    else if(document.getElementById('page-workspace').classList.contains('on'))loadStudyLight();
    else refreshMeThen();
  }catch(e){
    showDialog('打卡未提交',e.message,[{t:'关闭',c:'d-cancel'},{t:'返回记录',c:'d-ok',fn:function(){planCheckin(pid,text);}}]);
  }
}

var quizState=null, quizBusy=false, wrongCache=[], practiceRequest=0, practiceUid=null;
function loadTutor(){
  var uid=getUid(), request=++practiceRequest;
  if(practiceUid!==uid){
    practiceUid=uid;quizState=null;wrongCache=[];hidePracticeSession();renderWrongBook();
    ['practice-note','gen-quiz-btn','practice-market'].forEach(function(id){document.getElementById(id).hidden=true;});
  }
  var hint=document.getElementById('tutor-quiz-note');
  var retry=document.getElementById('practice-retry');
  retry.hidden=true;
  api('/api/me/'+encodeURIComponent(uid)+'?nick='+encodeURIComponent(getNick())).then(function(data){
    if(practiceRequest!==request||getUid()!==uid)return;
    meCache=data;renderTutor(data);
  }).catch(function(){
    if(practiceRequest!==request||getUid()!==uid)return;
    hint.textContent='笔记和计划没有加载出来。';retry.hidden=false;
  });
  loadWrongBook();loadStudyLight();
}
function renderTutor(data){
  var notes=data.ownedNotes||[], select=document.getElementById('practice-note');
  var previous=select.value;
  select.replaceChildren(...notes.map(function(note){
    return new Option(note.title+(note.hasPractice===false?'（无练习素材）':''),note.id);
  }));
  var ready=notes.find(function(note){return note.hasPractice!==false;});
  if(ready)select.value=ready.id;
  if(notes.some(function(note){return note.id===previous;}))select.value=previous;
  select.hidden=!notes.length;
  document.getElementById('gen-quiz-btn').hidden=!ready;
  document.getElementById('practice-market').hidden=!!ready;
  document.getElementById('tutor-quiz-note').textContent=ready?'选择一份有练习素材的笔记，按知识点和例题练习。':
    notes.length?'已获取的笔记都缺少练习素材。请在市场选择含练习素材的笔记。':'还没有可出题的笔记。先去市场购买或互换一份。';
  var plans=(data.plans||[]).filter(function(p){return p.status==='active';});
  var due=plans.filter(function(p){return !p.checkedToday;});
  var today=document.getElementById('tutor-today');today.replaceChildren();
  if(due.length){
    var list=learningElement('ul',null,'learning-list');
    due.forEach(function(p){
      var row=learningElement('li');row.append(learningElement('strong',p.noteTitle),learningElement('p',planStep(p)),learningButton('提交打卡',function(){planCheckin(p.id);}));list.append(row);
    });today.append(list);
  }else if(plans.length)today.textContent='今天的计划都已打卡。';
  else today.append(learningElement('p','还没有学习计划。'),learningButton('制定计划',planGuide));
  document.getElementById('tutor-plan-count').textContent=plans.length||'';
  var planBox=document.getElementById('tutor-plans');
  if(plans.length)planBox.innerHTML=plans.map(planItem).join('');
  else planBox.textContent='新建的计划会列在这里。';
  renderWeak();
}
function renderWeak(){
  var weak=(meCache?.weakPoints||[]).filter(function(w){return w.wrong>0;});
  var box=document.getElementById('tutor-weak-list');
  if(!weak.length){box.textContent='这里按知识点统计答错次数，目前没有记录。';return;}
  var list=learningElement('ul',null,'learning-list');
  weak.slice(0,6).forEach(function(w){
    var row=learningElement('li',null,'knowledge-row');row.append(learningElement('strong',w.kp),learningElement('span','答错 '+w.wrong+' / '+w.total+' 次'));list.append(row);
  });box.replaceChildren(list);
}
function renderWrongBook(){
  var box=document.getElementById('wrong-list');
  document.getElementById('wrong-count').textContent=wrongCache.length||'';
  document.getElementById('redo-btn').hidden=!wrongCache.length;
  document.getElementById('wrong-clear').hidden=!wrongCache.length;
  if(!wrongCache.length){box.textContent='答错的题会收在这里。';return;}
  var list=learningElement('ul',null,'learning-list');
  wrongCache.slice(0,8).forEach(function(w){
    var row=learningElement('li');
    var info=[w.noteTitle,w.kp,'答错 '+(w.wrong||1)+' 次'].filter(Boolean).join(' · ');
    row.append(learningElement('strong',w.stem),learningElement('span',info,'wrong-meta'));list.append(row);
  });box.replaceChildren(list);
}
function loadWrongBook(){
  var uid=getUid(), request=practiceRequest;
  return api('/api/ai/wrongbook?uid='+encodeURIComponent(uid)).then(function(d){
    if(practiceRequest!==request||getUid()!==uid)return;
    wrongCache=d.items||[];renderWrongBook();
  }).catch(function(){
    if(practiceRequest!==request||getUid()!==uid)return;
    var box=document.getElementById('wrong-list');
    box.replaceChildren(learningElement('p','错题没有加载出来。'),learningButton('重试',loadWrongBook));
  });
}
function clearWrong(){
  showDialog('清空错题本','清空后无法恢复。',[{t:'取消',c:'d-cancel'},{t:'清空',c:'d-ok',fn:function(){
    studyPost('/api/ai/wrongbook/clear',{uid:getUid()}).then(function(){closeDialog();wrongCache=[];renderWrongBook();toast('错题本已清空');}).catch(function(e){toast(e.message);});
  }}]);
}
function practiceScroll(){
  var session=document.getElementById('practice-session');
  session.scrollIntoView({behavior:reducedMotion.matches?'auto':'smooth',block:'start'});
}
function hidePracticeSession(){
  document.getElementById('practice-session').hidden=true;
  document.getElementById('quiz-progress').hidden=true;
  document.getElementById('tutor-quiz').replaceChildren();
}
function setQuizBusy(busy){
  quizBusy=busy;
  ['gen-quiz-btn','redo-btn','practice-note'].forEach(function(id){document.getElementById(id).disabled=busy;});
}
function quizOrigin(response){
  if(response.source==='redo')return '来源：错题本';
  if(response.source==='ai')return '来源：AI 根据笔记生成 · 交卷后可核对原文';
  if(response.source!=='note')return '题目来源未标明';
  return response.quality?.reasons?.includes('model_unavailable')
    ?'来源：笔记规则题 · AI 暂不可用'
    :'来源：笔记规则题 · AI 生成的题目未通过检查';
}
function chooseAnotherNote(){
  hidePracticeSession();
  var select=document.getElementById('practice-note');
  if(select.options.length>1){select.focus();return;}
  showPage('page-home');
}
async function requestQuiz(mode){
  if(quizBusy)return;
  if(quizState&&!quizState.graded){
    showDialog('开始另一组练习？','当前练习还没提交，开始新的一组后不会保留作答。',[
      {t:'继续答题',c:'d-cancel'},{t:'开始新练习',c:'d-ok',fn:function(){closeDialog();quizState=null;requestQuiz(mode);}}
    ]);return;
  }
  var noteId=document.getElementById('practice-note').value;
  if(mode==='note'&&!noteId){toast('先选一份笔记');return;}
  var uid=getUid(), box=document.getElementById('tutor-quiz');
  setQuizBusy(true);
  document.getElementById('practice-session').hidden=false;
  document.getElementById('quiz-progress').hidden=true;
  box.replaceChildren(learningElement('p',mode==='redo'?'正在整理错题…':'正在为这份笔记出题…'));
  practiceScroll();
  try{
    var response=await studyPost(mode==='redo'?'/api/ai/quiz/redo':'/api/ai/quiz/generate',mode==='redo'?{uid:uid}:{uid:uid,noteId:noteId});
    if(uid!==getUid())return;
    if(response.reason==='no_material'){
      quizState=null;
      var canSwitch=document.getElementById('practice-note').options.length>1;
      box.replaceChildren(learningElement('p',response.message),learningButton(canSwitch?'换一份笔记':'去笔记市场',chooseAnotherNote));
      return;
    }
    if(!response.ok||!response.questions?.length)throw new Error(response.error||'没有生成可用的题目。');
    quizState={id:response.quizId,title:mode==='redo'?'重做错题':response.noteTitle,mode:mode,questions:response.questions,answers:{},index:0,graded:false};
    document.getElementById('quiz-source').textContent=quizState.title||'当前练习';
    document.getElementById('quiz-origin').textContent=quizOrigin(response);
    document.getElementById('quiz-progress').hidden=false;
    renderQuestion(false);
  }catch(e){
    if(uid!==getUid())return;
    var message=e.message;
    if(message.includes('错题本是空的'))message='没有可以重做的错题。';
    if(message.includes('还没有已购买的笔记'))message='这份笔记暂时不能出题，请换一份。';
    box.replaceChildren(learningElement('p',message),learningButton('重试',function(){requestQuiz(mode);}));
  }finally{setQuizBusy(false);}
}
function genQuiz(){requestQuiz('note');}
function redoWrong(){requestQuiz('redo');}
function questionInfo(q){return [q.type==='choice'?'选择题':q.grade==='calc'?'计算题':'简答题',q.kp].filter(Boolean).join(' · ');}
function renderQuestion(focus){
  var q=quizState.questions[quizState.index], box=document.getElementById('tutor-quiz');
  var total=quizState.questions.length, step=quizState.index+1;
  document.getElementById('qp-pos').textContent='第 '+step+' / '+total+' 题';
  var progress=document.getElementById('qp-fill');progress.max=total;progress.value=step;
  var form=learningElement('fieldset',null,'practice-question');
  form.append(learningElement('legend',q.stem),learningElement('p',questionInfo(q),'question-meta'));
  if(q.type==='choice'){
    q.options.forEach(function(option){
      var label=learningElement('label',null,'question-option'), input=document.createElement('input');
      input.type='radio';input.name='practice-choice';input.value=option.charAt(0);
      input.checked=quizState.answers[q.id]===input.value;
      input.onchange=function(){quizState.answers[q.id]=input.value;};
      label.append(input,learningElement('span',option));form.append(label);
    });
  }else{
    var answer=learningElement('textarea',null,'question-answer');answer.setAttribute('aria-label','你的答案');
    answer.placeholder=q.grade==='calc'?'填写最终数值，例如 2、0.5 或 1/2':'在这里作答';answer.value=quizState.answers[q.id]||'';
    answer.oninput=function(){quizState.answers[q.id]=answer.value.trim();};form.append(answer);
  }
  var nav=learningElement('div',null,'learning-actions');
  if(step>1)nav.append(learningButton('上一题',function(){quizState.index--;renderQuestion(true);},'text-action'));
  if(step<total)nav.append(learningButton('下一题',function(){quizState.index++;renderQuestion(true);},'solid-button'));
  else nav.append(learningButton('提交答案',function(e){submitQuiz(e.currentTarget);},'solid-button'));
  box.replaceChildren(form,nav);
  if(focus){var legend=form.firstElementChild;legend.tabIndex=-1;legend.focus({preventScroll:true});}
}
async function submitQuiz(button){
  if(quizBusy||!quizState||quizState.graded)return;
  var unanswered=quizState.questions.findIndex(function(q){return !quizState.answers[q.id];});
  if(unanswered!==-1){quizState.index=unanswered;renderQuestion(true);toast('还有题没答，答完再提交');return;}
  var uid=getUid(), state=quizState;
  setQuizBusy(true);button.disabled=true;button.textContent='正在评阅…';
  try{
    var response=await studyPost('/api/ai/quiz/grade',{uid:uid,quizId:state.id,answers:state.answers});
    if(uid!==getUid()||state!==quizState)return;
    quizState.graded=true;
    renderQuizResult(response);
    loadTutor();
  }catch(e){button.disabled=false;button.textContent='提交答案';toast(e.message);}
  finally{setQuizBusy(false);}
}
function renderQuizResult(response){
  var results=new Map(response.results.map(function(r){return [r.qid,r];}));
  var correct=response.results.filter(function(r){return r.correct;}).length;
  var box=document.getElementById('tutor-quiz'), result=learningElement('div',null,'practice-result');
  document.getElementById('qp-pos').textContent='已提交';
  var review=response.results.filter(function(r){return r.correct===null;}).length;
  var graded=response.results.length-review;
  result.append(learningElement('strong',graded?'答对 '+correct+' / '+graded+' 题':'本组请对照参考答案自查'));
  if(review)result.append(learningElement('p',review+' 题需自行核对，不计入正确率和错题本。'));
  if(response.coinReward)result.append(learningElement('p','获得 '+response.coinReward+' 铜板，已计入账户。'));
  var list=learningElement('ol',null,'learning-list practice-result-list');
  quizState.questions.forEach(function(q){
    var r=results.get(q.id);if(!r)return;
    var item=learningElement('li',null,'practice-question'), feedback=learningElement('div',null,'question-feedback');
    item.append(learningElement('p',questionInfo(q),'question-meta'),learningElement('h3',q.stem));
    if(r.correct===null)feedback.append(learningElement('strong','请自查'));
    else feedback.append(learningElement('strong',r.correct?'答对':'答错',r.correct?'correct':'incorrect'));
    if(!r.correct&&r.reasonText&&q.type!=='choice')feedback.append(learningElement('p',r.reasonText));
    var option=function(v){return q.options?.find(function(o){return o.charAt(0)===String(v).charAt(0).toUpperCase();})||v;};
    feedback.append(learningElement('p','你的答案：'+option(quizState.answers[q.id])));
    if(r.correctAnswer)feedback.append(learningElement('p','参考答案：'+option(r.correctAnswer)));
    if(r.explanation&&r.explanation!==r.correctAnswer)feedback.append(learningElement('p',r.explanation));
    if(r.evidence)feedback.append(learningElement('p','笔记原文：'+r.evidence));
    item.append(feedback);list.append(item);
  });
  var nav=learningElement('div',null,'learning-actions');
  nav.append(learningButton('结束练习',function(){quizState=null;hidePracticeSession();document.getElementById('gen-quiz-btn').focus();}));
  box.replaceChildren(result,list,nav);practiceScroll();
}
