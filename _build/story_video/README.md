# Story videos (voice + captions + game mechanics), Jan 1, 2027
Three concepts from the "make people stop scrolling" brainstorm:
- `over`: "$100 dorm without going over?" (over-budget moment, buzzer, swap)
- `compare`: "$100 dorm vs $300 dorm" (cap jumps to $300, vote "$100 or $300")
- `found`: "5 dorm things under $20 that matter" (numbered, gloomy-to-cozy lighting)
All include the ginger cat mascot and karaoke captions.

Voice: Kokoro (open-source, Apache-2.0, free, runs locally). Model files from
github.com/thewh1teagle/kokoro-onnx releases (model-files-v1.0). Default voice `am_adam`, speed 1.1.
Steps: `python3 voice.py am_adam 1.1` -> timing.json (+ `timing.js` = "window.TIMING=" + json);
serve this folder (`python3 -m http.server 8769`), `node render.js <v>`, `python3 mix.py <v>`, then mux with ffmpeg.
