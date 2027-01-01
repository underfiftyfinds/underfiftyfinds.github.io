const {chromium}=require(process.env.PW);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
const v=process.argv[2];await p.goto('http://localhost:8769/story.html?v='+v);await p.evaluate(()=>window.fontsReady);
const ts=process.argv[3].split(',').map(Number);for(const t of ts){await p.evaluate(t=>renderAt(t),t);await p.screenshot({path:`f_${v}_${t.toFixed(1)}.png`});}
console.log(v,'DUR',await p.evaluate(()=>window.DUR),'errors',errs);await b.close()})();
