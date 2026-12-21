"""Self-learning pin planner (Thompson-sampling multi-armed bandit).

Decides what today's pins should be: which DESIGN STYLE, which GUIDE and which COLOR PALETTE each pin uses.
Reward (since 2026-12-06) = expected outbound clicks PER PIN = views per matured pin (10+ days old) x click rate.
Under 10 total clicks the click rate is pooled, so styles/palettes/formats are ranked by reach.
Guides also get a seasonal boost from _build/trend_weights.json (written by the weekly radar).

Usage: python3 _build/bandit.py --pins 3 [--seed N] [--dry-run]
Writes: _build/plan_today.json (the daily run follows it) and lab/data.json (dashboard).
"""
import argparse, glob, json, math, os, random, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)

STYLES = {  # canonical arm -> words that identify it in pin_log "style"
    "canva photo pin": ["canva"],   # made by the separate Canva photo-pin task (1/day); tracked, never planned here
    "numbered list": ["list"],
    "dark quote": ["quote"],
    "3-item callout": ["callout"],
    "minimal (big headline)": ["minimal"],   # added 2026-11-21: few words, one huge headline. Must come BEFORE
                                             # "headline": "minimal (big headline)" contains the word headline
                                             # (bug until 2026-12-06: all minimal pins were counted as headline pins)
    "headline (X under $Y)": ["headline", "under $"],
    "single-product spotlight": ["spotlight", "single"],
    "teaser (curiosity gap)": ["teaser", "curiosity"],
}
# COLOR PALETTES (added 2026-11-20, Micah approved): every pin also gets a palette arm.
# Pins logged before 2026-11-20 (no "palette" field) count as "cream classic".
PALETTES = {
    "cream classic":   {"bg": "#F4EDE4", "ink": "#2B2420", "acc": "#B5634B", "card": "#FFFDF9"},
    "christmas red":   {"bg": "#B3202A", "ink": "#FFF7EE", "acc": "#F2C14E", "card": "#8E1820"},
    "evergreen gold":  {"bg": "#1F4D3A", "ink": "#FFF8EC", "acc": "#E0B252", "card": "#173B2C"},
    "candy pink":      {"bg": "#F7C6D4", "ink": "#3A1020", "acc": "#D6234A", "card": "#FFE4EC"},
    "midnight navy":   {"bg": "#14213D", "ink": "#FFFFFF", "acc": "#FCA311", "card": "#1E2F55"},
    "bold white":      {"bg": "#FFFFFF", "ink": "#111111", "acc": "#E63946", "card": "#F3F3F3"},
}
PALETTE_CAP = 0.35              # no single palette takes more than ~1/3 of pins while testing

PRIOR_A, PRIOR_B = 1.0, 200.0   # prior belief: ~0.5% outbound click rate
MIN_SHARE = 0.10                # never starve an arm completely (keeps exploring)
MAX_SHARE_EXPLORING = 0.35      # while exploring (<10 outbound clicks), one lucky click can't grab half the pins
MIN_CLICKS_TO_LEARN = 10        # 2026-11-22 review: switched gate from 500 impressions to 10 outbound clicks (1 click in 1,050 impressions is noise)
# REWARD (2026-12-06 weekly review): score = expected outbound clicks PER PIN = reach per matured pin x click rate.
# Clicks-per-impression alone ignored reach: arms nobody sees kept the optimistic prior, so the bot would have moved
# pins AWAY from the styles Pinterest actually shows (wordy numbered lists, cream) toward unseen ones.
REACH_MIN_AGE = 10              # pins take ~10-14 days to get shown; younger pins don't count toward reach
REACH_CAP = 150                 # one viral pin (927 views) must not decide a whole arm
REACH_UNIT = 5                  # impressions are lumpy; treat 5 views as one unit of evidence
PRIOR_PINS = 3                  # prior = 3 pseudo-pins at the account's average reach
FORMAT_FLOOR = 0.25             # short/wordy: neither drops below 1/4 of pins
LAUNCH_PINS = 2                 # a newly launched guide gets its first 2 pins guaranteed (Micah approved 2026-11-17)


def canon_style(s):
    s = (s or "").lower()
    for arm in STYLES:
        if s == arm.lower():
            return arm
    for arm, keys in STYLES.items():
        if any(k in s for k in keys):
            return arm
    return "other"


def canon_format(p):
    return p.get("format") if p.get("format") in ("short", "wordy") else "unlabeled"


def canon_palette(p):
    v = (p.get("palette") or "cream classic").lower()
    return v if v in PALETTES else "other"


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def latest_stats():
    """Merge stats files; newest value per pin wins. Format: {"pins": {pin_id: {"impressions":..,"outbound_clicks":..,"saves":..}}}"""
    merged = {}
    for fp in sorted(glob.glob(P("_build", "stats", "*.json"))):
        for pid, v in load_json(fp, {}).get("pins", {}).items():
            merged[pid] = v
    return merged


def arm_table(pins, stats, key_fn, arms, today=None):
    t = {a: {"pins": 0, "impressions": 0, "clicks": 0, "saves": 0, "mature_pins": 0, "mature_reach": 0} for a in arms}
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=REACH_MIN_AGE)).isoformat() if today else "9999"
    for p in pins:
        a = key_fn(p)
        if a not in t:
            continue
        s = stats.get(str(p.get("pin_id")), {})
        if p.get("pin_id") and (p.get("date") or "") <= cutoff:
            t[a]["mature_pins"] += 1
            t[a]["mature_reach"] += min(int(s.get("impressions", 0) or 0), REACH_CAP)
        t[a]["pins"] += 1
        t[a]["impressions"] += int(s.get("impressions", 0) or 0)
        t[a]["clicks"] += int(s.get("outbound_clicks", 0) or 0)
        t[a]["saves"] += int(s.get("saves", 0) or 0)
    for a, r in t.items():
        A, B = PRIOR_A + r["clicks"], PRIOR_B + max(r["impressions"] - r["clicks"], 0)
        r["post_mean"] = A / (A + B)
        sd = math.sqrt(A * B / ((A + B) ** 2 * (A + B + 1)))
        r["post_lo"], r["post_hi"] = max(r["post_mean"] - 1.645 * sd, 0), r["post_mean"] + 1.645 * sd
        r["_ab"] = (A, B)
        r["reach_per_pin"] = r["mature_reach"] / r["mature_pins"] if r["mature_pins"] else None
    return t


def pooled(table):
    n = sum(r["mature_pins"] for r in table.values())
    reach = sum(r["mature_reach"] for r in table.values())
    clk = sum(r["clicks"] for r in table.values())
    imp = sum(r["impressions"] for r in table.values())
    return {"reach_per_pin": (reach / n if n else 20.0), "_ab": (PRIOR_A + clk, PRIOR_B + max(imp - clk, 0))}


def click_sampler(table, use_arm_ctr):
    """Draw expected outbound clicks per pin for an arm: Gamma-Poisson reach x Beta click rate.
    While exploring (<10 clicks) every arm uses the pooled click rate, so arms are ranked by reach only."""
    pool = pooled(table)
    def draw(a, rng):
        r = table[a]
        shape = PRIOR_PINS * pool["reach_per_pin"] / REACH_UNIT + r["mature_reach"] / REACH_UNIT
        reach = rng.gammavariate(max(shape, 1e-3), 1.0 / (PRIOR_PINS + r["mature_pins"])) * REACH_UNIT
        A, B = r["_ab"] if use_arm_ctr else pool["_ab"]
        return reach * rng.betavariate(A, B)
    return draw


def win_probs(table, weights=None, draws=4000, rng=random, cap=None, sampler=None, floor=MIN_SHARE):
    arms = list(table)
    wins = {a: 0 for a in arms}
    for _ in range(draws):
        best, bv = None, -1
        for a in arms:
            A, B = table[a]["_ab"]
            v = (sampler(a, rng) if sampler else rng.betavariate(A, B)) * (weights.get(a, 1.0) if weights else 1.0)
            if v > bv:
                best, bv = a, v
        wins[best] += 1
    probs = {a: wins[a] / draws for a in arms}
    # floor so nothing is starved, then renormalize. floor may be a dict (per-arm floor).
    # 2026-12-13 review: a flat 10% floor over 18 guides (=180%) flattened every guide to ~4.6%, so 13 out-of-season
    # Christmas guides kept ~60% of the slots whatever their trend weight. Guides now get a per-guide floor instead.
    fl = floor if isinstance(floor, dict) else {a: floor for a in arms}
    probs = {a: max(p, fl.get(a, 0.0)) for a, p in probs.items()}
    s = sum(probs.values())
    probs = {a: p / s for a, p in probs.items()}
    if cap and cap * len(probs) >= 1:
        for _ in range(10):  # clip at cap, hand the excess to the uncapped arms
            over = sum(max(p - cap, 0) for p in probs.values())
            if over < 1e-9:
                break
            free = [a for a, p in probs.items() if p < cap]
            fs = sum(probs[a] for a in free)
            probs = {a: (min(p, cap) if a not in free else p + over * p / fs) for a, p in probs.items()}
    return probs


def allocate(probs, n, rng=random):
    out = []
    for _ in range(n):
        r, acc = rng.random(), 0
        for a, p in probs.items():
            acc += p
            if r <= acc:
                out.append(a)
                break
        else:
            out.append(list(probs)[-1])
    return out


def allocate_distinct(probs, n, rng=random):
    """2026-12-21 review: one pin per guide per day (RESET rule 2). Samples without replacement;
    only repeats a guide once every guide with a share > 0 has been used."""
    out, left = [], {k: v for k, v in probs.items() if v > 0}
    for _ in range(n):
        if not left:
            left = {k: v for k, v in probs.items() if v > 0}
        pick = allocate({k: v / sum(left.values()) for k, v in left.items()}, 1, rng)[0]
        out.append(pick)
        left.pop(pick, None)
    return out


# 2026-12-21 review: seasonal palettes are only planned inside their window (month, day) inclusive.
SEASONAL_PALETTES = {"christmas red": ((11, 1), (12, 20))}


def palette_in_season(name, today):
    w = SEASONAL_PALETTES.get(name)
    if not w:
        return True
    m, d = int(today[5:7]), int(today[8:10])
    return w[0] <= (m, d) <= w[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pins", type=int, default=3)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rng = random.Random(a.seed)

    pins = load_json(P("_build", "pin_log.json"), {}).get("pins", [])
    guides = [g["slug"] for g in load_json(P("_build", "guides.json"), [])]
    tw = load_json(P("_build", "trend_weights.json"), {}).get("weights", {})
    stats = latest_stats()
    try:  # pin_log dates are Pacific dates
        from zoneinfo import ZoneInfo
        today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    except Exception:
        today = dt.date.today().isoformat()
    total_imp = sum(int(v.get("impressions", 0) or 0) for v in stats.values())

    style_t = arm_table(pins, stats, lambda p: canon_style(p.get("style")), list(STYLES), today)
    guide_t = arm_table(pins, stats, lambda p: (p.get("link") or "").strip("/").split("?")[0], guides, today)
    total_clk = sum(int(v.get("outbound_clicks", 0) or 0) for v in stats.values())
    exploring = total_clk < MIN_CLICKS_TO_LEARN
    cap = MAX_SHARE_EXPLORING if exploring else None
    PLANNABLE = [k for k in STYLES if k != "canva photo pin"]
    learn_ctr = not exploring
    style_sub = {k: style_t[k] for k in PLANNABLE}
    style_p = win_probs(style_sub, rng=rng, cap=MAX_SHARE_EXPLORING, sampler=click_sampler(style_sub, learn_ctr))
    # guides are few and carry deliberate seasonal weights, so they get a looser cap
    # per-guide floor (2026-12-13): ~2% x trend weight (max 1.0), 0 for guides weighted <= 0.3 (out of season),
    # so floors add up to well under 100% and seasonal weights actually decide the split.
    guide_floor = {g: (0.0 if tw.get(g, 1.0) <= 0.3 else 0.02 * min(tw.get(g, 1.0), 1.0)) for g in guides}
    guide_p = win_probs(guide_t, weights={g: tw.get(g, 1.0) for g in guides}, rng=rng, cap=0.35,
                        sampler=click_sampler(guide_t, learn_ctr), floor=guide_floor)

    pal_t = arm_table(pins, stats, canon_palette, list(PALETTES), today)
    pal_live = {k: v for k, v in pal_t.items() if palette_in_season(k, today)}
    pal_p = win_probs(pal_live, rng=rng, cap=max(PALETTE_CAP, 1.0 / max(len(pal_live), 1)),
                      sampler=click_sampler(pal_live, learn_ctr))
    fmt_t = arm_table(pins, stats, canon_format, ["short", "wordy"], today)
    fmt_p = win_probs(fmt_t, rng=rng, cap=1 - FORMAT_FLOOR, sampler=click_sampler(fmt_t, learn_ctr), floor=FORMAT_FLOOR)
    if exploring:
        # 2026-11-22 review: with under 10 outbound clicks the click data cannot tell arms apart, and Thompson
        # sampling was punishing the arms that got the MOST reach (e.g. white elephant, 377 impressions, 0 clicks,
        # fell to the 8% floor despite being the biggest search). Until 10 clicks: guides follow the seasonal
        # trend weights. 2026-12-06: styles, palettes and formats are no longer split evenly: they follow REACH
        # (views per matured pin, x the pooled click rate), with floors/caps so every arm keeps being tested.
        tws = {g: tw.get(g, 1.0) for g in guides}
        t = sum(tws.values()) or 1.0
        guide_p = {g: v / t for g, v in tws.items()}
    plan = [{"style": s, "guide": g, "palette": c, "colors": PALETTES[c]}
            for s, g, c in zip(allocate(style_p, a.pins, rng), allocate_distinct(guide_p, a.pins, rng), allocate(pal_p, a.pins, rng))]
    # FORMAT SPLIT (Micah 2026-11-21 started 50/50). From 2026-12-06 the share follows the bandit (floor 25% each):
    # wordy pins got ~3x the views of short pins at the same age (p=0.005).
    n_wordy = min(len(plan), max(0, round(fmt_p["wordy"] * len(plan))))
    fmts = ["wordy"] * n_wordy + ["short"] * (len(plan) - n_wordy)
    rng.shuffle(fmts)
    for slot, f in zip(plan, fmts):
        slot["format"] = f
    # Launch boost: a guide with fewer than LAUNCH_PINS pins takes the first slots (newest guides first),
    # so a new guide gets pins on launch day instead of waiting for a lucky draw.
    slot = 0
    for g in reversed(guides):
        need = max(LAUNCH_PINS - guide_t[g]["pins"], 0)
        for _ in range(need):
            if slot < len(plan):
                plan[slot]["guide"], plan[slot]["launch_boost"] = g, True
                slot += 1
    mode = ("exploring (under 10 clicks: styles/palettes/formats follow reach, guides follow trends)" if exploring
            else "learning (reach x click rate per pin)")

    clean = lambda t: {k: {x: (round(y, 5) if isinstance(y, float) else y) for x, y in v.items() if x != "_ab"} for k, v in t.items()}
    data = load_json(P("lab", "data.json"), {"history": []})
    entry = {"date": today, "mode": mode, "plan": plan,
             "style_share": {k: round(v, 3) for k, v in style_p.items()},
             "guide_share": {k: round(v, 3) for k, v in guide_p.items()},
             "palette_share": {k: round(v, 3) for k, v in pal_p.items()},
             "format_share": {k: round(v, 3) for k, v in fmt_p.items()}}
    data.update({"updated": today, "mode": mode, "total_pins": len(pins), "total_impressions": total_imp,
                 "total_clicks": sum(int(v.get("outbound_clicks", 0) or 0) for v in stats.values()),
                 "styles": clean(style_t), "guides": clean(guide_t), "trend_weights": tw,
                 "style_share": entry["style_share"], "guide_share": entry["guide_share"],
                 "palettes": clean(pal_t), "formats": clean(fmt_t), "palette_share": entry["palette_share"], "format_share": entry["format_share"], "today": plan})
    data["history"] = [h for h in data.get("history", []) if h.get("date") != today] + [entry]
    data["history"] = data["history"][-60:]

    print(json.dumps({"mode": mode, "plan": plan, "style_share": entry["style_share"], "guide_share": entry["guide_share"], "palette_share": entry["palette_share"], "format_share": entry["format_share"]}, indent=1))
    if not a.dry_run:
        os.makedirs(P("lab"), exist_ok=True)
        with open(P("_build", "plan_today.json"), "w") as f:
            json.dump({"date": today, "mode": mode, "plan": plan}, f, indent=1)
        with open(P("lab", "data.json"), "w") as f:
            json.dump(data, f, indent=1)


if __name__ == "__main__":
    main()
