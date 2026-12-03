// Video pin renderer v2 (2026-12-03). Usage: node _build/video2.js spec.json out.mp4
// Writes out.mp4 (1000x1500, 30 fps, ~10 s, silent H.264) and out-cover.jpg (the hook frame, used as the pin cover).
// spec: {"palette":{"bg","ink","acc"}, "hook":"13 stocking stuffers under $15", "visual":"stocking"|"gift"|"mug"|null,
//        "picks":["Grip socks","Book light","Pickle candles"], "cta":"See all 13 →"}
// Follows PIN DESIGN v2: huge short headline, one visual, few words per scene, one button.
const { chromium } = require(process.env.PW || 'playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), path = require('path'), os = require('os');

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = path.resolve(process.argv[3]);
const cover = out.replace(/\.mp4$/, '-cover.jpg');
const P = spec.palette || { bg: '#B3202A', ink: '#FFF7EE', acc: '#F2C14E' };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'vid2-'));

const ICON = {
  stocking: (c, a) => `<svg viewBox="0 0 200 260" width="470" height="611"><path d="M60 20h80v120c0 10 5 18 15 24l25 15c20 12 15 52-12 52-10 0-18-3-26-8l-60-36C66 180 60 168 60 155z" fill="${c}"/><rect x="50" y="10" width="100" height="40" rx="12" fill="${a}"/><circle cx="100" cy="95" r="10" fill="${a}" opacity=".8"/><circle cx="85" cy="125" r="6" fill="${a}" opacity=".6"/></svg>`,
  gift: (c, a) => `<svg viewBox="0 0 200 200" width="470" height="470"><rect x="25" y="80" width="150" height="110" rx="10" fill="${c}"/><rect x="15" y="55" width="170" height="40" rx="10" fill="${c}" opacity=".85"/><rect x="88" y="55" width="24" height="135" fill="${a}"/><path d="M100 55c-20-35-60-30-50-5 5 12 30 8 50 5zM100 55c20-35 60-30 50-5-5 12-30 8-50 5z" fill="${a}"/></svg>`,
  mug: (c, a) => `<svg viewBox="0 0 200 200" width="430" height="430"><rect x="35" y="55" width="105" height="120" rx="14" fill="${c}"/><path d="M140 85h18a22 22 0 0 1 0 44h-18" fill="none" stroke="${c}" stroke-width="14"/><path d="M70 20c-8 10 8 18 0 28M100 15c-8 10 8 18 0 28" stroke="${a}" stroke-width="7" fill="none" stroke-linecap="round"/><rect x="35" y="100" width="105" height="18" fill="${a}"/></svg>`,
};
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const page = body => `<html><head><style>*{margin:0;box-sizing:border-box}
body{width:1000px;height:1500px;background:${P.bg};color:${P.ink};font-family:Inter,sans-serif;position:relative;overflow:hidden;text-align:center}
.serif{font-family:Lora,serif;font-weight:700;letter-spacing:-.025em}
.btn{display:inline-block;background:${P.acc};color:${P.bg};font:800 56px Inter,sans-serif;padding:32px 70px;border-radius:999px}
.foot{position:absolute;left:0;right:0;bottom:80px;font:700 34px Inter,sans-serif;letter-spacing:.08em;color:${P.acc}}
</style></head><body>${body}<div class="foot">underfiftyfinds.github.io</div></body></html>`;

const scenes = [];
const vis = spec.visual && ICON[spec.visual] ? `<div style="margin-top:60px">${ICON[spec.visual](P.ink, P.acc)}</div>` : '';
scenes.push({ d: 2.4, html: page(`<div class="serif" style="font-size:138px;line-height:1;padding:150px 70px 0">${esc(spec.hook)}</div>${vis}`) });
(spec.picks || []).slice(0, 3).forEach((p, i) => scenes.push({ d: 1.9, html: page(
  `<div class="serif" style="font-size:300px;line-height:1;color:${P.acc};padding-top:330px">0${i + 1}</div>
   <div class="serif" style="font-size:118px;line-height:1.05;padding:40px 80px 0">${esc(p)}</div>`) }));
scenes.push({ d: 2.6, html: page(
  `<div class="serif" style="font-size:120px;line-height:1.02;padding:360px 80px 90px">${esc(spec.end || '+ more on the list')}</div>
   <span class="btn">${esc(spec.cta || 'See the full list →')}</span>`) });

(async () => {
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 1000, height: 1500 } });
  for (let i = 0; i < scenes.length; i++) {
    await pg.setContent(scenes[i].html); await pg.waitForTimeout(200);
    await pg.screenshot({ path: `${tmp}/s${i}.jpg`, type: 'jpeg', quality: 92 });
  }
  await b.close();
  fs.copyFileSync(`${tmp}/s0.jpg`, cover);
  const list = [];
  scenes.forEach((s, i) => {
    const part = `${tmp}/p${i}.tmp.mp4`, fin = `${tmp}/p${i}.mp4`;
    const n = Math.round(s.d * 30);
    // gentle push-in + quick fade in from the background colour (reads as a crossfade, since every scene shares the bg)
    const vf = `zoompan=z='1+0.0009*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${n}:s=1000x1500:fps=30,` +
               `fade=t=in:st=0:d=0.25:color=${P.bg.replace('#', '0x')},format=yuv420p`;
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', `${tmp}/s${i}.jpg`, '-vf', vf, '-frames:v', String(n),
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', '30', part]);
    fs.renameSync(part, fin); list.push(`file '${fin}'`);
  });
  fs.writeFileSync(`${tmp}/list.txt`, list.join('\n'));
  const tmpOut = out.replace(/\.mp4$/, '.tmp.mp4');
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', `${tmp}/list.txt`, '-c', 'copy', '-movflags', '+faststart', tmpOut]);
  fs.renameSync(tmpOut, out);
  console.log('wrote', out, cover);
})();
