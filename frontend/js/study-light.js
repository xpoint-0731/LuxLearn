/* 两端共用复习页上的学习光谱；日期与记录以服务端为准。 */
const studyLightHint=document.getElementById('study-light-hint');
const studyLightWeek=document.getElementById('study-light-week');
const studyLightStats=document.getElementById('study-light-stats');
const studyLightLevel=document.getElementById('study-light-level');
const practiceLightWeek=document.getElementById('practice-light-week');
const practiceLightStats=document.getElementById('practice-light-stats');
const studyLightRule='答完一组练习，或通过一次计划打卡，就能点亮当天。';
let studyLightRequest=0;
function drawStudyLight(data){
  const days=data?.week||Array.from({length:7},()=>({lit:false}));
  function makeCell(day){
    const cell=document.createElement('li');
    cell.classList.toggle('is-lit',day.lit);
    const today=Boolean(day.date&&day.date===data.today);
    cell.classList.toggle('is-today',today);
    const label=day.date?day.date.slice(5).replace('-','/'):'—';
    cell.setAttribute('aria-label',day.date?day.date+(day.lit?' 已点亮':' 未点亮'):'暂无记录');
    cell.textContent=today?'今天':label;
    return cell;
  }
  studyLightWeek.replaceChildren(...days.map(makeCell));
  practiceLightWeek.replaceChildren(...days.map(makeCell));
  const total=data?.totalDays||0;
  studyLightLevel.textContent=!data?'':total>=7?'点亮光谱':total>=3?'一道光束':total>=1?'第一束光':'';
  studyLightStats.textContent=data?`累计 ${total} 天 · 连续 ${data.streak} 天`:'';
  practiceLightStats.textContent=data?(total?studyLightStats.textContent:'还没有学习记录。'):'学习记录未加载。';
  studyLightHint.textContent=days.at(-1)?.lit?'今天已点亮。':studyLightRule;
}
function loadStudyLight(){
  const request=++studyLightRequest;
  if(!isSignedIn()){
    drawStudyLight(null);
    studyLightHint.textContent='登录后记录学习进度。'+studyLightRule;
    return;
  }
  const uid=getUid();
  api('/api/me/'+encodeURIComponent(uid)+'/study-light').then(function(data){
    if(request===studyLightRequest&&localStorage.getItem(UID_KEY)===uid)drawStudyLight(data);
  }).catch(function(){
    if(request!==studyLightRequest||localStorage.getItem(UID_KEY)!==uid)return;
    drawStudyLight(null);
    studyLightHint.textContent='学习记录没加载出来，可以稍后再试。';
  });
}
