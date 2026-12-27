/* ================= 身份 ================= */
var UID_KEY='uid_v1', NICK_KEY='nick_v1';
function getUid(){
  var u=localStorage.getItem(UID_KEY);
  if(!u){u='u'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);
    localStorage.setItem(UID_KEY,u);}
  return u;
}
function getNick(){return localStorage.getItem(NICK_KEY)||'';}
function setNick(n){localStorage.setItem(NICK_KEY,n);}

/* ---------- 登录（账号+密码为主，手机号验证码备用） ---------- */
var lgTimer=null, lgPending=null, lgOldUid='', pendingOldUid='';
function lgTip(t){document.getElementById('lg-tip').textContent=t||'';}
function lgTipPh(t){document.getElementById('lg-tip-ph').textContent=t||'';}
function lgTip2(t){document.getElementById('lg-tip2').textContent=t||'';}
var authResize=null;
function lgSwitch(m){
  if(m==='pwd'||m==='reset')authMode(false);
  var overlay=document.getElementById('login-mask');
  var panes=overlay.querySelector('.auth-panes');
  var start=panes.getBoundingClientRect().height;
  if(authResize)authResize.cancel();
  panes.querySelectorAll('.auth-pane').forEach(function(pane){pane.hidden=pane.id!=='lg-pane-'+m;});
  var toggle=document.getElementById('lg-sw');
  toggle.textContent=(m==='phone')?'‹ 用账号密码登录':'用手机号验证码登录 ›';
  toggle.onclick=function(){lgSwitch(m==='phone'?'pwd':'phone');};
  lgTip('');lgTipPh('');lgTip2('');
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
  var old=lgOldUid;
  localStorage.setItem(UID_KEY,r.uid);
  if(r.nickName)setNick(r.nickName);
  setOverlay('login-mask',false);
  updateAccountLabel();
  if(document.getElementById('page-workspace').classList.contains('on')){loadStudyLight();Lux.plans()}
  if(isNew)toast('账号已创建');
  Lux.mount(document.querySelector('.page.on').id);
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
  lgOldUid=pendingOldUid||localStorage.getItem(UID_KEY)||'';
  const registering=document.getElementById('auth-submit').dataset.mode==='register';
  const submit=document.getElementById('auth-submit');if(submit.disabled)return;submit.disabled=true;
  api(registering?'/api/auth/register':'/api/auth/pwd',{method:'POST',body:JSON.stringify({name:nm,pwd:pw})})
    .then(r=>{document.getElementById('lg-pwd').value='';if(!registering)return _lgAfterLogin(r,false);
      lgPending=r;document.getElementById('rec-code').textContent=r.recover;lgSwitch('rec');})
    .catch(e=>lgTip(e.message||'请稍后重试')).finally(()=>submit.disabled=false);
}
function authMode(register){
  const b=document.getElementById('auth-submit');b.dataset.mode=register?'register':'login';b.textContent=register?'创建账号':'登录';
  document.getElementById('login-heading').textContent=register?'注册知光':'登录知光';
  document.getElementById('auth-mode').textContent=register?'已有账号？去登录':'还没有账号？注册';
  document.getElementById('lg-pwd').autocomplete=register?'new-password':'current-password';lgTip('');
}
function lgRecDone(){
  if(!lgPending){lgSwitch('pwd');return;}
  var r=lgPending;lgPending=null;
  document.getElementById('rec-code').textContent='';_lgAfterLogin(r,true);Lux.welcome();
}
function doReset(){
  var nm=(document.getElementById('rs-name').value||'').trim();
  var rc=(document.getElementById('rs-rec').value||'').trim().toUpperCase();
  var pw=document.getElementById('rs-pwd').value||'';
  if(!nm||rc.length<8||pw.length<6){lgTip2('请把昵称、8 位恢复码、新密码填完整');return;}
  lgTip2('');
  api('/api/auth/reset',{method:'POST',body:JSON.stringify({name:nm,rec:rc,pwd:pw})})
    .then(function(){toast('密码已重置，请用新密码登录');document.getElementById('rs-rec').value='';document.getElementById('rs-pwd').value='';lgSwitch('pwd');})
    .catch(function(e){lgTip2(e.message||'重置失败');});
}
/* ---------- 手机号验证码登录（备用） ---------- */
function sendLoginCode(){
  var ph=(document.getElementById('lg-phone').value||'').replace(/\D/g,'');
  if(!/^1[3-9]\d{9}$/.test(ph)){lgTipPh('请输入正确的 11 位手机号');return;}
  lgTipPh('');
  var btn=document.getElementById('lg-send');btn.disabled=true;
  api('/api/auth/code',{method:'POST',body:JSON.stringify({phone:ph})}).then(function(r){
    toast(r.dev?'开发模式：验证码已写入服务器日志（journalctl -u notes -n 20 查看）':'验证码已发送，注意查收');
    var n=60;btn.textContent=n+'s 后重发';
    lgTimer=setInterval(function(){n--;btn.textContent=n+'s 后重发';
      if(n<=0){clearInterval(lgTimer);btn.disabled=false;btn.textContent='获取验证码';}},1000);
  }).catch(function(e){lgTipPh(e.message||'发送失败');btn.disabled=false;});
}
function doLogin(){
  var ph=(document.getElementById('lg-phone').value||'').replace(/\D/g,'');
  var cd=(document.getElementById('lg-code').value||'').replace(/\D/g,'');
  if(!/^1[3-9]\d{9}$/.test(ph)){lgTipPh('请输入正确的手机号');return;}
  if(cd.length<6){lgTipPh('请输入 6 位验证码');return;}
  lgTipPh('');
  var old=localStorage.getItem(UID_KEY);old=(old&&old.indexOf('u')===0)?old:'';
  lgOldUid=old;
  var after=function(x){
    setOverlay('login-mask',false);
    toast(x.bound?'绑定成功，历史数据已保留':(x.isNew?'账号创建成功，欢迎加入！':'欢迎回来！'));
    refreshMeThen(function(){renderHome();});
  };
  var loginFlow=function(){
    api('/api/auth/login',{method:'POST',body:JSON.stringify({phone:ph,code:cd})}).then(function(r){
      _lgAfterLogin(r,r.isNew);
    }).catch(function(e){lgTipPh(e.message||'登录失败');});
  };
  if(old){
    // 本机有旧数据：先尝试绑定到手机号；手机号已有账号则改走登录
    api('/api/auth/bind',{method:'POST',body:JSON.stringify({uid:old,phone:ph,code:cd})})
      .then(function(){after({bound:true});})
      .catch(function(e){
        if(e.message&&e.message.indexOf('已绑定其他账号')>=0){lgTipPh('该手机号已有账号，正在为你切换…');loginFlow();}
        else lgTipPh(e.message||'绑定失败');
      });
    return;
  }
  loginFlow();
}
function ensureLogin(){
  var u=localStorage.getItem(UID_KEY);
  if(u&&u.indexOf('p')===0)return;            // 已登录（真账号）
  if(u&&u.indexOf('u')===0)pendingOldUid=u;   // ★ 暂存旧本机账号：登录/注册成功后自动合并数据
  if(u){localStorage.removeItem(UID_KEY);localStorage.removeItem(NICK_KEY);}  // 清掉旧模拟账号
  const pwd=document.getElementById('lg-pwd');pwd.type='password';pwd.value='';document.getElementById('pwd-toggle').textContent='显示密码';lgSwitch('pwd');
  setOverlay('login-mask',true);
  document.getElementById('lg-name').focus({preventScroll:true});
}

/* ================= 云端 API ================= */
function api(path,opt){
  opt=opt||{};
  if(opt.body)opt.headers={'Content-Type':'application/json'};
  return fetch(path,opt).then(async function(r){
    var d=await r.json();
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
