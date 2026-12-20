import copy
import email.utils
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import focus_fallback as fb
import update_analize as importer
import generate_images as images
import build_analysis_social as social

sample = json.loads(Path(sys.argv[1]).read_text())
issued = datetime.fromisoformat(sample["updated"])
replay = issued + timedelta(minutes=5)
item = fb.make_item(sample, replay, [])
assert item and item["status"] == "objavljeno"
assert "0,2 procentnih poena" in item["tekst"][1]
assert "1,0 procentnih poena" in item["tekst"][1]
assert fb.make_item(sample, issued - timedelta(seconds=1), []) is None
assert fb.make_item(sample, replay + timedelta(days=1), []) is None
assert fb.make_item(sample, replay, [item]) is None
for key, value in [
    ("value", {}), ("size", [1, 1, 1, 1, 6]), ("status", {"11": "p"}), ("id", []),
]:
    bad = dict(sample, **{key: value})
    assert fb.make_item(bad, replay, []) is None, key
swapped = copy.deepcopy(sample)
geo = swapped["dimension"]["geo"]["category"]["index"]
geo["RS"], geo["EU27_2020"] = geo["EU27_2020"], geo["RS"]
swapped["value"] = {str((int(k)+6)%12): v for k,v in swapped["value"].items()}
assert fb.make_item(swapped, replay, []) == item
assert not fb.BILLING_ERRORS.intersection("rate_limit_exceeded/tokens".split("/"))

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    db = root / "analize.json"
    db.write_text('{"analize":[]}')
    data = {"analize": []}
    with patch.object(importer, "ANALYSES", db), patch.object(fb, "fetch", return_value=sample):
        with patch.dict(os.environ, {"TRAG24_FOCUS_FALLBACK":"0"}):
            importer.maybe_run_fallback(replay, data, data["analize"])
        assert data == {"analize": []}
        with patch.dict(os.environ, {"TRAG24_FOCUS_FALLBACK":"1"}):
            importer.maybe_run_fallback(replay, data, data["analize"])
            importer.maybe_run_fallback(replay, data, data["analize"])
        assert json.loads(db.read_text())["analize"] == [item]
    (root / "slike").mkdir()
    (root / "index.html").write_text("<!doctype html><title>TRAG 24</title>")
    with patch.multiple(images, ROOT=root, DATA=db, IMAGES=root/"slike"):
        images.main()
    with patch.multiple(social, ROOT=root, OUT=root/"analiza"):
        social.generate()
    uid = item["id"]
    html = (root/"analiza"/(uid+".html")).read_text()
    assert item["naslov"] in html and fb.SOURCE in html and "bez generativne" in html
    for suffix, img in (("feed", ".png"), ("story-feed", "-story.png")):
        rss = ET.parse(root/("analize-"+suffix+".xml")).getroot()
        at_issue = social.budget_feed(rss, replay)
        entries = at_issue.findall("./channel/item")
        assert len(entries) == 1 and entries[0].findtext("guid") == uid
        assert img+"?v=" in entries[0].find("enclosure").attrib["url"]
        assert email.utils.parsedate_to_datetime(entries[0].findtext("pubDate")) == replay
        assert not social.budget_feed(rss, replay + timedelta(days=1)).findall("./channel/item")
        print(suffix, entries[0].find("enclosure").attrib["length"], "bajta")
print("Prošla privatna proba; podaci, HTML, slike, oba RSS-a, duplikati i starost.")
print(item["naslov"])
