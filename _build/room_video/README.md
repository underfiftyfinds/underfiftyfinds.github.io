# Room makeover videos ("Setting up a dorm for $100")

Original, code-drawn isometric room videos, 1080x1920, 15 s, 30 fps. No AI images, no Amazon photos, no trademarks.
Items and prices come from the Room Builder's plan for that room and budget (dorm $100 = 5 items, $95 max).

Render (from this folder):
1. `python3 -m http.server 8768` (serves index.html and the fonts)
2. `PW=<playwright path> node frames.js "0.9,4.6,9.6,11.2,14.5"` to check stills first
3. `PW=<playwright path> node render.js` -> video_tmp.mp4 (silent)
4. Sound effects: generated with numpy (pops, thuds, chimes), muxed with `ffmpeg -c:v copy`.

Fonts: Unbounded and Onest (SIL Open Font License).

## Version 2 (Jan 1, 2027), based on the "Top faceless home video formats" research
`rooms2.html?room=dorm|kitchen|bathroom&hook=challenge|contrast|pov|build&ep=N&cta=tt|ig|web`
- Full frame from frame 0; first item lands at 0.35 s (sticker on screen inside 1 s).
- Rotating hooks; "$100 ROOM EP NN" series badge.
- Receipt payoff (items, "Up to $X", "$Y to spare") + "Would you live here? Rate it 1 to 10" prompt.
- 1.2 s end card with a per-platform CTA (TikTok: "Full list: link in bio"; Instagram: "Comment DORM"), then a 0.3 s crossfade back to frame 0 so the video loops.
- Render: `node render3.js <room> "<query>"`, sound: `python3 sfx.py <items> <t_end> <dur> <out.wav> 0.35 <t_rec>`, mux with `-map_metadata -1`.
