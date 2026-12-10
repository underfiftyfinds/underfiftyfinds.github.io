// Video pin renderer v2.2 (2026-12-09: no zoompan jitter, PNG backgrounds, crf 16). Usage: node _build/video2.js spec.json out.mp4
// Output: out.mp4 (1080x1920 9:16, 30 fps, ~10 s, silent H.264, faststart) + out-cover.jpg (the hook frame = pin cover).
// Research-based rules (Pinterest + Shopify + Sprout, Dec 2026):
//  - 9:16 1080x1920 is Pinterest's recommended video size; keep all text inside the middle 2:3 area (y 150-1770) so feed crops never cut it.
//  - 6-15 s performs best; front-load the promise in the first second (the hook frame is also the cover).
//  - Most people watch muted: every scene is readable on-screen text, no audio needed.
//  - Show, don't just tell: one visual per scene, motion on every scene (the main text slides up/fades in; no zoompan push-in, it jittered).
// spec: {"palette":{"bg","ink","acc"}, "hook":"Stocking stuffers under $15", "visual":"stocking"|"gift"|"mug"|null,
//        "picks":["Grippy cozy socks","Clip-on book light","Pickle candles"], "end":"+ 10 more picks", "cta":"See all 13 →"}
const { chromium } = require(process.env.PW || 'playwright');
const { execFileSync } = require('child_process');
const fs = require('fs'), path = require('path'), os = require('os');

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = path.resolve(process.argv[3]);
const cover = out.replace(/\.mp4$/, '-cover.jpg');
const P = spec.palette || { bg: '#B3202A', ink: '#FFF7EE', acc: '#F2C14E' };
const W = 1080, H = 1920, FPS = 30;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'vid2-'));

const ICON = {
  stocking: (c, a) => `<svg viewBox="0 0 200 260" width="480" height="624"><path d="M60 20h80v120c0 10 5 18 15 24l25 15c20 12 15 52-12 52-10 0-18-3-26-8l-60-36C66 180 60 168 60 155z" fill="${c}"/><rect x="50" y="10" width="100" height="40" rx="12" fill="${a}"/><circle cx="100" cy="95" r="10" fill="${a}" opacity=".8"/><circle cx="85" cy="125" r="6" fill="${a}" opacity=".6"/></svg>`,
  gift: (c, a) => `<svg viewBox="0 0 200 200" width="500" height="500"><rect x="25" y="80" width="150" height="110" rx="10" fill="${c}"/><rect x="15" y="55" width="170" height="40" rx="10" fill="${c}" opacity=".85"/><rect x="88" y="55" width="24" height="135" fill="${a}"/><path d="M100 55c-20-35-60-30-50-5 5 12 30 8 50 5zM100 55c20-35 60-30 50-5-5 12-30 8-50 5z" fill="${a}"/></svg>`,
  mug: (c, a) => `<svg viewBox="0 0 200 200" width="460" height="460"><rect x="35" y="55" width="105" height="120" rx="14" fill="${c}"/><path d="M140 85h18a22 22 0 0 1 0 44h-18" fill="none" stroke="${c}" stroke-width="14"/><path d="M70 20c-8 10 8 18 0 28M100 15c-8 10 8 18 0 28" stroke="${a}" stroke-width="7" fill="none" stroke-linecap="round"/><rect x="35" y="100" width="105" height="18" fill="${a}"/></svg>`,
};
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const css = `*{margin:0;box-sizing:border-box}html,body{background:transparent}
.f{width:${W}px;height:${H}px;position:relative;overflow:hidden;text-align:center;color:${P.ink};font-family:Inter,sans-serif}
.bg{background:${P.bg}}.serif{font-family:Lora,serif;font-weight:700;letter-spacing:-.025em}
.btn{display:inline-block;background:${P.acc};color:${P.bg};font:800 62px Inter,sans-serif;padding:36px 78px;border-radius:999px}
.foot{position:absolute;left:0;right:0;bottom:230px;font:700 38px Inter,sans-serif;letter-spacing:.08em;color:${P.acc}}
.dots{position:absolute;left:0;right:0;top:200px;font:800 34px Inter,sans-serif;letter-spacing:.3em;color:${P.acc};opacity:.9}`;
const frame = (inner, bg = true) => `<html><head><style>${css}</style></head><body><div class="f${bg ? ' bg' : ''}">${inner}</div></body></html>`;
const foot = `<div class="foot">underfiftyfinds.github.io</div>`;
const picks = (spec.picks || []).slice(0, 3);
const dots = i => `<div class="dots">${picks.map((_, j) => j === i ? '●' : '○').join(' ')}</div>`;

// Each scene = a background layer (static, gets a slow push-in) + an optional foreground layer (slides up + fades in).
const scenes = [];
const vis = spec.visual && ICON[spec.visual] ? ICON[spec.visual](P.ink, P.acc) : '';
scenes.push({ d: 2.5, // HOOK: the promise is readable from frame 1 (this frame is the cover)
  bg: frame(`<div class="serif" style="position:absolute;left:70px;right:70px;top:300px;font-size:150px;line-height:1">${esc(spec.hook)}</div>
             <div style="position:absolute;left:0;right:0;top:880px">${vis}</div>${foot}`) });
picks.forEach((p, i) => scenes.push({ d: 1.9,
  bg: frame(`${dots(i)}<div class="serif" style="position:absolute;left:0;right:0;top:470px;font-size:330px;line-height:1;color:${P.acc}">0${i + 1}</div>${foot}`),
  fg: frame(`<div class="serif" style="position:absolute;left:80px;right:80px;top:900px;font-size:128px;line-height:1.04">${esc(p)}</div>`, false) }));
scenes.push({ d: 2.6,
  bg: frame(`<div class="serif" style="position:absolute;left:80px;right:80px;top:560px;font-size:132px;line-height:1.02">${esc(spec.end || '+ more on the list')}</div>${foot}`),
  fg: frame(`<div style="position:absolute;left:0;right:0;top:1060px"><span class="btn">${esc(spec.cta || 'See the full list →')}</span></div>`, false) });

const ff = args => execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...args]);
(async () => {
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: W, height: H } });
  for (let i = 0; i < scenes.length; i++) {
    await pg.setContent(scenes[i].bg); await pg.waitForTimeout(150);
    await pg.screenshot({ path: `${tmp}/b${i}.png` });
    if (scenes[i].fg) {
      await pg.setContent(scenes[i].fg); await pg.waitForTimeout(150);
      await pg.screenshot({ path: `${tmp}/f${i}.png`, omitBackground: true });
    }
  }
  await b.close();
  await (async()=>{ const { execFileSync } = require('child_process'); execFileSync('ffmpeg',['-y','-v','error','-i',`${tmp}/b0.png`,'-q:v','2',cover]); })();
  const list = [];
  scenes.forEach((s, i) => {
    const n = Math.round(s.d * FPS), part = `${tmp}/p${i}.tmp.mp4`, fin = `${tmp}/p${i}.mp4`;
    // v2.2: no zoompan push-in. zoompan rounds its crop to whole pixels, which made every frame jitter 1-2 px (looked shaky).
    const push = `loop=-1:1,trim=duration=${s.d},setpts=N/${FPS}/TB,fps=${FPS}`;
    const fadeBg = `fade=t=in:st=0:d=0.2:color=${P.bg.replace('#', '0x')}`;
    const enc = ['-frames:v', String(n), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(FPS), part];
    if (s.fg) {
      ff(['-framerate', String(FPS), '-i', `${tmp}/b${i}.png`, '-loop', '1', '-framerate', String(FPS), '-t', String(s.d), '-i', `${tmp}/f${i}.png`, '-filter_complex',
        `[0:v]${push},${fadeBg}[b];[1:v]format=rgba,fade=t=in:st=0.12:d=0.35:alpha=1[f];` +
        `[b][f]overlay=x=0:y='if(lt(t,0.12),70,max(0,70-70*(t-0.12)/0.35))':eval=frame,format=yuv420p`, ...enc]);
    } else {
      ff(['-framerate', String(FPS), '-i', `${tmp}/b${i}.png`, '-vf', `${push},${fadeBg},format=yuv420p`, ...enc]);
    }
    fs.renameSync(part, fin); list.push(`file '${fin}'`);
  });
  fs.writeFileSync(`${tmp}/list.txt`, list.join('\n'));
  const tmpOut = out.replace(/\.mp4$/, '.tmp.mp4');
  ff(['-f', 'concat', '-safe', '0', '-i', `${tmp}/list.txt`, '-c', 'copy', '-movflags', '+faststart', tmpOut]);
  fs.renameSync(tmpOut, out);
  console.log('wrote', out, cover);
})();
