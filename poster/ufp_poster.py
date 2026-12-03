#!/usr/bin/env python3
"""Under Fifty Finds poster: posts queued pins to Pinterest through the official API (v5).

Runs on Micah's Mac. The cloud bot designs pins, puts the files on the website and lists them in
https://underfiftyfinds.github.io/queue/post_queue.json. This helper reads that queue every 30
minutes (launchd) and posts anything due that it has not posted before.

Commands:
  python3 ~/.underfiftyfinds/ufp_poster.py setup    one-time: App ID + secret (Keychain) and Pinterest login
  python3 ~/.underfiftyfinds/ufp_poster.py login    redo only the Pinterest login (keeps App ID + secret)
  python3 ~/.underfiftyfinds/ufp_poster.py test     check the login works and list your boards
  python3 ~/.underfiftyfinds/ufp_poster.py run      post anything due now (launchd runs this)
  python3 ~/.underfiftyfinds/ufp_poster.py status   show what has been posted

Secrets: the App secret lives only in the macOS Keychain; tokens live in ~/.underfiftyfinds/tokens.json (chmod 600).
Nothing secret is ever sent anywhere except api.pinterest.com. All HTTP goes through /usr/bin/curl.
"""
import base64, getpass, json, os, subprocess, sys, tempfile, time, urllib.parse, webbrowser
from datetime import datetime, timezone

HOME = os.path.expanduser("~/.underfiftyfinds")
TOKENS = os.path.join(HOME, "tokens.json")
CONFIG = os.path.join(HOME, "config.json")
POSTED = os.path.join(HOME, "posted.json")
LOG = os.path.join(HOME, "poster.log")
QUEUE_URL = "https://underfiftyfinds.github.io/queue/post_queue.json"
API = "https://api.pinterest.com/v5"
REDIRECT = "https://underfiftyfinds.github.io/oauth/"
SCOPES = "boards:read,boards:write,pins:read,pins:write,user_accounts:read"
KC_SERVICE = "underfiftyfinds-pinterest"
EXPECTED_USER = "underfiftyfinds"


def log(msg):
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line)
    os.makedirs(HOME, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data, private=False):
    os.makedirs(HOME, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    if private:
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def curl(args, data=None):
    """Run curl, return (status_code, body_text)."""
    cmd = ["/usr/bin/curl", "-sS", "--max-time", "300", "-w", "\n%{http_code}"] + args
    r = subprocess.run(cmd, input=data, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl failed: {r.stderr.strip()}")
    body, _, code = r.stdout.rpartition("\n")
    return int(code or 0), body


def kc_get(account):
    r = subprocess.run(["security", "find-generic-password", "-s", KC_SERVICE, "-a", account, "-w"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def kc_set(account, value):
    subprocess.run(["security", "delete-generic-password", "-s", KC_SERVICE, "-a", account], capture_output=True)
    subprocess.run(["security", "add-generic-password", "-s", KC_SERVICE, "-a", account, "-w", value], check=True, capture_output=True)


def basic_auth():
    cfg = load(CONFIG, {})
    app_id, secret = cfg.get("app_id", ""), kc_get("app_secret")
    if not app_id or not secret:
        raise RuntimeError("Not set up yet. Run: python3 ~/.underfiftyfinds/ufp_poster.py setup")
    return "Basic " + base64.b64encode(f"{app_id}:{secret}".encode()).decode()


def token_request(form):
    # form goes in a temp file so the code/refresh token never appears in the process list
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write(urllib.parse.urlencode(form)); p = f.name
    try:
        code, body = curl(["-X", "POST", f"{API}/oauth/token", "-H", f"Authorization: {basic_auth()}",
                           "-H", "Content-Type: application/x-www-form-urlencoded", "--data-binary", f"@{p}"])
    finally:
        os.unlink(p)
    if code != 200:
        raise RuntimeError(f"token request failed ({code}): {body[:300]}")
    j = json.loads(body)
    now = int(time.time())
    tok = load(TOKENS, {})
    tok["access_token"] = j["access_token"]
    tok["access_expires"] = now + int(j.get("expires_in", 2592000))
    if j.get("refresh_token"):
        tok["refresh_token"] = j["refresh_token"]
        tok["refresh_expires"] = now + int(j.get("refresh_token_expires_in", 31536000))
    save(TOKENS, tok, private=True)
    return tok


def access_token():
    tok = load(TOKENS, {})
    if not tok.get("access_token"):
        raise RuntimeError("No Pinterest login yet. Run setup.")
    if tok.get("access_expires", 0) - time.time() < 3 * 86400:  # renew 3 days early
        log("renewing Pinterest login")
        tok = token_request({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
    return tok["access_token"]


def api(method, path, body=None):
    args = ["-X", method, f"{API}{path}", "-H", f"Authorization: Bearer {access_token()}"]
    data = None
    if body is not None:
        args += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        data = json.dumps(body)
    code, text = curl(args, data)
    try:
        j = json.loads(text) if text else {}
    except ValueError:
        j = {"raw": text[:300]}
    if code >= 300:
        raise RuntimeError(f"{method} {path} -> {code}: {json.dumps(j)[:400]}")
    return j


def boards():
    out, bookmark = {}, None
    while True:
        j = api("GET", "/boards?page_size=100" + (f"&bookmark={bookmark}" if bookmark else ""))
        for b in j.get("items", []):
            out[b["name"]] = b["id"]
        bookmark = j.get("bookmark")
        if not bookmark:
            return out


def download(url, dest):
    code, _ = curl(["-L", "-o", dest, url])
    if code != 200:
        raise RuntimeError(f"download failed ({code}) for {url}")


def post_video(item, board_id):
    cache = load(os.path.join(HOME, "media.json"), {})
    mid = cache.get(item["id"])
    if mid and api("GET", f"/media/{mid}").get("status") == "succeeded":
        return {"source_type": "video_id", "media_id": mid, "cover_image_url": item["cover_url"]}
    reg = api("POST", "/media", {"media_type": "video"})
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "v.mp4")
        download(item["video_url"], f)
        form = []
        for k, v in reg["upload_parameters"].items():
            form += ["--form-string", f"{k}={v}"]
        code, body = curl(["-X", "POST", reg["upload_url"]] + form + ["-F", f"file=@{f}"])
        if code not in (200, 201, 204):
            raise RuntimeError(f"video upload failed ({code}): {body[:300]}")
    mid = reg["media_id"]
    cache[item["id"]] = mid
    save(os.path.join(HOME, "media.json"), cache)
    for _ in range(40):  # up to ~10 minutes
        st = api("GET", f"/media/{mid}").get("status")
        if st == "succeeded":
            break
        if st == "failed":
            raise RuntimeError("Pinterest could not process the video")
        time.sleep(15)
    else:
        raise RuntimeError("video still processing after 10 minutes; will retry next run")
    return {"source_type": "video_id", "media_id": mid, "cover_image_url": item["cover_url"]}


def cmd_setup():
    print("\nUnder Fifty Finds poster setup\n------------------------------")
    print("1) Open https://developers.pinterest.com/apps/ , click 'Under Fifty Finds Publisher'.")
    cfg = load(CONFIG, {})
    app_id = input(f"   Paste the App ID{' [' + cfg['app_id'] + ']' if cfg.get('app_id') else ''}: ").strip() or cfg.get("app_id", "")
    print("   Now copy the App secret (click 'Show'). It is typed invisibly here and saved only in your Mac's Keychain.")
    secret = getpass.getpass("   Paste the App secret (nothing will show as you paste), then press Enter: ").strip()
    if not app_id or not secret:
        sys.exit("App ID and secret are both needed. Run setup again.")
    cfg["app_id"] = app_id
    save(CONFIG, cfg)
    kc_set("app_secret", secret)
    cmd_login(app_id)
    print("\nAll set. The poster will now run by itself every 30 minutes while your Mac is awake.")


def cmd_login(app_id=None):
    app_id = app_id or load(CONFIG, {}).get("app_id", "")
    if not app_id:
        sys.exit("Run setup first.")
    url = "https://www.pinterest.com/oauth/?" + urllib.parse.urlencode(
        {"client_id": app_id, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES, "state": "ufp"})
    print("\n2) Your browser will open Pinterest. Make sure it says Under Fifty Finds, then click 'Give access'.")
    print("   You'll land on a page that shows a code. Copy that code.")
    print("   If the browser does not open, paste this link into it:\n   " + url + "\n")
    webbrowser.open(url)
    code = input("   Paste the code here and press Enter: ").strip()
    token_request({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT})
    cmd_test()


def cmd_test():
    me = api("GET", "/user_account")
    user = me.get("username")
    print(f"Logged in to Pinterest as: {user}")
    if user != EXPECTED_USER:
        print(f"WARNING: expected '{EXPECTED_USER}'. Re-run setup and approve with the Under Fifty Finds account.")
    b = boards()
    print(f"Boards found ({len(b)}): " + ", ".join(sorted(b)))


def cmd_run():
    if not os.path.exists(TOKENS):
        log("not set up yet; skipping")
        return
    code, body = curl(["-L", f"{QUEUE_URL}?t={int(time.time())}"])
    if code != 200:
        log(f"could not read queue ({code})")
        return
    queue = json.loads(body).get("items", [])
    posted = load(POSTED, {})
    now = datetime.now(timezone.utc)
    due = [q for q in queue if q["id"] not in posted
           and datetime.fromisoformat(q.get("not_before", "2000-01-01T00:00:00+00:00")) <= now]
    if not due:
        return
    if api("GET", "/user_account").get("username") != EXPECTED_USER:
        log("logged in to the wrong Pinterest account; not posting")
        return
    board_ids = boards()
    for item in due[:3]:  # never more than 3 per run, so a backlog trickles out
        try:
            bid = board_ids.get(item["board"])
            if not bid:
                raise RuntimeError(f"board not found: {item['board']}")
            if item["type"] == "video":
                media = post_video(item, bid)
            else:
                media = {"source_type": "image_url", "url": item["image_url"]}
            pin = api("POST", "/pins", {"board_id": bid, "title": item["title"][:100], "description": item["description"][:500],
                                        "link": item["link"], "alt_text": item.get("alt_text", "")[:500], "media_source": media})
            posted[item["id"]] = {"pin_id": pin.get("id"), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "type": item["type"]}
            save(POSTED, posted)
            log(f"posted {item['id']} -> pin {pin.get('id')}")
            time.sleep(20)
        except Exception as e:  # keep going; the item stays unposted and is retried next run
            log(f"FAILED {item['id']}: {e}")


def cmd_status():
    for k, v in load(POSTED, {}).items():
        print(k, v)
    print(f"\nLog: {LOG}")


if __name__ == "__main__":
    {"setup": cmd_setup, "login": cmd_login, "test": cmd_test, "run": cmd_run, "status": cmd_status}.get(
        (sys.argv[1:] or ["status"])[0], lambda: print(__doc__))()
