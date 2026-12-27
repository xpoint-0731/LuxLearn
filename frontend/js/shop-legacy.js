/* ================= 铜板购商城 ================= */
var SHOP_GOODS=[
  {id:'diandianjiao',nm:'免手撕滚轮点点胶',ds:'官方文创 · 一滑即粘，手账必备',yuan:'5.9元',price:5900,img:'/up/bbeab3687a994f3e.png',bullets:["免手撕滚轮设计，一滑即粘不脏手","高粘度双面胶，粘贴牢固不易掉","便携小巧，手账/笔记/手工都能用"],spec:'品牌：文创｜类型：滚轮式点点胶｜颜色：白色｜用途：手账、笔记、手工DIY'},
  {id:'indexsticker',nm:'索引贴（马卡龙色）',ds:'官方文创 · 分页标签，检索更快',yuan:'0.9元',price:900,img:'/up/c822aefb092c428e.png',bullets:["马卡龙柔和配色，标注不刺眼","可反复粘贴，不留胶痕","分区检索，复习效率翻倍"],spec:'品牌：文创｜类型：索引标签贴｜配色：马卡龙色系｜用途：笔记分页、重点标注'},
  {id:'marker',nm:'双头记号笔（马卡龙/复古）',ds:'官方文创 · 一头方一头圆，重点是它',yuan:'14.9元',price:14900,img:'/up/4e0ae9c30069455d.png',bullets:["方头圆头双笔尖，粗细自由切换","马卡龙/复古多色，重点一目了然","速干不晕染，纸张背面不透色"],spec:'品牌：文创｜类型：双头荧光记号笔｜笔尖：方头+圆头｜配色：马卡龙/复古'},
  {id:'cornell',nm:'康奈尔笔记本（三色装）',ds:'官方文创 · 5R笔记法，课堂高效记',yuan:'14.8元',price:14800,img:'/up/cfa6cfa3b79444c9.png',bullets:["标准康奈尔版式，预习/笔记/复盘分区","5R笔记法，听课复习更高效","三色装，分科分类一目了然"],spec:'品牌：文创｜类型：康奈尔笔记本｜装帧：三色装｜适用：课堂笔记、自习复盘'},
  {id:'pen_static',nm:'按动静音中性笔（ST笔尖）',ds:'官方文创 · 静音速干，刷题不打扰',yuan:'5.0元',price:5000,img:'/up/28d18caa15e24b0b.png',bullets:["静音按动设计，自习室也不打扰","ST笔尖0.5mm，速干不糊手","黑红双色可选，刷题记笔记都顺手"],spec:'品牌：文创｜类型：按动中性笔｜笔尖：ST 0.5mm｜颜色：黑/红'},
  {id:'timer',nm:'多功能静音计时器',ds:'官方文创 · 番茄钟，专注自律神器',yuan:'31.6元',price:31600,img:'/up/66c5d65a16084a24.png',bullets:["静音计时，图书馆自习不打扰","倒计时/闹钟多功能，番茄钟必备","大屏显示，剩余时间一眼看清"],spec:'品牌：文创｜类型：多功能计时器｜供电：7号电池×2｜适用：刷题、番茄钟、考试倒计时'},
  {id:'pen_spin',nm:'双头转转笔（速干中性笔）',ds:'官方文创 · 可转可写，解压又顺滑',yuan:'9.8元',price:9800,img:'/up/26f4447488b341b8.jpg',bullets:["双头两用，0.5mm 速干书写","可旋转笔杆，学习间隙解压","触屏电容笔头，网课也能用"],spec:'品牌：文创｜类型：双头转转笔｜笔尖：0.5mm｜功能：书写+触屏+解压旋转'},
  {id:'index_candy',nm:'5色糖果哑光索引贴（100枚）',ds:'官方文创 · 独家配色，盒装易抽取',yuan:'5.9元',price:5900,img:'/up/198eaa31bd024865.jpg',bullets:["5色4色糖果哑光独家配色","盒装抽取式，100枚超耐用","标记重点、分类文件夹都好用"],spec:'品牌：文创｜类型：抽取式索引贴｜数量：100枚｜配色：糖果哑光5色'},
  {id:'sticky',nm:'便利贴（120张可撕）',ds:'官方文创 · 随手记，见到就有好心情',yuan:'3.5元',price:3500,img:'/up/313be39712104163.jpg',bullets:["120张大容量，随手记事够用","可撕N次，粘贴不留残胶","原创可爱设计，学习更有好心情"],spec:'品牌：文创｜类型：可撕便利贴｜数量：120张｜用途：备忘、标记、清单'},
  {id:'oops',nm:'oops! 纠错本（B5平铺）',ds:'官方文创 · 错题复盘，复习更有针对性',yuan:'9.9元',price:9900,img:'/up/24e812632f484e61.jpg',bullets:["B5平铺装订，摊开书写不硌手","错题分区，复习更有针对性","薄款厚款可选，覆盖整个学期"],spec:'品牌：文创｜类型：纠错本/错题本｜规格：B5｜装订：平铺'},
  {id:'wordgame',nm:'英语单词拼词字母棋',ds:'官方文创 · 桌游式背单词，边玩边记',yuan:'27.9元',price:27900,img:'/up/85a3ec00ac9d4b19.jpg',bullets:["桌游式拼词，玩着就把单词记牢","益智联想，锻炼词汇拼读逻辑","家庭/宿舍互动，学习不孤单"],spec:'品牌：文创｜类型：英语拼词桌游｜玩法：字母拼词对战｜适用：单词记忆、亲子互动'},
  {id:'case_silicone',nm:'单词机官方硅胶保护壳',ds:'官方文创 · 亲肤全包，防摔不沾灰',yuan:'39.0元',price:39000,img:'/up/e28f2dee83154a40.png',bullets:["官方适配单词机1S，贴合不松动","亲肤硅胶，手感舒适全包防摔","不沾灰易清洁，DIY个性化"],spec:'品牌：文创｜类型：硅胶保护壳｜适配：单词机1S｜材质：亲肤硅胶/PC'},
  {id:'case_bag',nm:'单词机收纳保护套装',ds:'官方文创 · 复古质感，科学分区收纳',yuan:'15.0元',price:15000,img:'/up/9849ae83e9284255.png',bullets:["复古质感硬EVA夹层，0划痕保护","科学分区，配件数据线都能装","便携收纳，出门带单词机更安心"],spec:'品牌：文创｜类型：收纳保护套装｜材质：硬EVA｜适用：单词机及配件收纳'}
];
SHOP_GOODS.forEach(g=>g.img='/assets/assets/stationery.svg?v=080bb3cd35');
function shopPoints(){return (meCache&&typeof meCache.points==='number')?meCache.points:0;}
function shopBalance(){return (meCache&&typeof meCache.balance==='number')?meCache.balance:0;}
var COIN_PER_YUAN=1000, MAX_COIN_RATIO=0.4;  /* 1000铜板=1元；铜板最多抵扣40% */
function paySplit(g,coinUse){
  var coins=Math.max(0,Math.min(coinUse,Math.floor(g.price*MAX_COIN_RATIO)));
  var totalYuan=g.price/COIN_PER_YUAN;
  var coinYuan=coins/COIN_PER_YUAN;
  var balYuan=Math.floor((g.price-coins+5)/10)/100;
  return {coins:coins,coinYuan:coinYuan,balYuan:balYuan};
}
function renderShop(){
  var el=document.getElementById('shop-points');if(!el)return;
  var pts=shopPoints();el.textContent=pts;
  var box=document.getElementById('shop-goods');if(!box)return;
  box.innerHTML='';
  SHOP_GOODS.forEach(function(g){
    var d=document.createElement('div');d.className='shop-item';
    d.onclick=(function(gid){return function(){shopDetail(gid);};})(g.id);
    d.innerHTML='<div class="pic" style="background:#fff;overflow:hidden">'+(g.img?'<img src="'+g.img+'" style="width:100%;height:100%;object-fit:contain">':g.emoji||'铜板')+'</div>'+
      '<div class="tx"><div class="nm">'+g.nm+'</div><div class="ds">'+g.ds+'</div>'+
      '<div class="pr">¥'+g.yuan+' <span style="font-size:11px;color:#999;font-weight:400">· 当前可抵 ¥'+(Math.min(pts,Math.floor(g.price*MAX_COIN_RATIO))/COIN_PER_YUAN).toFixed(2)+'（上限 40%）</span></div></div>'+
      '<button class="buy" onclick="event.stopPropagation();shopDetail(\''+g.id+'\')">详情 ›</button>';
    box.appendChild(d);
  });
}
function shopDetail(gid){
  window.luxProduct=gid;
  var g=SHOP_GOODS.filter(function(x){return x.id===gid;})[0];if(!g)return;
  var pts=shopPoints(),bal=shopBalance();
  var maxCoins=Math.floor(g.price*MAX_COIN_RATIO);
  var defCoins=Math.min(maxCoins,pts);  /* 默认尽量用铜板，至多40% */
  var bl=(g.bullets||[]).map(function(b){return '<li>'+b+'</li>';}).join('');
  var body=document.getElementById('shop-detail-body');
  body.innerHTML=
    '<div class="sd-hero"><img src="'+g.img+'" alt="'+g.nm+'"></div>'+
    '<div class="sd-card"><div class="sd-name">'+g.nm+'</div>'+
      '<div class="sd-sub">'+g.ds+'</div>'+
      '<div class="sd-pr"><span class="sd-y">到手价 ¥'+g.yuan+'</span><span class="sd-c">铜板最多抵40%</span></div></div>'+
    '<div class="sd-card"><div class="sd-h">商品亮点</div><ul class="sd-ul">'+bl+'</ul></div>'+
    '<div class="sd-card"><div class="sd-h">规格参数</div><div class="sd-spec">'+g.spec+'</div></div>'+
    '<div class="sd-paycard"><div class="sd-paytitle">组合支付（+ 余额）</div>'+
      '<div class="sd-slider-lab"><span>铜板抵扣 0</span><span>最多 40% · '+maxCoins.toLocaleString()+' 铜板</span></div>'+
      '<input id="sd-slider" class="sd-slider" type="range" min="0" max="'+maxCoins+'" step="'+Math.max(1,Math.round(maxCoins/40))+'" value="'+defCoins+'" oninput="updatePay(\''+g.id+'\')">'+
      '<div class="sd-split"><div><div class="lbl">铜板抵扣</div><div class="val" id="sd-coin">-</div></div>'+
      '<div class="bal"><div class="lbl">余额支付</div><div class="val" id="sd-bal">-</div></div></div>'+
      '<div class="sd-hint">1000= 1元。铜板最多抵扣商品到手价的40%，其余用账户余额支付。<br>当前余额 ¥'+bal.toFixed(2)+' · 我的'+pts.toLocaleString()+'</div></div>'+
    '<div class="sd-note">本页为模拟支付演示：铜板与余额均为虚拟数据，不发生真实交易。</div>'+
    '<div class="sd-foot"><button class="sd-buy" id="sd-buy" onclick="shopBuy(\''+g.id+'\')">确认兑换</button></div>';
  showPage('page-shop-detail');
  updatePay(gid);
}
function updatePay(gid){
  var g=SHOP_GOODS.filter(function(x){return x.id===gid;})[0];if(!g)return;
  var sl=document.getElementById('sd-slider');if(!sl)return;
  var sp=paySplit(g,parseInt(sl.value||'0',10));
  var bal=shopBalance();
  var needBtn=document.getElementById('sd-buy');
  document.getElementById('sd-coin').textContent=sp.coins.toLocaleString()+' 铜板';
  document.getElementById('sd-bal').textContent='¥'+sp.balYuan.toFixed(2);
  var ok=bal>=sp.balYuan;
  needBtn.disabled=!ok;
  needBtn.textContent=ok?('确认兑换 · ¥'+sp.balYuan.toFixed(2)+' + '+sp.coins.toLocaleString()+'铜板'):'余额不足 · 需¥'+sp.balYuan.toFixed(2);
}
function shopBuy(gid){
  if(!requireAccount())return;const requestId=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
  var g=SHOP_GOODS.filter(function(x){return x.id===gid;})[0];if(!g)return;
  var sl=document.getElementById('sd-slider');
  var coinUse=sl?parseInt(sl.value||'0',10):0;
  var sp=paySplit(g,coinUse);
  var msg='【模拟支付】兑换「'+g.nm+'」（到手价¥'+g.yuan+'）\n'
    +'· 铜板抵扣 '+sp.coins.toLocaleString()+' 枚（¥'+sp.coinYuan.toFixed(2)+'）\n'
    +'· 余额支付 ¥'+sp.balYuan.toFixed(2)+'\n'
    +'本页面仅演示，不发生真实交易。';
  showDialog('模拟兑换',msg,[
    {t:'取消',c:''},
    {t:'确认兑换',c:'primary',fn:function(){
      closeDialog();
      api('/api/shop/redeem',{method:'POST',body:JSON.stringify({uid:getUid(),goodsId:gid,coinUse:sp.coins,requestId:requestId})})
      .then(function(r){toast(' 兑换成功：'+g.nm+'（铜板'+r.coinUsed+' + ¥'+r.balPaid+'）');meCache=null;refreshMeThen(function(){renderShop();renderOrders();showPage('page-shop');walletArrival();});})
      .catch(function(e){toast(e.message);});
    }}
  ]);
}


/* ================= 我的兑换/待收货 ================= */
function renderOrders(){
  var box=document.getElementById('my-orders');if(!box)return;
  api('/api/shop/orders?uid='+encodeURIComponent(getUid())).then(function(d){
    var list=d.orders||[];
    var cnt=document.getElementById('od-count');if(cnt)cnt.textContent=list.filter(x=>x.status!=='已收货').length;
    if(!list.length){box.innerHTML='<div class="od-empty">还没有兑换记录，去上面逛逛吧～</div>';return;}
    box.innerHTML=list.map(function(o){
      var st=(o.status==='已收货')
        ?'<span class="od-status done"> 已收货</span>'
        :'<span class="od-status">'+esc(o.status||'待收货')+'</span>';
      var btn=(o.status==='已收货')?'':'<button class="od-recv" onclick="receiveGoods(\''+o.orderId+'\')">确认收货</button>';
      var img=o.img?'<img class="od-img" src="'+o.img+'" alt="">':'<div class="od-img" style="display:flex;align-items:center;justify-content:center;font-size:26px">铜板</div>';
      var pay='铜板'+(o.coinUsed||0).toLocaleString()+' + ¥'+(o.balPaid||0).toFixed(2);
      return '<div class="od-card">'+img+
        '<div class="od-main"><div class="od-nm">'+esc(o.name||'')+'</div>'+
        '<div class="od-meta">'+(o.ts||'')+' · 数量 ×'+(o.qty||1)+'</div>'+
        '<div class="od-pay">'+pay+'</div></div>'+
        '<div class="od-right">'+st+btn+'</div></div>';
    }).join('');
  }).catch(function(e){box.innerHTML='<div class="od-empty">订单加载失败</div>';});
}
function receiveGoods(oid){
  showDialog('确认收货','确认已收到这件文创好物？（模拟演示，仅更新订单状态）',[
    {t:'取消',c:''},
    {t:'确认收货',c:'primary',fn:function(){
      closeDialog();
      api('/api/shop/receive',{method:'POST',body:JSON.stringify({uid:getUid(),orderId:oid})})
      .then(function(){renderOrders();toast(' 已确认收货');})
      .catch(function(e){toast(e.message);});
    }}
  ]);
}

function walletArrival(){
  const arrive=()=>{
    const wallet=document.getElementById('shop-points');
    if(document.documentElement.dataset.juice!=='on'||!wallet?.getClientRects().length)return;
    const r=wallet.getBoundingClientRect();
    if(r.top<0||r.top>innerHeight)return;
    for(let n=-1;n<=1;n++){
      const coin=document.createElement('span');coin.className='lx-coin';coin.setAttribute('aria-hidden','true');
      coin.style.left=r.left+r.width/2-9+'px';coin.style.top=r.top+'px';document.body.append(coin);
      const flight=coin.animate([
        {transform:`translate(${30+n*34}px,100px) scale(.4)`,opacity:0},
        {transform:`translate(${n*45}px,46px) rotateY(210deg)`,opacity:1,offset:.42},
        {transform:'translate(0,0) rotateY(360deg) scale(.55)',opacity:0}
      ],{duration:520,delay:65*(n+1),easing:'cubic-bezier(.24,.68,.42,1)',fill:'both'});
      flight.onfinish=flight.oncancel=()=>coin.remove();
    }
  };
  if(visualChange)visualChange.transition.finished.then(arrive,()=>{});else requestAnimationFrame(arrive);
}
