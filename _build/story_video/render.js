const {chromium}=require(process.env.PW);const {spawn}=require('child_process');const fs=require('fs');
(async()=>{const v=process.argv[2];const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('http://localhost:8769/story.html?v='+v);await p.evaluate(()=>window.fontsReady);
const info=await p.evaluate(()=>({DUR:window.DUR,T_END:window.T_END,EV:window.EVENTS}));fs.writeFileSync(`ev_${v}.json`,JSON.stringify(info));
const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate','30','-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-r','30',`vid_${v}.mp4`],{stdio:['pipe','inherit','inherit']});
const N=Math.round(info.DUR*30);for(let i=0;i<N;i++){const b64=await p.evaluate(t=>{renderAt(t);return document.getElementById('c').toDataURL('image/jpeg',0.92).split(',')[1]},i/30);if(!ff.stdin.write(Buffer.from(b64,'base64')))await new Promise(r=>ff.stdin.once('drain',r));}
ff.stdin.end();await new Promise(r=>ff.on('close',c=>{console.log(v,'frames',N,'ffmpeg',c);r()}));await b.close()})();
