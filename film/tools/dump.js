// Выгружает таймлайн мультфильма (сцены, субтитры, кто говорит) в JSON для озвучки
const {chromium}=require('playwright');const path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://'+path.join(__dirname,'..','shorts.html')+'#export');
 console.log(JSON.stringify(await p.evaluate(()=>FILM)));await b.close()})();
