/* 工作台导航、配色与工具入口。 */
var pageNames={
  'page-workspace':['工作台','workspace'], 'page-library':['资料库','library'],
  'page-practice':['练习中心','practice'], 'page-home':['笔记市场','market'],
  'page-settings':['外观与 AI','settings'], 'page-publish':['发布笔记','publish'],
  'page-me':['我的账户','account'], 'page-msg':['消息','messages'],
  'page-tutor':['笔记练习','legacy-practice'], 'page-detail':['笔记详情','note'],
  'page-chat':['私信'], 'page-users':['同学'], 'page-groups':['学习小组','groups'],
  'page-shop':['铜板购','shop'], 'page-shop-detail':['商品详情','product']
};
function uiIcon(name){return '<svg class="icon" aria-hidden="true"><use href="/assets/icons.svg?v=328a9aa655#'+name+'"/></svg>';}
function isSignedIn(){return (localStorage.getItem(UID_KEY)||'').startsWith('p');}
function requireAccount(){if(isSignedIn())return true;ensureLogin();return false;}
function updateAccountLabel(){document.getElementById('top-who').textContent=isSignedIn()?(getNick()||'我的账户'):'登录';}
function showTool(key){if(key==='polish')return Lux.polish(); openView('page-library');}
function updateView(id,syncHash){
  var entry=pageNames[id]||['知光'];
  var parent={'page-shop-detail':'page-shop','page-detail':'page-home','page-publish':'page-home','page-tutor':'page-practice','page-chat':'page-msg'}[id]||id;
  document.getElementById('view-name').textContent=entry[0];
  document.title=entry[0]+' · 知光 LuxLearn';
  document.querySelectorAll('.nav-link').forEach(function(b){if(b.dataset.view===parent)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});
  updateMobileView(id,entry[0]);
  var token=id==='page-shop-detail'?'product/'+window.luxProduct:id==='page-detail'&&curNoteId?'note/'+encodeURIComponent(curNoteId):entry[1];
  if(syncHash!==false&&token&&location.hash.slice(1)!==token)history.pushState(null,'','#'+token);
}
function openView(id){
  if(['page-me','page-msg','page-tutor'].includes(id)&&!requireAccount())return;
  showPage(id,undefined,true);
}
function readRoute(){
  var token=location.hash.slice(1);
  if(token==='legacy-practice'){token='practice';history.replaceState(null,'','#practice')}
  if(/^product\/[\w-]+$/.test(token)&&SHOP_GOODS.some(x=>x.id===token.slice(8))){shopDetail(token.slice(8));return;}
  if(/^note\/[\w-]+$/.test(token)){goDetail(token.slice(5));return;}
  var id=Object.keys(pageNames).find(function(k){return pageNames[k][1]===token&&k!=='page-detail'&&k!=='page-shop-detail';})||defaultView();
  if(['page-me','page-msg','page-tutor'].includes(id)&&!isSignedIn()){showPage(defaultView(),false);ensureLogin();return;}
  showPage(id,false);
}
function applyTheme(value){
  const picker=document.getElementById('theme-pick');if(picker)picker.value=value;
  var dark=value==='dark'||(value==='system'&&matchMedia('(prefers-color-scheme: dark)').matches);
  document.querySelector('.mobile-brand img').src='/assets/assets/favicon'+(dark?'-dark':'')+'.svg';
  document.documentElement.dataset.theme=dark?'dark':'light';
  document.querySelector('.wordmark img').src='/assets/assets/luxlearn-logo-'+(dark?'dark':'light')+'.svg';
  var toggle=document.getElementById('theme-toggle');
  if(!toggle.querySelector('.solar')){
    toggle.innerHTML=`<svg class="icon solar" viewBox="0 0 24 24" aria-hidden="true">
      <defs><mask id="phase"><rect width="24" height="24" fill="white"/><circle class="occlusion" cx="16" cy="8" r="8" fill="black"/></mask></defs>
      <circle class="disc" cx="12" cy="12" r="8.5" fill="currentColor" mask="url(#phase)"/>
      <path class="beams" d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2.2 2.2M17.8 17.8 20 20M4 20l2.2-2.2M17.8 6.2 20 4" stroke="currentColor" stroke-linecap="round" stroke-width="1.7"/>
    </svg>`;
  }
  toggle.setAttribute('aria-label',dark?'切换到浅色主题':'切换到深色主题');
}
document.addEventListener('click',function(e){
  var button=e.target.closest('button');if(!button)return;
  if(button.id==='guest-settings'){setOverlay('login-mask',false);openView('page-settings');return;}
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
  if(!location.hash)readRoute();else if(document.getElementById('page-home').classList.contains('on'))renderHome();
});
document.addEventListener('keydown',function(e){
  if(document.getElementById('entry-dialog').open||mobileFilterSheet.open)return;
  var overlay=document.querySelector('#login-mask.on')||document.querySelector('#mask.on');
  if(!overlay)return;
  if(e.key==='Tab')keepOverlayFocus(e,overlay);
  if(e.key==='Escape'){e.preventDefault();setOverlay(overlay.id,false);}
});
function syncTheme(){applyTheme(localStorage.getItem('lux_theme')||'system');}
syncTheme();matchMedia('(prefers-color-scheme: dark)').addEventListener('change',syncTheme);
api('/api/v1/session').then(r=>{
  if(r.uid){localStorage.setItem(UID_KEY,r.uid);setNick(r.nickName);refreshMeThen(()=>{updateAccountLabel();refreshBadge();if(document.querySelector('#page-shop.on'))renderShop();if(document.querySelector('#page-shop-detail.on'))shopDetail(window.luxProduct);});}
  else {localStorage.removeItem(UID_KEY);localStorage.removeItem(NICK_KEY);}
}).catch(e=>toast(e.message)).finally(()=>{updateAccountLabel();readRoute();visualRouteReady=true;});
