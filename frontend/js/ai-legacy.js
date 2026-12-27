/* 原版学习计划继续使用同源后端；v0.2 不读取或接受浏览器的模型密钥。 */
function loadAiCfg(){return {provider:'campus'};}
async function callAI(messages){
  return api('/api/ai/chat_ds',{method:'POST',body:JSON.stringify({messages:messages,consent:Boolean(await Reading.ask('打卡检查','将本次打卡内容发送给 DeepSeek 检查？取消则本地检查。')),uid:getUid()})})
  .then(function(data){if(typeof data.reply!=='string')throw new Error('模型没有返回内容');return data.reply;});
}
