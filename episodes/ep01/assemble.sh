#!/usr/bin/env bash
# Собирает серию: clips/01.mp4..20.mp4 + audio/narration.mp3 (+ audio/music.mp3, audio/sfx/*.mp3 опционально)
# -> final_ep01_tiktok.mp4 (1080x1920, 30fps, H.264/AAC, субтитры вшиты)
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
: > build/list.txt
tail -n +2 scenes.tsv | while IFS=$'\t' read -r id dur _rest; do
  src="clips/$id.mp4"
  if [[ -f $src ]]; then
    ffmpeg -y -loglevel error -stream_loop -1 -i "$src" -t "$dur" -an \
      -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p" \
      -c:v libx264 -crf 18 "build/$id.mp4"
  else  # нет клипа — ставим кадр-заглушку / картинку refs/$id.png с медленным зумом
    img="refs/$id.png"; [[ -f $img ]] || img="refs/hallway.png"
    ffmpeg -y -loglevel error -loop 1 -i "$img" -t "$dur" \
      -vf "scale=1188:2112,zoompan=z='min(zoom+0.0008,1.1)':d=1:s=1080x1920:fps=30,format=yuv420p" \
      -c:v libx264 -crf 18 "build/$id.mp4"
  fi
  echo "file '$id.mp4'" >> build/list.txt
done
ffmpeg -y -loglevel error -f concat -safe 0 -i build/list.txt -c copy build/video.mp4

STYLE="FontName=DejaVu Sans,Bold=1,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV=95"
inputs=(-i build/video.mp4 -i audio/narration.mp3); filt="[1:a]volume=1.0[a1]"; mix="[a1]"; n=2
if [[ -f audio/music.mp3 ]]; then inputs+=(-stream_loop -1 -i audio/music.mp3); filt+=";[$n:a]volume=0.18[a$n]"; mix+="[a$n]"; n=$((n+1)); fi
ffmpeg -y -loglevel error "${inputs[@]}" \
  -filter_complex "$filt;${mix}amix=inputs=$((n-1)):duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[aout];[0:v]subtitles=subtitles.srt:force_style='$STYLE'[vout]" \
  -map "[vout]" -map "[aout]" -c:v libx264 -crf 18 -preset slow -c:a aac -b:a 192k -shortest \
  -movflags +faststart final_ep01_tiktok.mp4
echo "Готово: $(pwd)/final_ep01_tiktok.mp4"
