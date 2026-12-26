#!/bin/bash
# Builds the private review page into post/page/ (gitignored): stills, soundtrack, preview, full source as text.
cd "$(dirname "$0")/.."; P=post/page; mkdir -p $P/src; rm -f $P/src/*
for i in 1 2 3 4; do [ -f video/out/contact_$i.jpg ] && ffmpeg -y -v error -i video/out/contact_$i.jpg -vf scale=1600:-2 -q:v 4 $P/stills_$i.jpg; done
ffmpeg -y -v error -i audio/out/mix.mp3 -b:a 128k $P/soundtrack.mp3
[ -f audio/out-jam/mix.mp3 ] && ffmpeg -y -v error -i audio/out-jam/mix.mp3 -b:a 128k $P/soundtrack-jam.mp3
for d in src story audio video post; do
  for f in $(git ls-files -co --exclude-standard $d | grep -E '\.(py|js|md|json|sh|html)$' | grep -v 'motion.json\|package-lock'); do echo "===== $f ====="; cat "$f"; echo; done > $P/src/$d.txt
done
python3 - <<'P'
import os,json,html
s=json.load(open('audio/story.json'));P='post/page'
L=''.join(f"<li>{html.escape(l['say'])}</li>" for l in s['lines'])
F=''.join(f'<li><a href="src/{f}">{f[:-4]}</a></li>' for f in sorted(os.listdir(P+'/src')))
v=''.join(f'<h2>Preview, {n}</h2><video controls playsinline src="{f}"></video>' for f,n in (('preview.mp4','main cut'),('preview-jam.mp4','Jamaican cut')) if os.path.exists(f'{P}/{f}'))
J=''.join(f"<li>{html.escape(l['say'])}</li>" for l in json.load(open('audio/story-jam.json'))['lines'])
I=''.join(f'<img src="stills_{i}.jpg" alt="Stills, part {i}">' for i in range(1,5) if os.path.exists(f'{P}/stills_{i}.jpg'))
open(P+'/index.html','w').write(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Piano Reel review</title><style>body{{margin:0;background:#14110f;color:#eee4d8;font:16px/1.5 system-ui,sans-serif}}main{{max-width:900px;margin:auto;padding:24px 16px}}h1{{font-size:28px}}h2{{margin-top:36px;color:#FFBA6E;font-size:20px}}img{{width:100%;display:block;margin:12px 0;border-radius:6px}}video{{width:min(360px,100%);border-radius:8px}}audio{{width:100%}}a{{color:#FFBA6E}}ul{{columns:2;padding-left:18px;font-size:14px;overflow-wrap:anywhere}}</style></head><body><main><h1>Piano Reel: review page</h1>{v}<h2>Soundtrack</h2><audio controls src="soundtrack.mp3"></audio><p>Jamaican cut</p><audio controls src="soundtrack-jam.mp3"></audio><h2>Script</h2><ol>{L}</ol><h2>Script, Jamaican cut</h2><ol>{J}</ol><h2>Stills</h2>{I}<h2>Source</h2><ul>{F}</ul></main></body></html>''')
P
du -sh $P; find $P -type f | wc -l
