#!/usr/bin/env python3
"""Post a story's two Instagram slides as a carousel, with the first caption in its caption file.

Used by .github/workflows/instagram-post.yml. Steps for each slug:
  1. Make JPEG copies of <slug>-ig-1.png and -ig-2.png (Instagram's API takes JPEG only).
  2. (The workflow commits the JPEGs so the site deploys them.)
  3. Wait until both JPEGs are live on the site.
  4. Create a container per image, then a carousel container with the caption, then publish.
  5. Write <slug>-ig-posted.json so the same slides are never posted twice.

Commands:
  ig_post.py jpegs  <assets_dir> <slug>...        make missing JPEGs, print the paths made
  ig_post.py post   <assets_dir> <site_assets_url> <slug>...
  ig_post.py caption <assets_dir> <slug>          print the caption that would be posted
  ig_post.py check   <assets_dir>                 check the token and which account it posts to
Env for post: IG_ACCESS_TOKEN (a Unified Login token from the Meta app), optional IG_USERNAME or
IG_USER_ID (which account, if the token has several), IG_API_VERSION (default v26.0),
IG_GRAPH_HOST (default https://graph.facebook.com), WAIT_MINUTES (default 20).
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

FB_HOST, IG_HOST = "https://graph.facebook.com", "https://graph.instagram.com"
# Unified Login tokens use graph.facebook.com; Instagram Login tokens use graph.instagram.com.
# If IG_GRAPH_HOST isn't set, account_id() tries both and keeps the one that works.
HOST = (os.environ.get("IG_GRAPH_HOST") or FB_HOST).rstrip("/")
VERSION = os.environ.get("IG_API_VERSION") or "v26.0"
MAX_CAPTION = 2200


def log(*a):
    print(*a, flush=True)


def caption_for(assets, slug):
    """First version in <slug>-caption.txt: drop its label line (STEPS-FIRST, DATA-FIRST...),
    stop at a '---' line or the SHORT label."""
    path = os.path.join(assets, f"{slug}-caption.txt")
    with open(path, encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and lines[0].strip().isupper() and len(lines[0].split()) <= 3:
        lines.pop(0)  # the version label
    out = []
    for ln in lines:
        if ln.strip() == "---" or ln.strip() == "SHORT":
            break
        out.append(ln)
    text = "\n".join(out).strip()
    if not text:
        sys.exit(f"{path}: no caption text found")
    if len(text) > MAX_CAPTION:
        sys.exit(f"{path}: caption is {len(text)} characters; Instagram allows {MAX_CAPTION}")
    return text


def make_jpegs(assets, slug):
    from PIL import Image
    made = []
    for n in (1, 2):
        png = os.path.join(assets, f"{slug}-ig-{n}.png")
        jpg = os.path.join(assets, f"{slug}-ig-{n}.jpg")
        if not os.path.exists(png):
            sys.exit(f"missing {png}")
        if os.path.exists(jpg) and os.path.getmtime(jpg) >= os.path.getmtime(png):
            continue
        im = Image.open(png)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        im.save(jpg, "JPEG", quality=92, optimize=True, progressive=False)
        made.append(jpg)
    return made


class ApiError(Exception):
    pass


def api(method, path, soft=False, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    url = f"{HOST}/{VERSION}/{path.lstrip('/')}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        body = body.replace(os.environ["IG_ACCESS_TOKEN"], "***")
        msg = f"Instagram API {method} {HOST}/{path} failed: HTTP {e.code} {body}"
        if soft:
            raise ApiError(msg)
        sys.exit(msg)
    except urllib.error.URLError as e:
        msg = f"Instagram API {method} {HOST}/{path} failed: {e.reason}"
        if soft:
            raise ApiError(msg)
        sys.exit(msg)


def account_id():
    """The Instagram account this token can publish to (Unified Login token: /me is the system user)."""
    global HOST
    hosts = [HOST] if os.environ.get("IG_GRAPH_HOST") else [FB_HOST, IG_HOST]
    accts, errors = None, []
    for h in hosts:
        HOST = h.rstrip("/")
        try:
            if HOST == IG_HOST:  # Instagram Login token: /me is the Instagram account
                me = api("GET", "me", soft=True, fields="user_id,username")
                accts = [{"id": me.get("user_id") or me.get("id"), "username": me.get("username", "")}]
            else:  # Unified Login token: /me is the system user
                accts = api("GET", "me/assigned_instagram_accounts", soft=True, fields="id,username").get("data", [])
            break
        except ApiError as e:
            errors.append(str(e))
    if accts is None:
        sys.exit("The token didn't work:\n" + "\n".join(errors))
    log(f"API host: {HOST}")
    want = (os.environ.get("IG_USERNAME") or "").lstrip("@").lower()
    want_id = os.environ.get("IG_USER_ID") or ""
    if want_id:
        accts = [a for a in accts if str(a.get("id")) == want_id]
    elif want:
        accts = [a for a in accts if a.get("username", "").lower() == want]
    if len(accts) != 1:
        names = ", ".join("@" + a.get("username", "?") for a in accts) or "none"
        sys.exit(f"Need exactly one Instagram account for this token, found: {names}. "
                 "Set the IG_USERNAME variable (or IG_USER_ID secret) to choose.")
    log(f"posting as @{accts[0].get('username')}")
    return accts[0]["id"]


def wait_live(url, minutes):
    deadline = time.time() + minutes * 60
    while True:
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "ig-post-action"})
            with urllib.request.urlopen(req, timeout=30) as r:
                ctype = r.headers.get("content-type", "")
                if r.status == 200 and "jpeg" in ctype:
                    log(f"live: {url}")
                    return
                log(f"not ready ({r.status} {ctype}): {url}")
        except Exception as e:  # 404 until the deploy finishes
            log(f"not ready ({e}): {url}")
        if time.time() > deadline:
            sys.exit(f"{url} was not live after {minutes} minutes; is the site deploy finished?")
        time.sleep(30)


def wait_container(cid):
    for _ in range(10):  # Meta: check about once a minute, for no more than five minutes
        st = api("GET", cid, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            sys.exit(f"container {cid} status {st}")
        time.sleep(30)
    sys.exit(f"container {cid} not ready after five minutes")


def post(assets, site_assets, slug):
    marker = os.path.join(assets, f"{slug}-ig-posted.json")
    if os.path.exists(marker):
        log(f"{slug}: already posted ({marker}), skipping")
        return False
    caption = caption_for(assets, slug)
    user = account_id()
    urls = [f"{site_assets.rstrip('/')}/{slug}-ig-{n}.jpg" for n in (1, 2)]
    for u in urls:
        wait_live(u, int(os.environ.get("WAIT_MINUTES", "20")))
    children = []
    for u in urls:
        cid = api("POST", f"{user}/media", image_url=u, is_carousel_item="true")["id"]
        wait_container(cid)
        children.append(cid)
    carousel = api("POST", f"{user}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    wait_container(carousel)
    media = api("POST", f"{user}/media_publish", creation_id=carousel)["id"]
    link = api("GET", media, fields="permalink").get("permalink", "")
    with open(marker, "w") as f:
        json.dump({"slug": slug, "media_id": media, "permalink": link,
                   "posted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f, indent=2)
        f.write("\n")
    log(f"{slug}: posted {link or media}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"Posted **{slug}** to Instagram: {link or media}\n")
    return True


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, assets = sys.argv[1], sys.argv[2]
    if cmd == "jpegs":
        for slug in sys.argv[3:]:
            for p in make_jpegs(assets, slug):
                print(p)
    elif cmd == "check":
        if not os.environ.get("IG_ACCESS_TOKEN"):
            sys.exit("IG_ACCESS_TOKEN is not set")
        log(f"token works; account id {account_id()}")
    elif cmd == "caption":
        print(caption_for(assets, sys.argv[3]))
    elif cmd == "post":
        site, slugs = sys.argv[3], sys.argv[4:]
        if not os.environ.get("IG_ACCESS_TOKEN"):
            sys.exit("IG_ACCESS_TOKEN is not set")
        for slug in slugs:
            post(assets, site, slug)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
