/* 工作台导航、配色与未接入的功能入口。 */
var pageNames={
  'page-workspace':['工作台','workspace'], 'page-library':['资料库','library'],
  'page-practice':['练习与答疑','practice'], 'page-home':['笔记市场','market'],
  'page-settings':['AI 设置','settings'], 'page-publish':['发布笔记','publish'],
  'page-me':['我的账户','account'], 'page-msg':['消息','messages'],
  'page-tutor':['笔记练习','legacy-practice'], 'page-detail':['笔记详情','note'],
  'page-chat':['私信'], 'page-users':['同学'], 'page-groups':['学习小组','groups'],
  'page-shop':['积分兑换'], 'page-shop-detail':['商品详情']
};
var entryContent={
  upload:['添加资料','文件上传还没开放，暂时不能把资料存在这里。'],
  classify:['分类建议','暂时不能自动分类。开放后，系统会推荐课程和章节，你可以改完再保存。'],
  quiz:['按资料出题','暂时不能用课件或试卷出题。现在可以在「笔记练习」里做题。'],
  ask:['资料答疑','暂时不能提交问题。开放后，回答会标出对应的课件页码。'],
  managed:['知光模型','知光模型还没开放，也不会收费。'],
  personal:['接入自己的 API','暂时不能接入自己的模型。这里不收 API Key，也不会发送你的资料。'],
  polish:['AI 润色简介','润色暂未开放。你可以直接编辑简介再发布。']
};
function uiIcon(name){return '<svg class="icon" aria-hidden="true"><use href="/assets/icons.svg#'+name+'"/></svg>';}
function isSignedIn(){return (localStorage.getItem(UID_KEY)||'').startsWith('p');}
function requireAccount(){if(isSignedIn())return true;ensureLogin();return false;}
function updateAccountLabel(){document.getElementById('top-who').textContent=isSignedIn()?(getNick()||'我的账户'):'登录';}
function showTool(key){
  var entry=entryContent[key];if(!entry)return;
  document.getElementById('entry-title').textContent=entry[0];
  document.getElementById('entry-description').textContent=entry[1];
  document.getElementById('entry-dialog').showModal();
}
function updateView(id,syncHash){
  var entry=pageNames[id]||['知光'];
  var parent={'page-detail':'page-home','page-publish':'page-home','page-tutor':'page-practice','page-chat':'page-msg'}[id]||id;
  document.getElementById('view-name').textContent=entry[0];
  document.title=entry[0]+' · 知光 LuxLearn';
  document.querySelectorAll('.nav-link').forEach(function(b){if(b.dataset.view===parent)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
  updateMobileView(id,entry[0]);
  var token=id==='page-detail'&&curNoteId?'note/'+encodeURIComponent(curNoteId):entry[1];
  if(syncHash!==false&&token&&location.hash.slice(1)!==token)history.pushState(null,'','#'+token);
}
function openView(id){
  if(['page-me','page-msg','page-tutor'].includes(id)&&!requireAccount())return;
  showPage(id,undefined,true);
}
function readRoute(){
  var token=location.hash.slice(1);
  if(/^note\/[\w-]+$/.test(token)){goDetail(token.slice(5));return;}
  var id=Object.keys(pageNames).find(function(k){return pageNames[k][1]===token&&k!=='page-detail';})||defaultView();
  if(['page-me','page-msg','page-tutor'].includes(id)&&!isSignedIn()){showPage(defaultView(),false);ensureLogin();return;}
  showPage(id,false);
}
function applyTheme(value){
  var dark=value==='dark';
  document.documentElement.dataset.theme=dark?'dark':'light';
  document.querySelector('.wordmark img').src='/assets/assets/luxlearn-logo-'+(dark?'dark':'light')+'.svg';
  var toggle=document.getElementById('theme-toggle');
  toggle.innerHTML=uiIcon(dark?'sun':'moon');toggle.setAttribute('aria-label',dark?'切换到浅色主题':'切换到深色主题');
}
document.addEventListener('click',function(e){
  var button=e.target.closest('button');if(!button)return;
  if(button.dataset.view){openView(button.dataset.view);return;}
  if(button.dataset.tool){showTool(button.dataset.tool);return;}
  if(button.dataset.note){goDetail(decodeURIComponent(button.dataset.note));return;}
  if(button.hasAttribute('data-retry-market')){renderHome();return;}
  if(button.hasAttribute('data-close-login')){setOverlay('login-mask',false);return;}
  if(button.id==='top-account'){if(requireAccount())openView('page-me');return;}
  if(button.id==='theme-toggle'){
    finishVisualChange();
    var theme=document.documentElement.dataset.theme==='dark'?'light':'dark';
    changeWithMotion('theme',function(){applyTheme(theme);localStorage.setItem('lux_theme',theme);},button);
  }
});
window.addEventListener('hashchange',readRoute);
mobileLayout.addEventListener('change',function(){
  if(!mobileLayout.matches&&curSort==='hot'){
    var all=document.querySelector('#chips .chip');
    if(document.getElementById('page-home').classList.contains('on'))setFilter(all);
    else{
      curSort='latest';
      document.querySelectorAll('#chips .chip').forEach(function(c){c.classList.toggle('on',c===all);c.setAttribute('aria-pressed',String(c===all));});
    }
  }
  if(!location.hash)readRoute();else if(document.getElementById('page-home').classList.contains('on'))renderHome();
});
document.addEventListener('keydown',function(e){
  if(document.getElementById('entry-dialog').open)return;
  var overlay=document.querySelector('#login-mask.on')||document.querySelector('#mask.on');
  if(!overlay)return;
  if(e.key==='Tab')keepOverlayFocus(e,overlay);
  if(e.key==='Escape'){e.preventDefault();setOverlay(overlay.id,false);}
});
applyTheme(localStorage.getItem('lux_theme')||'light');
updateAccountLabel();
if(isSignedIn())refreshMeThen(function(){updateAccountLabel();refreshBadge();});
readRoute();
visualRouteReady=true;
