const {chromium}=require(process.env.PW);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
const room=process.argv[2]||'dorm',q=process.argv[3]||'';await p.goto('http://localhost:8768/rooms2.html?room='+room+'&'+q);await p.evaluate(()=>window.fontsReady);
const v=await p.evaluate(()=>({D:window.DUR,R:window.T_REC,E:window.T_END,T:window.T_DONE}));console.log(v);
for(const t of [0,0.8,v.T+0.5,v.R+0.8,v.E+0.6,v.D-0.15]){await p.evaluate(t=>renderAt(t),t);await p.screenshot({path:`h_${room}_${t.toFixed(2)}.png`});}
console.log('errors',errs);await b.close()})();
