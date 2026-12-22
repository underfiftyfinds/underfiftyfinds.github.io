#!/usr/bin/env python3
"""Story video renderer (2026-12-22): TikTok "storytime over gameplay" format, all original art.

Full-screen original "satisfying run" (a glowing ball bouncing across floating blocks,
coins, sparkles) with big pop-in captions telling a short POV story. No game footage,
no game characters, no voice (add the platform's own text-to-speech when posting).

Usage: python3 _build/story_video.py spec.json out.mp4
spec: {"story": [["caption text", seconds], ...], "end": "end card line", "seed": 7,
       "sky": ["#2B1A5E", "#5B3FD1"]}
"""
import json, math, os, random, subprocess, sys
import cairocffi as cairo

W, H, FPS = 1080, 1920, 30
SITE = "underfiftyfinds.github.io"


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def build_world(seed, length_px):
    rnd = random.Random(seed)
    plats, x, y = [], -400, 1350
    palette = ["#FF5D8F", "#FFC93C", "#3EC1D3", "#7BD389", "#FF8A3D", "#A66CFF"]
    while x < length_px:
        w = rnd.randint(260, 520)
        plats.append({"x": x, "w": w, "y": y, "c": rnd.choice(palette)})
        x += w + rnd.randint(150, 260)
        y = max(1180, min(1520, y + rnd.choice([-110, -60, 0, 60, 110])))
    return plats


def ball_pos(px, plats):
    """Ball center y at world x: rolls on blocks, arcs over gaps."""
    for i, p in enumerate(plats):
        if p["x"] <= px <= p["x"] + p["w"]:
            return p["y"] - 46, 0.0
        if i + 1 < len(plats):
            q = plats[i + 1]
            a, b = p["x"] + p["w"], q["x"]
            if a < px < b:
                t = (px - a) / (b - a)
                y0, y1 = p["y"] - 46, q["y"] - 46
                return y0 + (y1 - y0) * t - 230 * 4 * t * (1 - t), t
    return 1300, 0.0


def wrap(ctx, text, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if ctx.text_extents(trial)[4] > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def caption(ctx, text, cy, scale, size=96, fill=(1, 1, 1)):
    ctx.save()
    ctx.select_font_face("Poppins", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    lines = wrap(ctx, text, W - 160)
    lh = size * 1.12
    ctx.translate(W / 2, cy)
    ctx.scale(scale, scale)
    top = -lh * len(lines) / 2 + size * 0.8
    for k, ln in enumerate(lines):
        ext = ctx.text_extents(ln)
        x, y = -ext[4] / 2 - ext[0], top + k * lh
        ctx.move_to(x, y); ctx.text_path(ln)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_source_rgb(0, 0, 0); ctx.set_line_width(size * 0.17); ctx.stroke_preserve()
        ctx.set_source_rgb(*fill); ctx.fill()
    ctx.restore()


def main(spec_path, out):
    spec = json.load(open(spec_path))
    story = spec["story"]
    end_line = spec.get("end", "")
    end_d = 2.6 if end_line else 0
    total = sum(d for _, d in story) + end_d
    nframes = int(round(total * FPS))
    speed = 420  # px per second
    plats = build_world(spec.get("seed", 7), speed * total + 2000)
    sky0, sky1 = [hexrgb(c) for c in spec.get("sky", ["#22165A", "#5B3FD1"])]
    rnd = random.Random(3)
    stars = [(rnd.uniform(0, 4000), rnd.uniform(0, 1100), rnd.uniform(2, 6)) for _ in range(140)]
    coins = []
    for i in range(len(plats) - 1):
        a, b = plats[i]["x"] + plats[i]["w"], plats[i + 1]["x"]
        mx = (a + b) / 2
        coins.append({"x": mx, "y": ball_pos(mx, plats)[0], "got": None})
    trail = []

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    tmp = out[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    starts, acc = [], 0
    for _, d in story:
        starts.append(acc); acc += d

    for f in range(nframes):
        t = f / FPS
        bx = 200 + speed * t
        by, arc = ball_pos(bx, plats)
        cam = bx - 330
        # sky
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgb(0, *sky0); g.add_color_stop_rgb(1, *sky1)
        ctx.set_source(g); ctx.paint()
        for sx, sy, r in stars:
            x = (sx - cam * 0.15) % 4000 - 200
            if -10 < x < W + 10:
                ctx.set_source_rgba(1, 1, 1, 0.35 + 0.25 * math.sin(t * 3 + sx))
                ctx.arc(x, sy, r * 0.5, 0, 2 * math.pi); ctx.fill()
        # far hills (parallax)
        ctx.set_source_rgba(1, 1, 1, 0.07)
        for k in range(-1, 6):
            hx = k * 520 - (cam * 0.35) % 520
            ctx.arc(hx, 1720, 360, math.pi, 2 * math.pi); ctx.fill()
        # blocks
        for p in plats:
            x = p["x"] - cam
            if x > W or x + p["w"] < -50:
                continue
            r, gg, b = hexrgb(p["c"])
            bg = cairo.LinearGradient(0, p["y"], 0, H)
            bg.add_color_stop_rgb(0, r * 0.88, gg * 0.88, b * 0.88)
            bg.add_color_stop_rgb(1, r * 0.4, gg * 0.4, b * 0.4)
            ctx.set_source(bg); ctx.rectangle(x, p["y"] + 26, p["w"], H - p["y"]); ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.10)
            for sy in range(int(p["y"]) + 90, H, 120):
                ctx.rectangle(x + 18, sy, p["w"] - 36, 14); ctx.fill()
            ctx.set_source_rgb(r, gg, b)
            ctx.rectangle(x, p["y"], p["w"], 30); ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.35)
            ctx.rectangle(x, p["y"], p["w"], 7); ctx.fill()
        # coins + sparkles
        for c in coins:
            x = c["x"] - cam
            if c["got"] is None and abs(c["x"] - bx) < 40:
                c["got"] = t
            if c["got"] is None:
                if -40 < x < W + 40:
                    sq = abs(math.cos(t * 4 + c["x"]))
                    ctx.save(); ctx.translate(x, c["y"]); ctx.scale(max(0.2, sq), 1)
                    ctx.set_source_rgb(1, 0.82, 0.2); ctx.arc(0, 0, 26, 0, 2 * math.pi); ctx.fill()
                    ctx.set_source_rgb(1, 0.95, 0.6); ctx.arc(0, 0, 14, 0, 2 * math.pi); ctx.fill()
                    ctx.restore()
            elif t - c["got"] < 0.5:
                k = (t - c["got"]) / 0.5
                for a in range(10):
                    ang = a * math.pi / 5
                    rr = 20 + 110 * k
                    ctx.set_source_rgba(1, 0.9, 0.4, 1 - k)
                    ctx.arc(x + math.cos(ang) * rr, c["y"] + math.sin(ang) * rr, 9 * (1 - k) + 2, 0, 2 * math.pi)
                    ctx.fill()
        # ball trail + ball
        trail.append((bx, by)); trail[:] = trail[-10:]
        for k, (tx, ty) in enumerate(trail):
            ctx.set_source_rgba(1, 1, 1, 0.05 + 0.04 * k)
            ctx.arc(tx - cam, ty, 20 + k * 2.4, 0, 2 * math.pi); ctx.fill()
        rg = cairo.RadialGradient(bx - cam, by, 10, bx - cam, by, 110)
        rg.add_color_stop_rgba(0, 1, 1, 0.8, 0.55); rg.add_color_stop_rgba(1, 1, 1, 0.8, 0)
        ctx.set_source(rg); ctx.arc(bx - cam, by, 110, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(1, 1, 1); ctx.arc(bx - cam, by, 44, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(1, 0.85, 0.3); ctx.arc(bx - cam - 8, by - 8, 26, 0, 2 * math.pi); ctx.fill()
        # caption
        if t < total - end_d:
            i = max(k for k, s in enumerate(starts) if s <= t)
            age = t - starts[i]
            sc = 0.82 + 0.18 * min(1, age / 0.12) + (0.04 * math.sin(min(1, age / 0.2) * math.pi))
            caption(ctx, story[i][0], 640, sc)
        else:
            age = t - (total - end_d)
            sc = 0.82 + 0.18 * min(1, age / 0.15)
            caption(ctx, end_line, 600, sc, size=88, fill=(1, 0.86, 0.3))
            # button
            ctx.save(); ctx.translate(W / 2, 900); ctx.scale(sc, sc)
            ctx.set_source_rgb(1, 1, 1)
            bw, bh, rad = 640, 120, 60
            ctx.new_sub_path()
            ctx.arc(-bw / 2 + rad, 0, rad, math.pi / 2, 3 * math.pi / 2)
            ctx.arc(bw / 2 - rad, 0, rad, -math.pi / 2, math.pi / 2); ctx.close_path(); ctx.fill()
            ctx.select_font_face("Poppins", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(50); lbl = "Tap for the full list"
            e = ctx.text_extents(lbl); ctx.move_to(-e[4] / 2 - e[0], 18)
            ctx.set_source_rgb(0.13, 0.09, 0.35); ctx.show_text(lbl)
            ctx.restore()
        # site tag
        ctx.select_font_face("Poppins", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(40); e = ctx.text_extents(SITE)
        ctx.move_to(W / 2 - e[4] / 2, 190); ctx.text_path(SITE)
        ctx.set_source_rgba(0, 0, 0, 0.55); ctx.set_line_width(8); ctx.stroke_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.9); ctx.fill()
        surf.flush()
        ff.stdin.write(bytes(surf.get_data()))
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    os.replace(tmp, out)
    print(out, f"{total:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
