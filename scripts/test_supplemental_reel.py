#!/usr/bin/env python3
"""Private smoke and regression tests for supplemental Reels. Never sends."""
import argparse
import datetime as dt
import tempfile
from pathlib import Path

from prepare_supplemental_reel import (SLOTS, TZ, apply_used_metadata, build_packet,
    make_standard_card, release_tag, select_article, title_key)
from render_premium_short_video import render

DAY = dt.date(2026, 12, 25)

def article(ident="ai-test-one", title="Grad najavio dodatne termine gradskog prevoza",
            stamp="2026-12-25T05:10:00+01:00", sources=None, status="objavljeno"):
    return {"id": ident, "naslov": title, "objavljeno_u": stamp,
            "izvori": sources or ["https://first.example/a","https://second.example/b"],
            "status": status, "kategorija": "Društvo",
            "tekst": ["Nadležni su precizirali da se uvodi dodatni raspored polazaka u toku dana, uz objavljivanje novih termina na zvaničnom sajtu."]}


def tests(rendering):
    good = article()
    different = article("ai-test-two","Nova saobraćajna linija povezuje naselja",
                        stamp="2026-12-25T04:10:00+01:00")
    stale = article("ai-stale","Ranije objavljena tema iz prethodne nedelje", "2026-12-21T18:00:00+01:00")
    future = article("ai-future","Novi raspored objavljen kasnije u toku dana", "2026-12-25T06:10:00+01:00")
    one_host = article("ai-onehost","Saopšten je plan naredne javne sednice", sources=["https://first.example/a","https://www.first.example/b"])
    sensitive = article("ai-sensitive","Tragedija tokom večernjih sati")
    draft = article("ai-draft","Predložen budući tekst redakcije",status="nacrt")
    data = {"analize": [stale, future, one_host, sensitive, draft, different, good]}
    chosen = select_article(data, DAY, "06")
    assert chosen["id"] == good["id"]
    ids, titles, source_sets = set(), set(), set()
    apply_used_metadata({"vest": chosen}, ids, titles, source_sets)
    assert select_article(data, DAY, "06", ids, titles)["id"] == different["id"]
    renamed_identity = article("ai-different-id", good["naslov"])
    assert select_article({"analize":[renamed_identity]}, DAY, "06", ids,titles) is None
    near = article("ai-near", "Grad je najavio dodatne termine gradskog prevoza tokom praznika")
    assert select_article({"analize":[near]}, DAY, "06", ids,titles) is None
    assert select_article({"analize":[different]}, DAY, "06", ids,titles,source_sets) is None
    for denied in [stale, future, one_host, sensitive, draft]:
        assert select_article({"analize":[denied]}, DAY, "06") is None, denied["id"]
    for slot in SLOTS:
        image=make_standard_card(DAY, slot, chosen)
        assert image.size == (1080,1920)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp); image=folder/"TRAG24-06-2026-12-25.png"; video=folder/"TRAG24-06-2026-12-25.mp4"
        make_standard_card(DAY,"06",chosen).save(image)
        if rendering:
            render(image,video,Path("trag24-vesti-podloga.mov"))
            assert video.stat().st_size > 20000
        else:
            # Packet test uses a dummy file; actual video tested separately with --render.
            video.write_bytes(b"x"*21000)
        preview=build_packet(DAY,"06",chosen,video,"12345",False)
        approved=build_packet(DAY,"06",chosen,video,"12345",True)
        assert preview["mode"]=="PREVIEW_ONLY" and preview["publish_enabled"] is False
        assert preview["posts"][0]["media_url"] is None
        post=approved["posts"][0]
        assert approved["mode"]=="PRODUCTION" and approved["publish_enabled"] is True
        assert set(post["destinations"]) == {"facebook","instagram"}
        assert post["program"]=="0600"
        assert post["media_url"].endswith("/standard-reel-06-2026-12-25/TRAG24-06-2026-12-25.mp4")
        assert post["planned_local_time"]=="2026-12-25T06:00:00+01:00"
        assert post["destinations"]["facebook"]["idempotency_key"] != post["destinations"]["instagram"]["idempotency_key"]
        assert build_packet(DAY,"06",chosen,video,"12345",True)["posts"][0]["id"]==post["id"]
        for invalid in (dict(chosen,published_at="2026-12-25T06:10:00+01:00"), dict(chosen,source_urls=["https://first.example/a"])):
            try:
                build_packet(DAY,"06",invalid,video,"12345",True)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid article was accepted")
    assert not set(SLOTS).intersection({"08","11","14","17","20","23"})
    assert len({release_tag(DAY,hour) for hour in SLOTS})==6
    print("PASS: fresh/duplicate/stale/future/one-source/sensitive/draft, six layouts, exact media/time, FB/IG destinations, no TikTok, dedup, preview-only and invalid payload")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--render",action="store_true")
    tests(p.parse_args().render)
