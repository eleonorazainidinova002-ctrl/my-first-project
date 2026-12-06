// Сборка вертикального видео-истории: озвучка → таймлайн → кадры → mp4.
// Запуск: PIPER=/path/to/piper PIPER_MODEL=/path/ru_RU-dmitri-medium.onnx node build.js [story.json] [out.mp4]
const fs = require('fs');
const path = require('path');
const { execFileSync, spawn } = require('child_process');
const { chromium } = require('playwright');

const FPS = 30, W = 1080, H = 1920;
const storyPath = path.resolve(process.argv[2] || path.join(__dirname, 'story.json'));
const outPath = path.resolve(process.argv[3] || path.join(__dirname, 'out', 'video.mp4'));
const work = path.join(path.dirname(outPath), 'work');
fs.mkdirSync(work, { recursive: true });
const story = JSON.parse(fs.readFileSync(storyPath, 'utf8'));

const PIPER = process.env.PIPER || 'piper';
const MODEL = process.env.PIPER_MODEL;
const LEN = process.env.PIPER_LENGTH || '1.08';

function dur(f) {
  return parseFloat(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]).toString());
}
function speak(text, file) {
  if (fs.existsSync(file)) return;
  const clean = text.replace(/[«»]/g, '');
  execFileSync(PIPER, ['-m', MODEL, '--length-scale', LEN, '--sentence-silence', '0.25', '-f', file], { input: clean, stdio: ['pipe', 'ignore', 'inherit'] });
  // обрезаем тишину по краям, чтобы тайминги субтитров были точнее
  const tmp = file + '.trim.wav';
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', file, '-af',
    'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse', tmp]);
  fs.renameSync(tmp, file);
}

// 1. Озвучка и таймлайн
const PRE = 0.35, GAP = 0.3, TAIL = 0.45;
let t = 0.2;
const clips = [];
const scenes = story.scenes.map((sc, si) => {
  const start = t;
  t += PRE;
  const lines = sc.lines.map((text, li) => {
    const f = path.join(work, `s${si}_l${li}.wav`);
    speak(text, f);
    const d = dur(f);
    const words = text.split(/\s+/).filter(w => /[\p{L}\d]/u.test(w));
    const weights = words.map(w => w.replace(/[^\p{L}\d]/gu, '').length + 2.5);
    const total = weights.reduce((a, b) => a + b, 0);
    let acc = t;
    const ws = words.map((w, i) => { const s = acc; acc += d * weights[i] / total; return { w, s, e: acc }; });
    const line = { text, start: t, end: t + d, words: ws };
    clips.push({ f, at: t });
    t += d + GAP;
    return line;
  });
  t += TAIL - GAP;
  return { ...sc, start, end: t, lines };
});
const ctaStart = t, ctaDur = 3.8;
const total = ctaStart + ctaDur;
const timeline = { story, scenes, cta: { start: ctaStart, end: total }, total, W, H, FPS };
fs.writeFileSync(path.join(work, 'timeline.json'), JSON.stringify(timeline, null, 1));
console.log(`Длительность: ${total.toFixed(1)} c, сцен: ${scenes.length}`);

// 2. Звук: голос + низкий гул + удары на карточках
const hits = [];
scenes.forEach(sc => { if (sc.card) hits.push(sc.lines[sc.card.at].start); });
hits.push(ctaStart);
const args = ['-y', '-loglevel', 'error'];
clips.forEach(c => args.push('-i', c.f));
const BG = process.env.BG_SOUND; // свой фоновый звук (любой аудио/видеофайл), зацикливается
if (BG) args.push('-stream_loop', '-1', '-t', String(total), '-i', BG);
else args.push('-f', 'lavfi', '-t', String(total), '-i', 'anoisesrc=color=brown:amplitude=0.5:seed=7');
args.push('-f', 'lavfi', '-t', String(total), '-i', 'sine=frequency=55:sample_rate=44100');
hits.forEach(() => args.push('-f', 'lavfi', '-t', '1.6', '-i', 'sine=frequency=48:sample_rate=44100'));
const n = clips.length;
let fc = '';
clips.forEach((c, i) => { fc += `[${i}:a]aresample=44100,aformat=channel_layouts=mono,adelay=${Math.round(c.at * 1000)}:all=1,volume=1.6[v${i}];`; });
const BGVOL = process.env.BG_VOLUME || '0.55';
if (BG) fc += `[${n}:a]aresample=44100,aformat=channel_layouts=mono,loudnorm=I=-20:TP=-3,volume=${BGVOL}[nz];[${n + 1}:a]volume=0[dr];`;
else fc += `[${n}:a]lowpass=f=180,volume=0.10[nz];[${n + 1}:a]volume=0.05,tremolo=f=0.2:d=0.6[dr];`;
hits.forEach((h, i) => { fc += `[${n + 2 + i}:a]afade=t=out:st=0:d=1.5,volume=0.9,adelay=${Math.round(h * 1000)}:all=1[h${i}];`; });
const labels = clips.map((_, i) => `[v${i}]`).join('') + '[nz][dr]' + hits.map((_, i) => `[h${i}]`).join('');
fc += `${labels}amix=inputs=${n + 2 + hits.length}:normalize=0,alimiter=limit=0.9,apad=whole_dur=${total}[a]`;
const audio = path.join(work, 'audio.wav');
args.push('-filter_complex', fc, '-map', '[a]', '-ac', '2', '-ar', '44100', '-t', String(total), audio);
execFileSync('ffmpeg', args, { stdio: 'inherit' });

// REMUX=готовое_видео.mp4 — только заменить звук, без перерисовки кадров
if (process.env.REMUX) {
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', process.env.REMUX, '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', outPath], { stdio: 'inherit' });
  console.log('Готово:', outPath); process.exit(0);
}

// 3. Кадры через Chromium → ffmpeg
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'render.html'));
  await page.evaluate(tl => window.setup(tl), timeline);
  await page.evaluate(() => document.fonts.ready);
  const frames = Math.ceil(total * FPS);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-i', audio, '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k',
    '-shortest', '-movflags', '+faststart', outPath], { stdio: ['pipe', 'inherit', 'inherit'] });
  const only = process.env.ONLY_FRAMES; // для превью: список секунд через запятую
  if (only) {
    for (const s of only.split(',')) {
      const url = await page.evaluate(x => window.frame(x), parseFloat(s));
      fs.writeFileSync(path.join(work, `preview_${s}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
    }
    ff.stdin.end(); ff.kill(); await browser.close(); return;
  }
  for (let i = 0; i < frames; i++) {
    const url = await page.evaluate(x => window.frame(x), i / FPS);
    const ok = ff.stdin.write(Buffer.from(url.split(',')[1], 'base64'));
    if (!ok) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 150 === 0) process.stdout.write(`кадр ${i}/${frames}\n`);
  }
  ff.stdin.end();
  await new Promise(r => ff.on('close', r));
  await browser.close();
  console.log('Готово:', outPath);
})();
