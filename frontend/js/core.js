/* ================= 身份 ================= */
var UID_KEY='uid_v1', NICK_KEY='nick_v1';
function getUid(){
  if(signedUid)return signedUid;
  var u=localStorage.getItem(UID_KEY);
  if(!u){u='u'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
    localStorage.setItem(UID_KEY,u);}
  return u;
}
function getNick(){return localStorage.getItem(NICK_KEY)||'';}
function setNick(n){localStorage.setItem(NICK_KEY,n);}

/* 只有服务端会话可以确认登录，浏览器只保存界面偏好与显示缓存。 */
let signedUid='', authRevision=0;

const questions={book:'你最想重读的一本书是什么？',place:'你想再去一次的地方是哪里？',hobby:'你小时候最喜欢的活动是什么？',dish:'你最难忘的一道菜是什么？',dream:'你小时候最想从事什么职业？'};
function securityFields(){
  const options=Object.entries(questions).map(([id,q])=>`<option value="${id}">${q}</option>`).join('');
  return `<fieldset class="security-fields"><legend>密码找回 · 两道密保问题</legend><p>请记住注册昵称、问题和答案，两题顺序不限。答案至少 3 个字符，避免使用公开信息。</p>${[1,2].map(i=>`<select aria-label="密保问题 ${i}"><option value="">选择问题 ${i}</option>${options}</select><input type="password" autocomplete="off" aria-label="密保答案 ${i}" placeholder="答案 ${i}" maxlength="80">`).join('')}</fieldset>`;
}
function securityValues(root){
  const inputs=root.querySelectorAll('input');
  const pairs=Array.from(root.querySelectorAll('select'),(el,i)=>({question:el.value,answer:inputs[i].value.trim()}));
  if(pairs.some(x=>!x.question||x.answer.length<3)||pairs[0].question===pairs[1].question||pairs[0].answer===pairs[1].answer)throw Error('请选择两个不同问题，答案至少 3 个字符且不能相同');
  return pairs;
}
const newSecurity=document.getElementById('new-security'),resetSecurity=document.getElementById('reset-security');
newSecurity.innerHTML=resetSecurity.innerHTML=securityFields();
document.getElementById('legacy-reset').onchange=function(){resetSecurity.hidden=this.checked;document.getElementById('rs-rec').hidden=!this.checked};
document.getElementById('set-security').onclick=()=>{
  showDialog('设置密保','保存后，旧密保或恢复码将失效。',[{t:'取消',c:'d-cancel'},{t:'保存',c:'d-ok',fn:async function(){
    const form=document.getElementById('security-editor');if(this.disabled)return;this.disabled=true;
    try{const answers=securityValues(form.querySelector('fieldset')),pwd=form.querySelector('#security-pwd').value;
      await api('/api/v1/account/recovery',{method:'POST',body:JSON.stringify({pwd,answers})});if(form.isConnected)closeDialog();toast('密保已更新');
    }catch(e){form.querySelector('[role=alert]').textContent=e.message}finally{this.disabled=false}
  }}],`<div id="security-editor"><input type="password" autocomplete="current-password" id="security-pwd" aria-label="当前密码" placeholder="当前密码" maxlength="32">${securityFields()}<div role="alert" class="auth-error"></div></div>`);
};
function lgTip(t){document.getElementById('lg-tip').textContent=t||'';}
function lgTip2(t){document.getElementById('lg-tip2').textContent=t||'';}
var authResize=null;
function lgSwitch(m){
  if(m==='pwd'||m==='reset')authMode(false);
  var overlay=document.getElementById('login-mask');
  var panes=overlay.querySelector('.auth-panes');
  var start=panes.getBoundingClientRect().height;
  if(authResize)authResize.cancel();
  panes.querySelectorAll('.auth-pane').forEach(function(pane){pane.hidden=pane.id!=='lg-pane-'+m;});
  lgTip('');lgTip2('');
  if(m==='reset'){document.getElementById('login-heading').textContent='找回密码';document.getElementById('rs-name').value=document.getElementById('lg-name').value}
  if(overlay.classList.contains('on')){
    var end=panes.getBoundingClientRect().height;
    if(!reducedMotion.matches&&start!==end&&panes.animate){
      authResize=panes.animate([{height:start+'px',overflow:'clip'},{height:end+'px',overflow:'clip'}],{duration:290,easing:'cubic-bezier(.22,1,.36,1)'});
    }
    var target=panes.querySelector('.auth-pane:not([hidden]) input,.auth-pane:not([hidden]) button');
    if(target)target.focus({preventScroll:true});
  }
}
function _lgAfterLogin(r,isNew){
  authRevision++;signedUid=r.uid;lastUnread=null;
  localStorage.setItem(UID_KEY,r.uid);
  if(r.nickName)setNick(r.nickName);
  setOverlay('login-mask',false);
  updateAccountLabel();
  if(document.getElementById('page-workspace').classList.contains('on')){loadStudyLight();Lux.plans()}
  if(isNew)toast('账号已创建');
  if(!visualRouteReady){readRoute();visualRouteReady=true}else Lux.mount(document.querySelector('.page.on').id);
  refreshMeThen(function(){
    refreshBadge();
    if(document.getElementById('page-home').classList.contains('on'))renderHome();
    if(document.getElementById('page-detail').classList.contains('on')&&curNoteId)goDetail(curNoteId);
  });
}
function doPwdLogin(){
  var nm=(document.getElementById('lg-name').value||'').trim();
  var pw=document.getElementById('lg-pwd').value||'';
  if(nm.length<2){lgTip('昵称至少 2 个字');return;}
  if(pw.length<6){lgTip('密码至少 6 位');return;}
  lgTip('');

  const registering=document.getElementById('auth-submit').dataset.mode==='register';
  const body={name:nm,pwd:pw,remember:document.getElementById('remember-login').checked};
  if(registering)try{body.answers=securityValues(newSecurity)}catch(e){return lgTip(e.message)}
  const submit=document.getElementById('auth-submit');if(submit.disabled)return;submit.disabled=true;
  api(registering?'/api/auth/register':'/api/auth/pwd',{method:'POST',body:JSON.stringify(body)})
    .then(r=>{document.getElementById('lg-pwd').value='';if(!registering)return _lgAfterLogin(r,false);
      newSecurity.innerHTML=securityFields();_lgAfterLogin(r,true);Lux.welcome();})
    .catch(e=>lgTip(e.message||'请稍后重试')).finally(()=>submit.disabled=false);
}
function authMode(register){
  newSecurity.hidden=!register;
  const b=document.getElementById('auth-submit');b.dataset.mode=register?'register':'login';b.textContent=register?'创建账号':'登录';
  document.getElementById('login-heading').textContent=register?'注册知光':'登录知光';
  document.getElementById('auth-mode').textContent=register?'已有账号？去登录':'还没有账号？注册';
  document.getElementById('lg-pwd').autocomplete=register?'new-password':'current-password';lgTip('');
}
async function doReset(){
  const name=document.getElementById('rs-name').value.trim(),pwd=document.getElementById('rs-pwd').value;
  const button=document.querySelector('#lg-pane-reset .primary');if(button.disabled)return;
  try{
    if(!name||pwd.length<6)throw Error('请填写注册昵称和至少 6 位新密码');
    const body={name,pwd};if(resetSecurity.hidden)body.rec=document.getElementById('rs-rec').value;else body.answers=securityValues(resetSecurity);
    button.disabled=true;await api('/api/auth/reset',{method:'POST',body:JSON.stringify(body)});
    document.getElementById('lg-name').value=name;document.getElementById('lg-pwd').value='';
    document.getElementById('rs-rec').value=document.getElementById('rs-pwd').value='';resetSecurity.innerHTML=securityFields();lgSwitch('pwd');lgTip('密码已重置，请用新密码登录');
  }catch(e){lgTip2(e.message)}finally{button.disabled=false}
}
function ensureLogin(){
  if(isSignedIn())return;
  const pwd=document.getElementById('lg-pwd');pwd.type='password';pwd.value='';document.getElementById('pwd-toggle').textContent='显示密码';lgSwitch('pwd');
  setOverlay('login-mask',true);
  document.getElementById('lg-name').focus({preventScroll:true});
}

/* ================= 云端 API ================= */
function api(path,opt){
  const revision=authRevision;
  opt=opt||{};
  if(opt.body)opt.headers={'Content-Type':'application/json'};
  return fetch(path,opt).then(async function(r){
    var d=await r.json();
    if(r.status===401&&signedUid&&revision===authRevision){signedUid='';authRevision++;localStorage.removeItem(UID_KEY);localStorage.removeItem(NICK_KEY);updateAccountLabel();ensureLogin()}
    if(!r.ok||d.error)throw new Error(d.error||(typeof d.detail==='string'?d.detail:'请求失败（'+r.status+'）'));
    return d;
  });
}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
var FEE_RATE=0.04, curType='sell', curNoteId=null, notesCache=[], meCache=null;
var SUBJ_ICON={'数学':'📐','英语':'🔤','计算机':'💻','物理':'🧲','化学':'🧪','经济':'📊','管理':'📁','其他':'📒'};
function subjIcon(s){return SUBJ_ICON[s]||'📒';}
var SUBJ_COLOR={'数学':['#e8f0fe','#2563eb'],'英语':['#fff2e8','#d46b08'],'计算机':['#e8f8ef','#06ad56'],
  '物理':['#f3e8ff','#7c3aed'],'化学':['#e6fffb','#08979c'],'经济':['#fff7e6','#d48806'],
  '管理':['#fff0f6','#c41d7f'],'其他':['#f2f3f5','#7a8194']};
function subjThumb(s){
  var c=SUBJ_COLOR[s]||SUBJ_COLOR['其他'];
  return '<div class="thumb" style="background:'+c[0]+';color:'+c[1]+';flex-direction:column;gap:2px">'+
    '<span style="font-size:19px;font-weight:700">'+esc(s)+'</span>'+
    '<span style="font-size:10px;opacity:.65">笔记</span></div>';
}

/* ================= 页面切换 ================= */
var visualRouteReady=false;
function showPage(id, syncHash, focusMain){
  var view=document.getElementById(id);
  if(!view||!view.classList.contains('page'))return;
  finishVisualChange();
  var alreadyActive=view.classList.contains('on');
  function commit(fallback){
    document.querySelectorAll('.page').forEach(function(p){
      p.classList.toggle('on',p===view);
      if(!alreadyActive)p.classList.toggle('route-fallback',p===view&&fallback===true);
    });
    if(typeof updateView==='function')updateView(id,syncHash);
    if(!alreadyActive)window.scrollTo(0,0);
    if(focusMain)document.getElementById('main-content').focus({preventScroll:true});
    if(id==='page-workspace'){loadStudyLight();Lux.plans()}
    if(id==='page-home')renderHome({entering:!alreadyActive});
    if(id==='page-me')renderMe();
    if(id==='page-msg')renderMsgPage();
    if(id==='page-users')renderUsers();
    if(id==='page-tutor')loadTutor();
    if(id==='page-groups')loadGroups();
    if(id==='page-shop'){renderShop();if(isSignedIn())renderOrders();}
    Lux.mount(id);
    if(id!=='page-chat')clearInterval(chatTimer);
  }
  if(!alreadyActive&&(syncHash!==false||visualRouteReady))changeWithMotion('route',commit);
  else commit();
}
function goTab(el){showPage(el.dataset.p);}
