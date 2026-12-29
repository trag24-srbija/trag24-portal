#!/usr/bin/env python3
"""Automatic morning video from multi-source TRAG 24 analyses."""
import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import wave
from urllib.request import Request, urlopen
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from PIL import ImageFont

TZ=ZoneInfo("Europe/Belgrade")
KEYS=re.compile(r"srbij|beograd|zemun|smederev|novi sad|niš|kragujev|subotic|pančev|leskov|kraljev|vojvodin|kosov|skupštin|polumaraton",re.I)

def recent(day):
    end=dt.datetime.combine(day,dt.time(8),TZ)
    start=end-dt.timedelta(hours=24)
    data=json.loads(Path("analize.json").read_text(encoding="utf-8"))["analize"]
    found=[]
    for a in data:
        try:
            stamp=dt.datetime.fromisoformat(a["objavljeno_u"].replace("Z","+00:00")).astimezone(TZ)
        except (KeyError,TypeError,ValueError):
            continue
        title=str(a.get("naslov",""))
        urls=a.get("izvori",[])
        if not isinstance(urls,list): continue
        urls=[x for x in urls if isinstance(x,str) and x.startswith("https://")]
        by_host={}
        for u in urls:
            try: host=(urlparse(u).hostname or "").removeprefix("www.")
            except ValueError: continue
            if host: by_host.setdefault(host,u)
        hosts=list(by_host)
        urls=list(by_host.values())
        if stamp.date()!=day and re.search(r"\b(danas|sutra|večeras|jutros|sinoć)\b",title,re.I): continue
        if re.search("izbor|glasan|birališt",title,re.I) and re.search("završen|zatvoren|pobedi|rezultat",title,re.I) and stamp.date()==day and re.search("danas|jutros",title,re.I): continue
        if a.get("status")!="objavljeno" or not start<=stamp<=end or len(hosts)<2 or not KEYS.search(title):
            continue
        body=a.get("tekst",[])
        if not isinstance(body,list):body=[body]
        brief=""
        for t in body:
            if not isinstance(t,str) or not t.startswith("ŠTA SE DOGODILO:"): continue
            sentence=re.split(r"(?<![0-9])(?<=[.!?])(?<![0-9]\.)\s+", " ".join(t.split(":",1)[1].split()))[0]
            if not sentence.endswith((".","!","?")) or len(sentence.split())>43: continue
            if stamp.date()!=day and re.search(r"\b(danas|sutra|večeras|jutros|sinoć)\b",sentence,re.I): continue
            brief=sentence
            break
        found.append((stamp,{"title":title,"summary":brief,"sources":hosts[:3],"urls":urls[:3]}))
    found.sort(key=lambda x:x[0],reverse=True)
    chosen=[]
    for _,x in found:
        def words(y):
            return {w[:5] for w in re.findall(r"[a-zčćžšđ]{4,}",y.lower()) if not w.startswith(("srbij","prema","nakon","zbog"))}
        def duplicate(old):
            if set(old["urls"]) & set(x["urls"]): return True
            election=r"\b(?:izbori|izbora|izborima|birališt|biračk|glasanj|izlaznost)"
            if all(re.search(election,t["title"],re.I) for t in (old,x)): return True
            names=lambda t:{w[:5] for w in re.findall(r"\b[A-ZČĆŽŠĐ][a-zčćžšđ]{3,}",t["title"])}
            if len(names(old) & names(x))>=2: return True
            a,b=words(old["title"]),words(x["title"])
            return len(a&b)>=2 and len(a&b)>=.5*min(len(a),len(b))
        if any(duplicate(old) for old in chosen): continue
        chosen.append(x)
        if len(chosen)==3:break
    return chosen

API = "https://generativelanguage.googleapis.com/v1beta"
INTRO = 8
STUDIO = Path("assets/trag24-studio-vertical.mp4")


def gemini(path, body=None):
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    with urlopen(Request(API + path, data=data, headers=headers), timeout=60) as response:
        return json.load(response)


def narrate(topics, root, short=False):
    voice = "Aoede"
    for i, topic in enumerate(topics):
        script = topic["title"].rstrip(".!?") + "."
        if not short and topic["summary"] and len(topic["summary"].split())>len(script.split()):
            script=topic["summary"]
        topic["narration"]=script
        result = gemini("/interactions", {
            "model": "gemini-3.8-flash-lite-tts",
            "input": [{"type": "user_input", "content": [{
                "type": "text", "text": script,
                "annotations": [{"type": "speech_metadata", "style": "Professional Serbian Ekavian TV news anchor. Calm, firm delivery, clear diction and steady pace."}]
            }]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        })
        audio = [item["data"] for step in result["steps"] if step["type"] == "model_output"
                 for item in step["content"] if item["type"] == "audio"]
        (root / f"voice-{i}.wav").write_bytes(base64.b64decode(audio[-1], validate=True))


def caption(title, face):
    lines = [""]
    for word in title.split():
        trial = " ".join(filter(None, (lines[-1], word)))
        if face.getlength(trial) <= 390:
            lines[-1] = trial
        elif len(lines) < 5 and face.getlength(word) <= 390:
            lines.append(word)
        else:
            while lines[-1] and face.getlength(lines[-1] + "…") > 390:
                lines[-1] = lines[-1][:-1]
            lines[-1] = lines[-1].rstrip() + "…"
            break
    return r"\N".join(lines).replace("{", "(").replace("}", ")")


def stamp(seconds):
    minutes, centis = divmod(round(seconds * 100), 6000)
    whole, frac = divmod(centis, 100)
    return f"0:{minutes:02}:{whole:02}.{frac:02}"


def render_studio(chosen, root):
    import imageio_ffmpeg

    face = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 512
PlayResY: 910
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Studio,DejaVu Sans,22,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,35,35,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    cues = []
    now = INTRO
    inputs = []
    filters = []
    for i, item in enumerate(chosen):
        path = root / f"voice-{i}.wav"
        with wave.open(str(path)) as wav:
            duration = wav.getnframes() / wav.getframerate()
        end = now + duration
        cues.append((now, end, caption(item["title"], face)))
        inputs += ["-i", str(path)]
        filters.append(f"[{i+1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[v{i}]")
        now = end

    if now > 86:
        raise RuntimeError("Naracija je preduga za odobreni studijski snimak.")
    if now < 78:
        interval=(85-now)/len(chosen)
        for item in chosen:
            label=item["title"]+" • "+", ".join(item["sources"][:2])
            cues.append((now,now+interval,caption(label,face)))
            now+=interval
    cues.append((now, 89.5, "Pratite TRAG 24"))
    ass = root / "studio.ass"
    content = [f"Dialogue: 0,{stamp(start)},{stamp(end)},Studio,,0,0,0,,"
               + r"{\pos(257,446)}" + label for start, end, label in cues]
    ass.write_text(header + "\n".join(content) + "\n", encoding="utf-8")

    tracks = "".join(f"[v{i}]" for i in range(len(chosen)))
    filters += [
        f"{tracks}concat=n={len(chosen)}:v=0:a=1,adelay={INTRO * 1000}:all=1,apad[news]",
        "[0:a]aresample=48000,volume='if(lt(t,8),1,0.16)':eval=frame[studio]",
        "[studio][news]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=0:latency=1[a]",
    ]
    mp4 = root / "SRBIJA-SE-BUDI.mp4"
    subprocess.run([
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(STUDIO), *inputs, "-filter_complex", ";".join(filters),
        "-map", "0:v:0", "-map", "[a]", "-vf", f"ass={ass},scale=1080:1920,setsar=1",
        "-t", "89.5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(mp4),
    ], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="")
    args = parser.parse_args()
    day = dt.date.fromisoformat(args.date) if args.date else dt.datetime.now(TZ).date()
    chosen = recent(day)
    if not chosen:
        print("SKIP: nema svežih analiza o Srbiji sa najmanje dva izvora")
        return
    root = Path("morning_output")
    root.mkdir(exist_ok=True)
    narrate(chosen, root)
    seconds=0
    for i in range(len(chosen)):
        with wave.open(str(root / f"voice-{i}.wav")) as wav:
            seconds+=wav.getnframes()/wav.getframerate()
    if seconds>86-INTRO:
        narrate(chosen,root,short=True)
    render_studio(chosen, root)
    meta = {
        "program": "Srbija se budi", "datum": day.isoformat(),
        "vreme": "08:00 Europe/Belgrade", "status": "nacrt", "teme": chosen,
        "napomena": "Pregled objavljenih analiza sa najmanje dva navedena izvora; bez nezavisne potvrde",
    }
    (root / "opis.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

