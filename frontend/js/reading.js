/* Presentational only. Never infer a language or execute a snippet. */
const Reading = (()=>{
 const supported=new Map([['python','Python'],['c','C'],['cpp','C++'],['javascript','JavaScript'],['sql','SQL']]);
 const aliases=new Map([['py','python'],['js','javascript'],['c++','cpp'],['cxx','cpp']]);
 function decorate(root){
  for(const code of root.querySelectorAll('pre:not([data-syntax])>code')){
   const pre=code.parentElement, raw=code.textContent;
   const hint=(code.dataset.lang||code.className.match(/language-([^ ]+)/)?.[1]||'').toLowerCase();
   const lang=aliases.get(hint)||hint;
   pre.dataset.syntax=lang;pre.classList.add('lx-code');pre.tabIndex=0;
   const wrap=document.createElement('div'),header=document.createElement('div'),copy=document.createElement('button');
   wrap.className='code-frame';header.className='code-caption';header.textContent=supported.get(lang)||'纯文本';
   copy.type='button';copy.textContent='复制代码';header.append(copy);pre.before(wrap);wrap.append(header,pre);
   if(supported.has(lang)&&raw.length<=20000&&window.Prism?.languages[lang]){
    try{code.innerHTML=Prism.highlight(raw,Prism.languages[lang],lang);if(code.textContent!==raw)code.textContent=raw}catch{code.textContent=raw}
   }
   const lines=raw.replace(/\n$/,'').split('\n').length;
   if(lines>=6){const nums=document.createElement('span');nums.setAttribute('aria-hidden','true');nums.className='line-numbers';nums.textContent=Array.from({length:lines},(_,i)=>i+1).join('\n');pre.prepend(nums)}
   copy.onclick=async e=>{
    e.preventDefault();e.stopPropagation();
    try{await navigator.clipboard.writeText(raw);copy.textContent='已复制'}catch{
     const range=document.createRange();range.selectNodeContents(code);getSelection().removeAllRanges();getSelection().addRange(range);copy.textContent='已选中，请复制';
    }
    clearTimeout(copy.timer);copy.timer=setTimeout(()=>copy.textContent='复制代码',1800);
   };
  }
 }
 function ask(title,message,input=false){
  const panel=document.createElement('dialog'),returnTo=document.activeElement;
  panel.className='prism lx-confirm';panel.setAttribute('aria-label',title);
  panel.innerHTML='<form method="dialog"><h2></h2><p></p><label>反馈理由<textarea required maxlength="200" rows="3"></textarea></label><div class="lx-bar"><button type="button" class="lx-btn">取消</button><button class="lx-btn primary" value="yes">确认</button></div></form>';
  panel.querySelector('h2').textContent=title;panel.querySelector('p').textContent=message;
  const area=panel.querySelector('textarea');area.disabled=!input;area.parentElement.hidden=!input;area.autofocus=input;
  panel.querySelector('button').onclick=()=>panel.close();
  document.body.append(panel);panel.showModal();
  return new Promise(resolve=>panel.onclose=()=>{
   panel.remove();requestAnimationFrame(()=>{if(returnTo?.isConnected&&!document.querySelector('dialog[open]'))returnTo.focus({preventScroll:true})});
   resolve(panel.returnValue==='yes'?(input?area.value.trim():true):null);
  });
 }
 // Exact fragments from the sample pack, including v0.6.0 snapshots. Leave code untouched.
 function sample(text){return String(text||'').split(/(```[\s\S]*?```|`[^`\n]+`|\$[^$\n]+\$)/g).map((p,i)=>i%2?p:p.replace(/x\^n 的导数为 n x\^\(n[−-]1\)/g,'$x^n$ 的导数为 $n x^{n-1}$').replaceAll('(uv)′=u′v+uv′',"$(uv)'=u'v+uv'$")).join('')}
 return {decorate,ask,sample};
})();
