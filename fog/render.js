const {chromium}=require('playwright');const {spawn}=require('child_process');
(async()=>{
  const dir=process.argv[2], fps=30;
  const b=await chromium.launch();const p=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2});
  await p.goto('file://'+dir+'/scene.html?t=0');
  const total=await p.evaluate(()=>TOTAL);const n=Math.round(total*fps);
  const ff=spawn('ffmpeg',['-loglevel','error','-y','-f','image2pipe','-framerate',String(fps),'-i','-','-i',dir+'/narration.mp3',
    '-c:v','libx264','-pix_fmt','yuv420p','-preset','medium','-crf','20','-c:a','aac','-b:a','160k','-movflags','+faststart','-t',String(total),dir+'/'+(process.argv[3]||'part1.mp4')],{stdio:['pipe','inherit','inherit']});
  const t0=Date.now();
  for(let i=0;i<n;i++){
    await p.evaluate(t=>render(t),i/fps);
    const buf=await p.screenshot({type:'jpeg',quality:92});
    if(!ff.stdin.write(buf)) await new Promise(r=>ff.stdin.once('drain',r));
    if(i%300===0) console.log(i,'/',n,((Date.now()-t0)/1000).toFixed(0)+'s');
  }
  ff.stdin.end();await new Promise(r=>ff.on('close',r));await b.close();console.log('done');
})();
