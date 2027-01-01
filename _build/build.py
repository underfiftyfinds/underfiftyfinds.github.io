"""Builds the gift-guide pages from guides.json. Run: python3 _build/build.py"""
import json, html, pathlib, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
import hashlib
CSSV = hashlib.md5((ROOT / "style.css").read_bytes()).hexdigest()[:8]  # cache-buster: changes whenever style.css changes
HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="p:domain_verify" content="dceb09e46252e908b2a283bb8a5bf025"/>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">{og}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Unbounded:wght@600;700&family=Onest:wght@400..800&display=swap" rel="stylesheet">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/style.css?v=__CSSV__"></head><body>
<header class="site"><div class="wrap"><a class="logo" href="/"><i aria-hidden="true"></i>Under Fifty Finds</a>
<nav aria-label="Main"><a href="/room-builder/">Room Builder</a><a href="/#guides">Guides</a><a href="/gift-finder/">Gift Finder</a><a href="/how-we-pick/">How we pick</a></nav></div></header>
<main class="wrap">""".replace("__CSSV__", CSSV)
import datetime as _dt
def SHIP():
    """Holiday delivery nudge, shown on guide pages through Dec 22 only."""
    d = _dt.date.today()
    if _dt.date(d.year, 11, 20) <= d <= _dt.date(d.year, 12, 22):
        return ("<p class='ship-tip'><strong>Ordering for Christmas?</strong> Most picks here still arrive in time with Prime. "
                "Check the delivery date on Amazon, and tip: adding a gift to your cart now saves it while you decide.</p>")
    return ""

DISC = '<p class="disclosure">As an Amazon Associate I earn from qualifying purchases. This page contains affiliate links, so if you buy through them I may earn a small commission at no extra cost to you. Prices change often; check Amazon for the current price.</p>'
FOOT = """</main><footer><div class="wrap"><a class="logo" href="/"><i aria-hidden="true"></i>Under Fifty Finds</a><br>© 2026 Under Fifty Finds. As an Amazon Associate I earn from qualifying purchases. Amazon and the Amazon logo are trademarks of Amazon.com, Inc. or its affiliates. <br><a href="/how-we-pick/">How we pick</a><a href="/privacy/">Privacy policy</a><a href="https://www.pinterest.com/underfiftyfinds/" rel="noopener">Pinterest</a></div></footer></body></html>"""

SITE = "https://underfiftyfinds.com"

# Design system: every room has a color (see style.css), and it follows the room everywhere.
ICONS = {
 "dorm": '<path d="M3 18v-6h18v6M3 14h18M5 12V8a2 2 0 0 1 2-2h4v6M3 18v2M21 18v2"/>',
 "kitchen": '<path d="M4 11h13v1a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5v-1zM17 12h3M8 7c0-1 1-1 1-2M12 7c0-1 1-1 1-2"/>',
 "bathroom": '<path d="M4 12h16v2a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5v-2zM6 12V6a2 2 0 0 1 4 0M7 19l-1 2M17 19l1 2"/>',
 "bedroom": '<path d="M9 21h6M12 17v4M7 4h10l2 8H5zM12 12v5"/>',
 "living": '<path d="M4 17v-5a2 2 0 0 1 4 0v2h8v-2a2 2 0 0 1 4 0v5H4zM6 10V8a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v2M6 17v2M18 17v2"/>',
 "renter": '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v3M21 12v2"/>',
 "gift": '<path d="M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-1.5-3-5-3.5-5-1s3 1 5 1zM12 7c1.5-3 5-3.5 5-1s-3 1-5 1z"/>',
 "box": '<path d="M3 8l9-4 9 4-9 4-9-4zM3 8v8l9 4 9-4V8M12 12v8"/>',
 "spark": '<path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2zM19 3v4M17 5h4"/>',
}
def svg(k, size=28, sw=1.8):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[k]}</svg>'
FG = {"dorm": "#fff", "kitchen": "#141414", "bathroom": "#141414", "bedroom": "#fff", "living": "#141414", "renter": "#fff", "gifts": "#fff"}
def sty(k): return f"--c:var(--{k});--cf:{FG[k]}"
THEME = {"bedroom-decor-under-50": ("bedroom", "bedroom"), "living-room-decor-on-a-budget": ("living", "living"),
         "bathroom-decor-under-30": ("bathroom", "bathroom"), "small-space-organization-under-25": ("bathroom", "box"), "apartment-decor-on-a-budget": ("dorm", "living"),
         "viral-amazon-finds-under-50": ("kitchen", "spark"), "new-years-eve-party-finds-under-25": ("renter", "spark"),
         "vision-board-supplies-under-25": ("bedroom", "spark")}
def theme(g):
    if g["slug"] in THEME: return THEME[g["slug"]]
    return {"underfifty-gifts-20": ("gifts", "gift"), "underfifty-finds-20": ("renter", "spark")}.get(g["tag"], ("dorm", "dorm"))

# Visitor counter (GoatCounter, free, no cookies). Off until Micah creates an account and
# puts its code in _build/site.json as {"goatcounter": "<code>"}. When on, every page counts
# views and every "See it on Amazon" button counts clicks (event amazon/<guide>/<nn>).
try:
    GC = json.loads((pathlib.Path(__file__).resolve().parent / "site.json").read_text()).get("goatcounter", "").strip()
except Exception:
    GC = ""
if GC:
    FOOT = FOOT.replace("</body>", f'<script data-goatcounter="https://{GC}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script></body>')

def og_tags(title, desc, path, kind="article"):
    """Open Graph tags: Pinterest uses these for rich pins (bold title + site name)."""
    img = ""
    try:
        log = json.loads((ROOT / "_build" / "pin_log.json").read_text()).get("pins", [])
        hit = [p for p in log if (p.get("link") or "").strip("/") == path.strip("/") and p.get("image")]
        if hit:
            img = f'<meta property="og:image" content="{SITE}/{hit[0]["image"]}">'
    except (OSError, ValueError):
        pass
    e = html.escape
    canon = f'{SITE}/{path.strip("/") + "/" if path.strip("/") else ""}'
    return (f'\n<link rel="canonical" href="{canon}"><meta property="og:type" content="{kind}"><meta property="og:site_name" content="Under Fifty Finds">'
            f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
            f'<meta property="og:url" content="{SITE}/{path.strip("/") + "/" if path.strip("/") else ""}">{img}')

def link(item, tag):
    if item.get("asin"):
        return f"https://www.amazon.com/dp/{item['asin']}?tag={tag}"
    return "https://www.amazon.com/s?" + urllib.parse.urlencode({"k": item["search"], "tag": tag})

def TIP(g):
    if g["tag"] == "underfifty-gifts-20":
        return "<p class='finder-tip'>Shopping for more than one person? The <a href='/gift-finder/'>Gift Finder</a> puts every pick in one place, sorted by who and budget.</p>"
    return "<p class='finder-tip'>Setting up a whole room? The <a href='/room-builder/'>Room Builder</a> makes a complete list that fits your budget.</p>"

def build_guide(g):
    out = [HEAD.format(title=html.escape(g["title"]) + " | Under Fifty Finds", desc=html.escape(g["desc"]), og=og_tags(g["title"], g["desc"], g["slug"]))]
    col, ic = theme(g)
    out.append(f"<section class='band' style='{sty(col)}'>{svg(ic, 40, 1.7)}<h1>{html.escape(g['h1'])}</h1><p class='lede'>{html.escape(g['lede'])}</p></section>{TIP(g)}{SHIP()}{DISC}")
    n = 0
    for sec in g["sections"]:
        out.append(f"<h2>{html.escape(sec['name'])}</h2><p class='section-note'>{html.escape(sec['note'])}</p><div class='grid'>")
        for it in sec["items"]:
            n += 1
            out.append(f"""<article class="card"><div class="num">{n:02d}</div><h3>{html.escape(it['name'])}</h3>
<span class="tier">{html.escape(it['tier'])}</span><p>{html.escape(it['why'])}</p>
<a class="btn" href="{html.escape(link(it, g['tag']))}"{(f' data-goatcounter-click="amazon/{g["slug"]}/{n:02d}" data-goatcounter-title="{html.escape(it["name"])}"' if GC else '')} rel="sponsored nofollow noopener" target="_blank">See it on Amazon</a></article>""")
        out.append("</div>")
    out.append(FOOT)
    d = ROOT / g["slug"]; d.mkdir(exist_ok=True)
    (d / "index.html").write_text("\n".join(out))


WHO = {"gifts-for-him-under-50": "Him", "stocking-stuffers-under-15": "Stocking stuffers", "white-elephant-gifts-under-25": "White elephant",
       "gifts-for-mom": "Mom", "teacher-christmas-gifts": "Teachers", "gifts-for-dad-under-50": "Dad", "gift-basket-ideas": "Gift baskets",
       "coworker-secret-santa-gifts-under-25": "Coworkers & Secret Santa", "gifts-for-her-under-50": "Her", "gifts-for-grandma-under-50": "Grandma",
       "neighbor-christmas-gifts-under-15": "Neighbors", "gifts-for-sister-brother-under-30": "Sister & brother", "last-minute-amazon-gifts-under-25": "Last-minute", "new-years-eve-party-finds-under-25": "New Year's Eve", "vision-board-supplies-under-25": "Vision board", "viral-amazon-finds-under-50": "Viral finds", "bedroom-decor-under-50": "Bedroom decor", "living-room-decor-on-a-budget": "Living room decor", "bathroom-decor-under-30": "Bathroom decor", "apartment-decor-on-a-budget": "Apartment decor"}

def build_finder(guides):
    """One page with every pick from every guide, filterable by who it's for and budget."""
    import re
    title = "Gift Finder: Every Gift Idea Under $50, Sorted by Who and Budget"
    desc = "Every gift idea from our guides in one place. Pick who you're shopping for and your budget, and see only the gifts that fit. All under $50."
    out = [HEAD.format(title=html.escape(title) + " | Under Fifty Finds", desc=html.escape(desc), og=og_tags(title, desc, "gift-finder"))]
    out.append(f"<section class='band' style='{sty('gifts')}'>{svg('gift', 40, 1.7)}<h1>Gift Finder</h1><p class='lede'>Every pick from every guide in one place. Choose who you're shopping for and your budget, and the list sorts itself.</p></section>" + DISC)
    chips = "".join(f"<button class='chip' data-who='{s}'>{html.escape(w)}</button>" for s, w in WHO.items() if any(g['slug'] == s for g in guides))
    out.append("<div class='filters'><p class='flabel'>Who</p><div class='chips' id='who'><button class='chip on' data-who='all'>Everyone</button>" + chips + "</div>"
               "<p class='flabel'>Budget</p><div class='chips' id='budget'>" + "".join(f"<button class='chip{' on' if b==50 else ''}' data-max='{b}'>Under ${b}</button>" for b in (10, 15, 25, 50)) + "</div>"
               "<p class='count' id='count'></p></div><div id='list' class='grid'>")
    for g in guides:
        n = 0
        for sec in g["sections"]:
            for it in sec["items"]:
                n += 1
                m = re.search(r"(\d+)", it.get("tier", ""))
                price = int(m.group(1)) if m else 50
                out.append(f"""<article class="card f" data-who="{g['slug']}" data-max="{price}"><h3>{html.escape(it['name'])}</h3>
<span class="tier">{html.escape(it['tier'])}</span> <a class="from" href="/{g['slug']}/">{html.escape(WHO.get(g['slug'], g['h1']))}</a><p>{html.escape(it['why'])}</p>
<a class="btn" href="{html.escape(link(it, g['tag']))}"{(f' data-goatcounter-click="amazon/gift-finder/{g["slug"]}-{n:02d}" data-goatcounter-title="{html.escape(it["name"])}"' if GC else '')} rel="sponsored nofollow noopener" target="_blank">See it on Amazon</a></article>""")
    out.append("""</div><script>
(function(){var who='all',max=50;var cards=[].slice.call(document.querySelectorAll('.card.f'));
function apply(){var n=0;cards.forEach(function(c){var ok=(who==='all'||c.dataset.who===who)&&(+c.dataset.max<=max);c.style.display=ok?'':'none';if(ok)n++;});
document.getElementById('count').textContent=n+(n===1?' gift':' gifts')+' match';}
function wire(id,fn){var box=document.getElementById(id);box.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;
[].forEach.call(box.querySelectorAll('button'),function(x){x.classList.remove('on')});b.classList.add('on');fn(b);apply();});}
var q=new URLSearchParams(location.search);if(q.get('who')){who=q.get('who');}if(q.get('max')){max=+q.get('max');}
[].forEach.call(document.querySelectorAll('#who button'),function(b){b.classList.toggle('on',b.dataset.who===who)});
[].forEach.call(document.querySelectorAll('#budget button'),function(b){b.classList.toggle('on',+b.dataset.max===max)});
wire('who',function(b){who=b.dataset.who});wire('budget',function(b){max=+b.dataset.max});apply();})();
</script>""" + FOOT)
    d = ROOT / "gift-finder"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text("\n".join(out))

ROOMS = [("dorm","Dorm room","The essentials for a shared room"),("kitchen","First kitchen","Tools to actually cook"),("bathroom","Small bathroom","Cleaner, calmer, organized"),
         ("bedroom","Bedroom","Better sleep, softer light"),("living","Living room","Finished on a budget"),("renter","Renter upgrades","No drilling, no lost deposit")]

def build_home(guides):
    desc = "Budget finds for small spaces, first apartments and dorms, plus gift guides. Every pick is under $50, with a one-line reason."
    out = [HEAD.format(title="Under Fifty Finds | Home finds and gift ideas under $50", desc=desc, og=og_tags("Under Fifty Finds: home finds and gifts under $50", desc, "", "website"))]
    out.append("""<section class="hero"><div class="hero-sticker" aria-hidden="true"><span><b>$50</b>or less</span></div>
<h1>Good stuff for small spaces, all under $50.</h1>
<p class="lede">Researched picks for dorms, first apartments and tiny rooms, plus gift guides when you need them. Every pick comes with a one-line reason.</p>
<div class="hero-actions"><a class="btn" href="/room-builder/">Build a room on a budget</a><a class="btn ghost" href="#guides">Browse the guides</a></div></section>""")
    out.append("<section class='mosaic' aria-label='Plan a room'>" + "".join(
        f"<a class='tile' style='{sty(r)}' href='/room-builder/?room={r}&amp;budget=100'>{svg(r, 52 if i == 0 else 34, 1.7)}<div><strong>{n}</strong><span>{d}</span></div></a>"
        for i, (r, n, d) in enumerate(ROOMS)) + "</nav>")
    home = [g for g in guides if g["tag"] == "underfifty-home-20"]
    finds = [g for g in guides if g["tag"] == "underfifty-finds-20"]
    gifts = [g for g in guides if g["tag"] == "underfifty-gifts-20"]
    def li(g):
        col, ic = theme(g)
        return f"<li><a href='/{g['slug']}/'><span class='sw' style='{sty(col)}'>{svg(ic, 24, 1.8)}</span><div><strong>{html.escape(g['h1'])}</strong><span>{html.escape(g['card'])}</span></div></a></li>"
    out.append("<h2 id='guides'>Guides</h2><p class='section-note'>Short lists with a reason for every pick.</p><div class='cols'><div><h3>Home and finds</h3><ul class='guide-list'>" +
               "".join(li(g) for g in home + finds) + "</ul></div>")
    soon = ["Valentine's gifts for him under $50", "Galentine's gifts under $25"]
    out.append("<div><h3>Gifts</h3><ul class='guide-list'>" + "".join(li(g) for g in gifts) +
               "".join(f"<li class='soon'>{html.escape(x)} (coming soon)</li>" for x in soon) + "</ul></div></div>")
    out.append(DISC + FOOT)
    (ROOT / "index.html").write_text("\n".join(out))

def build_howwepick():
    body = """<div class="read"><h1>How we pick</h1>
<p class='lede'>Every guide on Under Fifty Finds follows the same few rules, and we're upfront about how the work gets done.</p>
<h2>The rules every pick has to pass</h2>
<ul>
<li><strong>Under the price line.</strong> Each guide has a ceiling (under $15, $25 or $50) and every pick was under it when we added it. Prices change, so always check the current price on the retailer's page.</li>
<li><strong>Proven, not just cheap.</strong> We favor products with a long track record and lots of buyer feedback over brand-new listings.</li>
<li><strong>Fits the person.</strong> A pick has to make sense for who the guide is for, with a one-line reason you can read in two seconds.</li>
<li><strong>Easy to get.</strong> We prefer items that ship fast and are easy to return.</li>
<li><strong>No paid placements.</strong> No brand pays to be included.</li>
</ul>
<h2>Who does the work</h2>
<p>Under Fifty Finds is run by Micah, with help from Claude, an AI assistant. Claude researches popular gift picks across public gift guides and product listings, drafts the guides and the short reasons, and builds the site. We have not personally tested every product, and we never invent reviews or pretend to have used something we haven't. When we have hands-on experience with a pick, we'll say so.</p>
<h2>How we make money</h2>
<p>Links to retailers are affiliate links. If you buy through one, we may earn a small commission at no extra cost to you. As an Amazon Associate I earn from qualifying purchases. Commissions never decide what makes a list.</p>
<h2>Spotted something wrong?</h2>
<p>If a link is broken, a price has jumped or a product changed, let us know through our <a href="https://www.pinterest.com/underfiftyfinds/" rel="noopener">Pinterest page</a> and we'll fix the guide.</p></div>"""
    out = HEAD.format(title="How we pick | Under Fifty Finds", desc="How Under Fifty Finds chooses gift ideas under $50, who does the work, and how affiliate links work.", og=og_tags("How we pick | Under Fifty Finds", "How Under Fifty Finds chooses gift ideas under $50.", "/how-we-pick/", "website")) + body + FOOT
    d = ROOT / "how-we-pick"; d.mkdir(exist_ok=True); (d / "index.html").write_text(out)

def build_roombuilder(guides):
    rooms = json.loads((ROOT / "_build" / "rooms.json").read_text())
    idx = {}
    for g in guides:
        for s in g["sections"]:
            for it in s["items"]:
                idx[f"{g['slug']}|{it['name']}"] = it
    tag = "underfifty-home-20"
    data = []
    for r in rooms:
        items = []
        for it in r["items"]:
            src = dict(idx[it["ref"]]) if "ref" in it else dict(it)
            items.append({"n": src["name"], "w": src.get("why", ""), "b": it["band"], "m": it.get("must", False),
                          "s": it.get("styles", []), "c": it.get("cat", ""), "u": link(src, tag)})
        data.append({"id": r["id"], "name": r["name"], "blurb": r["blurb"], "items": items, "c": f"var(--{r['id']})", "f": FG[r["id"]], "ic": svg(r["id"], 30, 1.7)})
    page = (ROOT / "_build" / "room_builder.html").read_text().replace("__DATA__", json.dumps(data))
    out = HEAD.format(title="Budget Room Builder: plan a dorm, kitchen or apartment under your budget | Under Fifty Finds",
                      desc="Pick a room and a budget and get a complete shopping list that fits: dorm rooms, first kitchens, small bathrooms, bedrooms and renter-friendly upgrades.",
                      og=og_tags("Budget Room Builder | Under Fifty Finds", "Pick a room and a budget, get a complete shopping list that fits.", "/room-builder/", "website")) + page + DISC + FOOT
    d = ROOT / "room-builder"; d.mkdir(exist_ok=True); (d / "index.html").write_text(out)

def build_shortlinks():
    """Short, sayable links for videos: underfiftyfinds.com/dorm -> Room Builder preset. Counted in GoatCounter as shortlink/<room>."""
    for slug, room in [("dorm", "dorm"), ("kitchen", "kitchen"), ("bathroom", "bathroom"), ("bedroom", "bedroom"), ("living", "living"), ("renter", "renter")]:
        target = f"/room-builder/?room={room}&budget=100&src=video"
        gc = (f'<script>window.goatcounter={{path:"shortlink/{slug}"}};</script><script data-goatcounter="https://{GC}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>' if GC else "")
        page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Under Fifty Finds: {room} on a budget</title><meta name="robots" content="noindex"><link rel="canonical" href="{SITE}/room-builder/">
{gc}<script>setTimeout(function(){{location.replace("{target}")}},450);</script></head>
<body style="font-family:system-ui;padding:40px"><p>Opening your list... <a href="{target}">Tap here if it doesn't open.</a></p></body></html>"""
        d = ROOT / slug; d.mkdir(exist_ok=True); (d / "index.html").write_text(page)

guides = json.loads((ROOT / "_build" / "guides.json").read_text())
for g in guides: build_guide(g)
build_shortlinks()
build_finder(guides)
build_home(guides)
build_howwepick()
build_roombuilder(guides)
# sitemap + robots for Google Search Console
import datetime as _d2
today = _d2.date.today().isoformat()
paths = ["", "room-builder/", "gift-finder/", "how-we-pick/", "privacy/"] + [g["slug"] + "/" for g in guides]
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"<url><loc>{SITE}/{p}</loc><lastmod>{today}</lastmod></url>\n" for p in paths) + "</urlset>\n")
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /lab/\nDisallow: /oauth/\nDisallow: /queue/\nDisallow: /poster/\n\nSitemap: {SITE}/sitemap.xml\n")
print("built", [g["slug"] for g in guides])
