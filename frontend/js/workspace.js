/* 工作台导航、配色与未接入的功能入口。 */
var pageNames={
  'page-workspace':['工作台','workspace'], 'page-library':['资料库','library'],
  'page-practice':['练习与答疑','practice'], 'page-home':['笔记市场','market'],
  'page-settings':['AI 设置','settings'], 'page-publish':['发布笔记','publish'],
  'page-me':['我的账户','account'], 'page-msg':['消息','messages'],
  'page-tutor':['原版练习','legacy-practice'], 'page-detail':['笔记详情','note'],
  'page-chat':['私信'], 'page-users':['同学'], 'page-groups':['学习小组'],
  'page-shop':['积分兑换'], 'page-shop-detail':['商品详情']
};
var entryContent={
  upload:['添加资料','预留笔记、课件和试卷的上传入口。这版不接收文件，也不保存内容。'],
  classify:['分类建议','后续可让模型建议课程、章节、类型和年份。以你确认的分类为准。'],
  quiz:['基于资料出题','后续从资料库选择一份文件出题。这版未接通，已有的笔记练习仍可从原版入口打开。'],
  ask:['围绕资料答疑','这里预留按课件内容回答、查看原页依据的入口。暂不能提交问题。'],
  managed:['知光内置模型','这版不提供内置模型或付费服务，也不会产生费用。'],
  personal:['接入自己的 API','这版不接收 API Key，不会发送你的资料到模型服务商。'],
  polish:['AI 润色简介','这版先保留入口。你可以直接编辑简介后发布。']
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
  var token=id==='page-detail'&&curNoteId?'note/'+encodeURIComponent(curNoteId):entry[1];
  if(syncHash!==false&&token&&location.hash.slice(1)!==token)history.pushState(null,'','#'+token);
}
function openView(id){
  if(['page-me','page-msg','page-tutor'].includes(id)&&!requireAccount())return;
  showPage(id);
  document.getElementById('main-content').focus({preventScroll:true});
}
function readRoute(){
  var token=location.hash.slice(1);
  if(/^note\/[\w-]+$/.test(token)){goDetail(token.slice(5));return;}
  var id=Object.keys(pageNames).find(function(k){return pageNames[k][1]===token&&k!=='page-detail';})||'page-workspace';
  if(['page-me','page-msg','page-tutor'].includes(id)&&!isSignedIn()){showPage('page-workspace',false);ensureLogin();return;}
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
  if(button.hasAttribute('data-close-login')){document.getElementById('login-mask').style.display='none';return;}
  if(button.id==='top-account'){if(requireAccount())openView('page-me');return;}
  if(button.id==='theme-toggle'){
    var theme=document.documentElement.dataset.theme==='dark'?'light':'dark';
    applyTheme(theme);localStorage.setItem('lux_theme',theme);
  }
});
window.addEventListener('hashchange',readRoute);
document.addEventListener('keydown',function(e){
  if(e.key!=='Escape')return;
  var login=document.getElementById('login-mask');
  if(login.style.display==='flex')login.style.display='none';
  else if(document.getElementById('mask').classList.contains('on'))closeDialog();
});
applyTheme(localStorage.getItem('lux_theme')||'light');
updateAccountLabel();
if(isSignedIn())refreshMeThen(function(){updateAccountLabel();refreshBadge();});
readRoute();
