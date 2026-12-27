/* 页面过渡共用一个调度器。连续操作时，立即完成上一次更新再切换。 */
var reducedMotion=window.matchMedia('(prefers-reduced-motion: reduce)');
var visualChange=null;
function finishVisualChange(){
  if(visualChange){
    visualChange.transition.skipTransition();
    visualChange.commit();
    visualChange=null;
    delete document.documentElement.dataset.motion;
  }
}
function changeWithMotion(kind,update,origin){
  finishVisualChange();
  if(reducedMotion.matches){update();return;}
  // 手机上的内容快照会盖住独立的底栏与发布按钮，只在页面内做淡入。
  if(kind==='route'&&mobileLayout.matches){update(true);return;}
  if(typeof document.startViewTransition!=='function'){
    update(kind==='route');return;
  }
  var root=document.documentElement;
  var rect=origin&&origin.getBoundingClientRect();
  if(rect){
    root.style.setProperty('--theme-x',rect.left+rect.width/2+'px');
    root.style.setProperty('--theme-y',rect.top+rect.height/2+'px');
  }
  root.dataset.motion=kind;
  var done=false;
  var task={commit:function(){if(!done){done=true;update();}}};
  task.transition=document.startViewTransition(task.commit);
  visualChange=task;
  // 快速切换或标签页进入后台时，浏览器可能跳过快照。
  task.transition.ready.catch(function(){});
  function finish(){if(visualChange===task){delete root.dataset.motion;visualChange=null;}}
  task.transition.finished.then(finish,finish);
}

var overlayFocus=new WeakMap();
function setOverlay(id,open){
  var el=document.getElementById(id);
  if(el.classList.contains('on')===open)return;
  if(open){
    overlayFocus.set(el,document.activeElement);
    el.inert=false;el.classList.add('on');
  }else{
    if(id==='login-mask')el.querySelectorAll('input[type=password],#lg-pwd,#rs-rec').forEach(input=>input.value='');
    if(id==='mask')el.querySelector('#security-editor')?.replaceChildren();
    el.classList.remove('on');el.inert=true;
    var trigger=overlayFocus.get(el);
    if(trigger&&trigger.isConnected&&trigger.getClientRects().length)trigger.focus({preventScroll:true});
    overlayFocus.delete(el);
  }
}
function keepOverlayFocus(e,overlay){
  var items=Array.from(overlay.querySelectorAll('button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select:not(:disabled),a[href]'))
    .filter(function(el){return el.getClientRects().length>0;});
  if(!items.length)return;
  var first=items[0],last=items[items.length-1];
  if(!overlay.contains(document.activeElement)||(e.shiftKey&&document.activeElement===first)||(!e.shiftKey&&document.activeElement===last)){
    e.preventDefault();(e.shiftKey?last:first).focus();
  }
}
