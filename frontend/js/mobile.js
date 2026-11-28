/* 手机首页复用现有的页面、笔记和热度接口，不维护第二套业务数据。 */
const mobileLayout=window.matchMedia('(max-width: 780px)');
const mobileMainViews={
  'page-home':'市场', 'page-workspace':'复习', 'page-msg':'消息', 'page-me':'我的'
};
const mobileParentViews={
  'page-library':'page-workspace', 'page-practice':'page-workspace', 'page-settings':'page-workspace',
  'page-tutor':'page-practice', 'page-detail':'page-home', 'page-publish':'page-home',
  'page-groups':'page-home', 'page-chat':'page-msg', 'page-users':'page-msg',
  'page-shop':'page-me', 'page-shop-detail':'page-shop'
};
function defaultView(){return mobileLayout.matches?'page-home':'page-workspace';}
function updateMobileView(id,name){
  let parent=mobileParentViews[id];
  let tab=parent||id;
  while(mobileParentViews[tab])tab=mobileParentViews[tab];
  const isSubpage=Boolean(parent);
  const header=document.querySelector('.mobile-brand');
  header.dataset.view=parent||'page-home';
  header.classList.toggle('is-back',isSubpage);
  header.setAttribute('aria-label',isSubpage?'返回'+(pageNames[parent]?.[0]||'上一页'):'笔记市场');
  document.querySelector('.mobile-title').textContent=id==='page-home'?'知光笔记市场':(mobileMainViews[id]||name);
  document.querySelectorAll('.mobile-tab').forEach(function(button){
    if(button.dataset.view===tab)button.setAttribute('aria-current','page');
    else button.removeAttribute('aria-current');
  });
  document.documentElement.dataset.mobileView=id;
  document.documentElement.toggleAttribute('data-mobile-subpage',isSubpage);
}
function updateMobileBadge(count){
  const badge=document.getElementById('mobile-msg-badge');
  badge.hidden=!count;
  badge.textContent=count>99?'99+':(count||'');
}

let mobileMarketRequest=0;
function prepareMobileMarket(isDefault){
  const extras=document.getElementById('mobile-market-extras');
  const trending=document.getElementById('mobile-trending');
  const ranking=document.getElementById('mobile-ranking');
  const featured=document.getElementById('mobile-featured');
  const list=document.getElementById('mobile-ranking-list');
  const request=++mobileMarketRequest;
  const show=mobileLayout.matches&&isDefault;
  extras.hidden=!show;
  trending.hidden=!show||!trending.childElementCount;
  if(!show)return;

  api('/api/hot-notes?limit=5').then(function(data){
    if(request!==mobileMarketRequest)return;
    const notes=data.notes||[];
    const first=notes[0];
    trending.hidden=!first;
    ranking.hidden=notes.length<2;
    trending.innerHTML=notes.slice(0,4).map(function(note){
      return '<button type="button" data-trend="'+encodeURIComponent(note.title).replace(/'/g,'%27')+'">'+
        '<span>'+esc(note.title)+'</span></button>';
    }).join('');
    featured.innerHTML=first?'<button type="button" class="mobile-feature" data-note="'+encodeURIComponent(first.id)+'">'+
      '<span class="mobile-feature-kicker">当前最热</span><strong>'+esc(first.title)+'</strong><span class="mobile-feature-course">'+
      esc(first.subject||'笔记')+' · '+(first.type==='swap'?'可互换':'出售')+'</span>'+uiIcon('arrow')+'</button>':'';
    list.innerHTML=notes.slice(0,3).map(function(note,i){
      return '<li><button type="button" data-note="'+encodeURIComponent(note.id)+'"><span class="mobile-rank-number" aria-hidden="true">'+(i+1)+
        '</span><span class="mobile-rank-title">'+esc(note.title)+'</span><span class="mobile-rank-heat" aria-label="热度 '+esc(note.heat)+'">'+
        esc(note.heat)+'</span></button></li>';
    }).join('');
  }).catch(function(){
    if(request!==mobileMarketRequest)return;
    trending.hidden=true;ranking.hidden=true;featured.replaceChildren();
    trending.replaceChildren();list.replaceChildren();
  });
}
document.addEventListener('click',function(e){
  const button=e.target.closest('button');if(!button)return;
  if(button.hasAttribute('data-market-hot')){
    const hot=document.querySelector('#chips [data-sort="hot"]');
    setFilter(hot);hot.focus({preventScroll:true});
    if(hot.getBoundingClientRect().top<80)hot.scrollIntoView({block:'center',inline:'nearest',behavior:reducedMotion.matches?'instant':'smooth'});
  }
  if(button.dataset.trend){
    const input=document.getElementById('kw');
    input.value=decodeURIComponent(button.dataset.trend);
    clearTimeout(marketDelay);setFilter(document.querySelector('#chips .chip'));
  }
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
