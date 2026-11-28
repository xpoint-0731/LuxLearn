/* 原版学习计划继续使用同源后端；v0.2 不读取或接受浏览器的模型密钥。 */
function loadAiCfg(){return {provider:'campus'};}
function callAI(messages){
  return api('/api/ai/chat',{method:'POST',body:JSON.stringify({messages:messages,uid:getUid()})})
  .then(function(data){if(typeof data.reply!=='string')throw new Error('模型没有返回内容');return data.reply;});
}
