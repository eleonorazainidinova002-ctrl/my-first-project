// Рендерит части мультфильма в MP4 1080x1920: кадры из shorts.html#export → ffmpeg + звук из audio.py
const {chromium}=require('playwright');const {spawn,execFileSync}=require('child_process');const fs=require('fs');const path=require('path');
const FPS=24,DIR=__dirname,OUT=path.join(DIR,'..','video'),TMP=process.env.TMPDIR||'/tmp';
const parts=(process.argv[2]||'0,1,2,3').split(',').map(Number);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2});
 await p.goto('file://'+path.join(DIR,'..','shorts.html')+'#export');await p.evaluate(()=>READY);
 const FILM=await p.evaluate(()=>FILM);
 for(const pi of parts){const F=FILM[pi],js=path.join(TMP,`part${pi}.json`),wav=path.join(TMP,`part${pi}.wav`),mp4=path.join(OUT,`chast-${pi+1}.mp4`);
  fs.writeFileSync(js,JSON.stringify({...F,pi}));execFileSync('python3',[path.join(DIR,'audio.py'),js,wav]);
  const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',String(FPS),'-i','-','-i',wav,'-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',mp4],{stdio:['pipe','inherit','inherit']});
  const N=Math.ceil(F.len*FPS);
  for(let f=0;f<N;f++){await p.evaluate(([a,t])=>renderAt(a,t),[pi,f/FPS]);const img=await p.screenshot({type:'jpeg',quality:90});if(!ff.stdin.write(img))await new Promise(r=>ff.stdin.once('drain',r));if(f%240===0)console.log(`часть ${pi+1}: ${f}/${N}`)}
  ff.stdin.end();await new Promise(r=>ff.on('close',r));console.log('готово',mp4)}
 await b.close()})();
