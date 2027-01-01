const {chromium}=require(process.env.PW);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
const errs=[];p.on('pageerror',e=>errs.push(e.message));
for(const room of ['kitchen','bathroom']){await p.goto('http://localhost:8768/rooms.html?room='+room);await p.evaluate(()=>window.fontsReady);
 const tend=await p.evaluate(()=>window.T_END);const n=await p.evaluate(()=>window.NITEMS);
 for(const t of [0.9,1.6+1.75*1+0.9,1.6+1.75*(n-1)+1.2,tend-0.6,tend+2.4]){await p.evaluate(t=>renderAt(t),t);await p.screenshot({path:`g_${room}_${t.toFixed(1)}.png`});}}
console.log('errors',errs);await b.close()})();
