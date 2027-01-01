const {chromium}=require(process.env.PW);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('http://localhost:8768/index.html');await p.evaluate(()=>window.fontsReady);
for(const t of (process.argv[2]||'0.9,2.4,4.6,9.6,11.2,14.5').split(',')){await p.evaluate(t=>renderAt(t),+t);await p.screenshot({path:`f_${t}.png`});}
await b.close();console.log('ok')})();
