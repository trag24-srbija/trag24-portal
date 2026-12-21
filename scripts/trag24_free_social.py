#!/usr/bin/env python3
"""One same-day service bulletin, through Buffer directly. Dry-run by default."""
import argparse
import base64
from datetime import datetime
from io import BytesIO
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Belgrade")
PORTAL = "https://www.trag24.rs"
NETWORKS = ("facebook", "instagram", "tiktok")
STATE_BRANCH = "trag24-free-social-ledger"
SLOTS = {(8, 11), (12, 11), (16, 11), (20, 11)}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def http(url, *, data=None, headers=None, method=None):
    with build_opener(NoRedirect).open(Request(url, data, headers or {}, method=method), timeout=30) as r:
        return json.load(r)

def encode(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")

def choose(feed, now):
    now = now.astimezone(TZ)
    candidates = []
    for item in feed.get("articles", []):
        try:
            url = item["source_url"]
            p = urlsplit(url)
            stamp = datetime.fromisoformat(item["published_at"])
            if stamp.tzinfo is None:
                continue
            stamp = stamp.astimezone(TZ)
            if not re.fullmatch(r"[0-9a-f]{16,40}", item["id"]):
                continue
            if (p.scheme != "https" or p.netloc != "www.putevi-srbije.rs"
                    or p.query or p.fragment or stamp.date() != now.date() or stamp > now):
                continue
            path = unquote(p.path).lower()
            if not re.fullmatch(r"/index\.php/sr/servisne-informacije-all/\d{2}-\d{2}-\d{4}-(?:сервисне-информације|servisne-informacije)-\d{1,2}-\d{2}(?:-ч|h)?", path):
                continue
            if not path.split("/")[-1].startswith(now.strftime("%d-%m-%Y-")):
                continue
            if not re.fullmatch(r"Stanje na državnim putevima: servisni izveštaj u (?:[01]?\d|2[0-3]):[0-5]\d", item["title"]):
                continue
            candidates.append((stamp, item["id"], url))
        except (KeyError, TypeError, ValueError):
            continue
    if not candidates:
        return None
    stamp, ident, url = max(candidates)
    return {
        "id": ident, "day": now.date().isoformat(), "url": url,
        "title": "Stanje na državnim putevima",
        "date_label": stamp.strftime("%d.%m.%Y. u %H:%M"),
    }

def caption(story):
    return ("Stanje na državnim putevima | " + story["date_label"]
            + "\nPutevi Srbije objavili su servisni pregled. Detalje o deonicama proverite u zvaničnom izveštaju.\n"
            + story["url"] + "\n\nTRAG 24 · " + PORTAL)

def card(story):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1080, 1350), "#121d2e")
    draw = ImageDraw.Draw(im)
    def font(size, bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans" + ("-Bold" if bold else "") + ".ttf", size)
    draw.rounded_rectangle((48, 48, 1032, 1302), 30, outline="#d5b472", width=4)
    draw.text((105, 123), "TRAG 24", font=font(62, True), fill="#d5b472")
    draw.text((105, 233), "SERVISNE INFORMACIJE", font=font(37, True), fill="#ffffff")
    draw.line((105, 315, 975, 315), fill="#d5b472", width=4)
    draw.multiline_text((105, 470), "Stanje na\ndržavnim\nputevima", font=font(105, True), fill="#ffffff", spacing=17)
    draw.text((105, 1050), story["date_label"], font=font(44), fill="#ffffff")
    draw.text((105, 1140), "Izvor: Putevi Srbije", font=font(44, True), fill="#d5b472")
    out = BytesIO()
    im.save(out, "JPEG", quality=88)
    return out.getvalue()

class Buffer:
    def __init__(self, key):
        self.headers = {"Authorization": "Bearer " + key}
    def graph(self, query, variables=None):
        obj = http("https://api.buffer.com", data=encode({"query":query, "variables":variables or {}}),
                   headers={**self.headers,"Content-Type":"application/json"})
        if obj.get("errors") or "data" not in obj:
            raise RuntimeError("Buffer GraphQL: odgovor nije potvrđen")
        return obj["data"]
    def upload(self, org, media):
        b64 = lambda s: base64.b64encode(s.encode()).decode()
        data = http("https://uploads.buffer.com/uploads", data=media, headers={
            **self.headers, "Tus-Resumable":"1.0.0", "Content-Type":"application/offset+octet-stream",
            "Upload-Length":str(len(media)), "Upload-Metadata":"filename " + b64("trag24-putevi.jpg")
            + ",organizationId " + b64(org)})
        if data.get("status") != "ready" or not data.get("id"):
            raise RuntimeError("Buffer nije potvrdio sliku")
        return data["id"]
    def post(self, service, channel, story, asset):
        inp = {"text":caption(story), "channelId":channel, "mode":"shareNow",
               "schedulingType":"automatic","assets":[{"image":{"id":asset}}]}
        if service == "instagram":
            inp["metadata"] = {"instagram":{"type":"post","shouldShareToFeed":True}}
        if service == "tiktok":
            inp["metadata"] = {"tiktok":{"title":story["title"],"isAiGenerated":False}}
        r = self.graph("""mutation Publish($input: CreatePostInput!) {
          createPost(input: $input) {
            __typename
            ... on PostActionSuccess { post { id status } }
            ... on MutationError { message }
          } }""", {"input":inp})["createPost"]
        if r["__typename"] == "MutationError":
            return {"status":"rejected"}
        if r["__typename"] != "PostActionSuccess" or not r.get("post", {}).get("id"):
            raise RuntimeError("Buffer nije dao ID")
        return {"status":"accepted"}

class Ledger:
    def __init__(self, repo, token, day, default_sha):
        base = "https://api.github.com/repos/" + repo
        self.base = base
        self.url = base + "/contents/ledger/" + day + ".json"
        self.headers = {"Authorization":"Bearer "+token, "Accept":"application/vnd.github+json",
                        "Content-Type":"application/json","User-Agent":"TRAG24-Free-Social"}
        self.sha = None
        try:
            http(base + "/git/ref/heads/" + STATE_BRANCH, headers=self.headers)
        except HTTPError as e:
            if e.code != 404:
                raise
            http(base + "/git/refs", headers=self.headers, data=encode({
                "ref":"refs/heads/"+STATE_BRANCH,"sha":default_sha}))
    def read(self):
        try:
            r = http(self.url + "?ref=" + STATE_BRANCH, headers=self.headers)
        except HTTPError as e:
            if e.code == 404:
                return None
            raise
        self.sha = r["sha"]
        return json.loads(base64.b64decode(r["content"]))
    def save(self, state):
        data = {"message":"TRAG24: evidencija redovne objave", "branch":STATE_BRANCH,
                "content":base64.b64encode(encode(state)).decode()}
        if self.sha:
            data["sha"] = self.sha
        self.sha = http(self.url, headers=self.headers,data=encode(data),method="PUT")["content"]["sha"]

def deliver(ledger, buffer, org, channels, candidate):
    state = ledger.read()
    if state is None:
        if candidate is None:
            return None
        state = {"story": candidate, "channels": {}}
        ledger.save(state)
    pending = [n for n in NETWORKS if state["channels"].get(n,{}).get("status") not in ("attempting","accepted")]
    if not pending:
        return state
    asset = buffer.upload(org, card(state["story"]))
    for net in pending:
        # Store intent before the mutation. An unknown outcome is never retried automatically.
        state["channels"][net] = {"status":"attempting"}
        ledger.save(state)
        try:
            result = buffer.post(net,channels[net],state["story"],asset)
        except Exception:
            print(net + ": ishod nepoznat; nema automatskog ponavljanja")
            continue
        state["channels"][net] = result
        ledger.save(state)
    return state

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--slot", default="")
    parser.add_argument("--preview")
    args = parser.parse_args()
    now = datetime.now(TZ)
    feed = http(PORTAL+"/news.json?fresh="+str(int(now.timestamp())))
    story = choose(feed,now)
    if not args.publish:
        print(json.dumps(story,ensure_ascii=False))
        if story and args.preview:
            with open(args.preview,"wb") as out:
                out.write(card(story))
        return
    # The cron event, not runner start time, defines the requested local slot.
    hour, minute = map(int, args.slot.split(":"))
    if ((hour, minute) not in SLOTS or not 0 <= now.hour*60+now.minute-hour*60-minute < 59):
        print("Van predviđenog termina; ništa nije poslato")
        return
    keys = ["TRAG24_BUFFER_FREE_KEY", "TRAG24_BUFFER_ORG"] + ["TRAG24_BUFFER_"+n.upper() for n in NETWORKS]
    if not all(os.getenv(k) for k in keys):
        raise SystemExit("Nedostaje ključ ili identifikator naloga; ništa nije poslato.")
    channels = {n:os.environ["TRAG24_BUFFER_"+n.upper()] for n in NETWORKS}
    if len(set(channels.values())) != len(channels):
        raise SystemExit("Kanali moraju imati različite identifikatore.")
    ledger = Ledger(os.environ["GITHUB_REPOSITORY"],os.environ["GH_TOKEN"],now.date().isoformat(),os.environ["GITHUB_SHA"])
    result = deliver(ledger, Buffer(os.environ["TRAG24_BUFFER_FREE_KEY"]), os.environ["TRAG24_BUFFER_ORG"], channels, story)
    print("Nema prikladne sveže vesti" if not result else json.dumps(result["channels"]))
    if result and any(v["status"] != "accepted" for v in result["channels"].values()):
        raise SystemExit("Objava nije prihvaćena na svim kanalima. Pogledaj statuse.")

if __name__ == "__main__":
    main()
