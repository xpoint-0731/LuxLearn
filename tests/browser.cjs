// Use ONLY against an isolated local test database. Does not authorize any model request.
const {chromium}=require('playwright'), assert=require('node:assert/strict');
const url='http://127.0.0.1:'+(process.env.LUX_TEST_PORT||32785);
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true});try{
 const errors=[];const p=await b.newPage();p.setDefaultTimeout(4000);p.on('pageerror',e=>{console.log('JS',e.message);errors.push(e.message)});p.on('response',r=>{if(r.status()>=400){console.log('HTTP',r.status(),new URL(r.url()).pathname);errors.push(r.status())}});
 const reg=await p.request.post(url+'/api/auth/register',{data:{name:'UI'+Date.now(),pwd:'synthetic123'}});assert(reg.ok());await p.goto(url+'/#library');const click=async s=>p.locator(s).first().click(),act=a=>click(`[data-lux="${a}"]:visible`);await act('import');await p.fill('#lx-title','导数与连续性');await p.fill('#lx-text','导数定义：导数是瞬时变化率。\n连续性：可导必连续，反过来不一定成立。\n幂函数求导：幂函数 x^n 的导数为 n x^(n-1)。\n乘积法则：求导后相加。\n反例：绝对值函数在原点连续但不可导。');await act('create');await act('organize');await act('draft');await act('save');await p.waitForSelector('#md li');await act('train');await act('start');await p.waitForSelector('[data-lux=submit]');
 for(const el of await p.locator('#page-practice .lx-panel').all()){if(await el.locator('input[type=radio]').count())await el.locator('.lx-opt').first().click();else await el.locator('input[id^=q],textarea[id^=q]').fill('自测')}
 assert(await p.locator('input[type=radio]:checked').count()>0);await act('submit');await act('map');await p.waitForSelector('.node');await act('node');await act('backsource');await p.waitForSelector('#lx-src');await act('publish');await p.check('#share-ok');await p.fill('#p-price','6.8');await p.fill('#p-content','导数复习');await click('#btn-pub');await p.waitForSelector('.market-row');console.log('author workflow OK');
 for(const w of [320,375,390,430,768,1024,1440]){
 await p.setViewportSize({width:w,height:844});const m=w<=780;const nav=m?'.mobile-tab':'.nav-link';for(const mode of ['light','dark','simple','reduce']){
 await p.emulateMedia({reducedMotion:mode==='reduce'?'reduce':'no-preference'});await p.evaluate(mode=>{localStorage.luxMotion=mode==='simple'?'off':'on';applyTheme(mode==='dark'?'dark':'light');document.documentElement.dataset.juice=['simple','reduce'].includes(mode)?'off':'on'},mode);
 const result=await p.evaluate(nav=>{let issues=[];for(const id of ['page-home','page-workspace','page-shop','page-msg','page-me','page-home','page-shop']){document.querySelector(`${nav}[data-view=${id}]`).click();finishVisualChange();if(document.querySelector(`${nav}[aria-current=page]`)?.dataset.view!==id||!document.getElementById(id).classList.contains('on'))issues.push('active '+id);if(document.documentElement.scrollWidth>innerWidth+1)issues.push('overflow '+id+':'+document.documentElement.scrollWidth)}return issues},nav);if(result.length)console.log(w,mode,result);errors.push(...result);await p.waitForTimeout(120);
 if(m)assert(await p.locator('.mobile-tabs').isVisible());
 }console.log(w,'checked')}
 await p.setViewportSize({width:390,height:844});await click('.shop-item .buy');await p.reload();await p.waitForSelector('#page-shop-detail.on');assert.equal(await p.locator('.mobile-tab[aria-current]').getAttribute('data-view'),'page-shop');await p.goBack();await p.waitForSelector('#page-shop.on');console.log('deep link OK',errors.length,'issues');assert.equal(errors.length,0)
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
