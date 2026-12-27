/* 手机导航、浮动发布按钮与软键盘。 */
const mobileLayout=window.matchMedia('(max-width: 780px)');
const mobileMainViews={
  'page-shop':'铜板购','page-home':'市场', 'page-workspace':'复习', 'page-msg':'消息', 'page-me':'我的'
};
const mobileParentViews={
  'page-library':'page-workspace', 'page-practice':'page-workspace', 'page-settings':'page-me',
  'page-tutor':'page-practice', 'page-detail':'page-home', 'page-publish':'page-home',
  'page-groups':'page-workspace', 'page-chat':'page-msg', 'page-users':'page-msg',
  'page-shop-detail':'page-shop'
};
function defaultView(){return mobileLayout.matches?'page-home':'page-workspace';}
function updateMobileView(id,name){
  let parent=mobileParentViews[id];
  let tab=parent||id;
  while(mobileParentViews[tab])tab=mobileParentViews[tab];
  const isSubpage=Boolean(parent);
  const header=document.querySelector('.mobile-brand');
  header.dataset.view=id==='page-settings'&&!isSignedIn()?'page-home':parent||'page-home';
  header.classList.toggle('is-back',isSubpage);
  header.setAttribute('aria-label',isSubpage?'返回'+(pageNames[parent]?.[0]||'上一页'):'笔记市场');
  document.querySelector('.mobile-title').textContent=id==='page-home'?'知光笔记市场':(mobileMainViews[id]||name);
  document.querySelectorAll('.mobile-tab').forEach(function(button){
    if(button.dataset.view===tab)button.setAttribute('aria-current','page');
    else button.removeAttribute('aria-current');
  });
  document.documentElement.dataset.mobileView=id;
  document.documentElement.toggleAttribute('data-mobile-subpage',isSubpage);
  if(id!=='page-home'&&mobileFilterSheet.open)mobileFilterSheet.close();
  if(id==='page-home'&&mobileLayout.matches)requestAnimationFrame(positionMobilePublish);
}
function updateMobileBadge(count){
  const badge=document.getElementById('mobile-msg-badge');
  badge.hidden=!count;
  badge.textContent=count>99?'99+':(count||'');
}

/* 拖动时把按钮限制在页眉和底栏之间；滚动时临时贴到右侧。 */
const mobilePublish=document.querySelector('.mobile-publish');
let publishPosition=null,publishDrag=null,publishScrollTimer,publishScrolledY=window.scrollY;
let ignorePublishClick=false;
const clampMobile=(value,min,max)=>Math.max(min,Math.min(value,max));
function mobilePublishBounds(width){
  const stage=document.getElementById('main-content');
  const rect=stage.getBoundingClientRect();
  const style=getComputedStyle(stage);
  const left=rect.left+parseFloat(style.paddingLeft);
  const right=Math.max(left,rect.right-parseFloat(style.paddingRight)-width);
  const top=document.querySelector('.masthead').getBoundingClientRect().bottom+8;
  // 返回市场时底栏还在滑入，使用未受 translate 影响的布局高度（含安全区）。
  const dockHeight=document.querySelector('.mobile-tabs').offsetHeight;
  const bottom=Math.max(top,document.documentElement.clientHeight-dockHeight-mobilePublish.offsetHeight-12);
  return {left,right,top,bottom};
}
function positionMobilePublish(){
  if(!mobileLayout.matches||document.documentElement.dataset.mobileView!=='page-home')return;
  const compact=mobilePublish.classList.contains('is-compact');
  const bounds=mobilePublishBounds(compact?44:88);
  const x=compact?bounds.right+(publishDrag?0:5):clampMobile(publishPosition?.x??bounds.right,bounds.left,bounds.right);
  const y=clampMobile(publishPosition?.y??bounds.bottom,bounds.top,bounds.bottom);
  mobilePublish.style.setProperty('--publish-x',`${x}px`);
  mobilePublish.style.setProperty('--publish-y',`${y}px`);
  mobilePublish.classList.add('is-positioned');
}
function compactMobilePublish(compact){
  if(mobilePublish.classList.contains('is-compact')===compact)return;
  mobilePublish.classList.toggle('is-compact',compact);
  positionMobilePublish();
}
window.addEventListener('resize',positionMobilePublish);
window.visualViewport?.addEventListener('resize',positionMobilePublish);
if('ResizeObserver' in window){
  new ResizeObserver(positionMobilePublish).observe(document.querySelector('.mobile-tabs'),{box:'border-box'});
}
window.addEventListener('scroll',function(){
  if(Math.abs(window.scrollY-publishScrolledY)<2)return;
  publishScrolledY=window.scrollY;
  if(!mobileLayout.matches||document.documentElement.dataset.mobileView!=='page-home'||publishDrag)return;
  compactMobilePublish(window.scrollY>0);
  clearTimeout(publishScrollTimer);
  publishScrollTimer=setTimeout(()=>compactMobilePublish(false),640);
},{passive:true});
mobilePublish.addEventListener('pointerdown',function(e){
  if(!e.isPrimary||e.button!==0)return;
  ignorePublishClick=false;
  const rect=mobilePublish.getBoundingClientRect();
  publishDrag={id:e.pointerId,x:e.clientX,y:e.clientY,dx:e.clientX-rect.left,dy:e.clientY-rect.top,moved:false};
});
window.addEventListener('pointermove',function(e){
  const drag=publishDrag;if(!drag||drag.id!==e.pointerId)return;
  if(!drag.moved&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<7)return;
  if(!drag.moved){
    drag.moved=true;clearTimeout(publishScrollTimer);
    mobilePublish.setPointerCapture(e.pointerId);
    mobilePublish.classList.add('is-dragging');
    mobilePublish.classList.remove('is-compact');
  }
  publishPosition={x:e.clientX-drag.dx,y:e.clientY-drag.dy};
  positionMobilePublish();
});
function endMobilePublishDrag(e){
  const drag=publishDrag;if(!drag||drag.id!==e.pointerId)return;
  publishDrag=null;
  const rect=mobilePublish.getBoundingClientRect();
  if(drag.moved){
    ignorePublishClick=true;
    publishPosition={x:rect.left,y:rect.top};
  }else if(e.type==='pointerup'&&e.pointerType==='touch'&&e.clientX>=rect.left&&
    e.clientX<=rect.right&&e.clientY>=rect.top&&e.clientY<=rect.bottom){
    // 触屏点击直接处理，避免浏览器在拖动后吞掉合成 click。
    ignorePublishClick=true;
    openView('page-publish');
  }
  mobilePublish.classList.remove('is-dragging');
}
for(const type of ['pointerup','pointercancel'])window.addEventListener(type,endMobilePublishDrag);
mobilePublish.addEventListener('lostpointercapture',endMobilePublishDrag);
mobilePublish.addEventListener('click',function(e){
  if(!e.detail||!ignorePublishClick)openView('page-publish');
});

/* 软键盘弹出时暂时收起底栏，避免它遮挡输入框。 */
function updateMobileKeyboard(){
  const editing=document.activeElement?.matches('textarea,input:not([type=button]):not([type=file]):not([type=checkbox]):not([type=radio])');
  const occluded=window.visualViewport&&window.innerHeight-window.visualViewport.height>140;
  document.documentElement.toggleAttribute('data-mobile-keyboard',mobileLayout.matches&&editing&&occluded);
}
window.visualViewport?.addEventListener('resize',updateMobileKeyboard);
document.addEventListener('focusin',updateMobileKeyboard);
document.addEventListener('focusout',function(){requestAnimationFrame(updateMobileKeyboard);});
