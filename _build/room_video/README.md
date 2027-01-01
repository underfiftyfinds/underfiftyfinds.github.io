# Room makeover videos ("Setting up a dorm for $100")

Original, code-drawn isometric room videos, 1080x1920, 15 s, 30 fps. No AI images, no Amazon photos, no trademarks.
Items and prices come from the Room Builder's plan for that room and budget (dorm $100 = 5 items, $95 max).

Render (from this folder):
1. `python3 -m http.server 8768` (serves index.html and the fonts)
2. `PW=<playwright path> node frames.js "0.9,4.6,9.6,11.2,14.5"` to check stills first
3. `PW=<playwright path> node render.js` -> video_tmp.mp4 (silent)
4. Sound effects: generated with numpy (pops, thuds, chimes), muxed with `ffmpeg -c:v copy`.

Fonts: Unbounded and Onest (SIL Open Font License).
