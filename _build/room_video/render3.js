const {chromium}=require(process.env.PW);const {spawn}=require('child_process');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
const room=process.argv[2]||'dorm';await p.goto('http://localhost:8768/rooms2.html?room='+room+'&'+(process.argv[3]||''));await p.evaluate(()=>window.fontsReady);
const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate','30','-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-r','30',`v2_${room}_${(process.argv[3]||'x').replace(/[^a-z0-9]/g,'')}.mp4`],{stdio:['pipe','inherit','inherit']});
const DUR=await p.evaluate(()=>window.DUR);const N=Math.round(DUR*30);console.log(room,DUR,N);for(let i=0;i<N;i++){const b64=await p.evaluate(t=>{renderAt(t);return document.getElementById('c').toDataURL('image/jpeg',0.92).split(',')[1]},i/30);
 if(!ff.stdin.write(Buffer.from(b64,'base64')))await new Promise(r=>ff.stdin.once('drain',r));}
ff.stdin.end();await new Promise(r=>ff.on('close',c=>{console.log('ffmpeg',c);r()}));await b.close()})();
