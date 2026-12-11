"""Stage GitHub Pages without rewriting originals, feeds, or image URLs."""
import argparse
import concurrent.futures
import io
import hashlib
import json
import os
import tempfile
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

GENERATED = re.compile(r"slike/ai-[0-9a-f]{16}(?:-story)?\.png\Z")
DEFAULT_BUDGET = 800_000_000
MAX_IMAGE = 425_000

def per_image_limit(image_count, fixed_bytes, budget=DEFAULT_BUDGET):
    # Reserve space for tar headers and future growth, and fail before uploading.
    remaining = budget - 30_000_000 - fixed_bytes
    if remaining < 80_000 * max(image_count, 1):
        raise ValueError("Not enough space to stage images safely; archive policy needs review.")
    available = min(MAX_IMAGE, remaining // max(image_count, 1))
    return (available // 25_000) * 25_000

def copy_page_file(args):
    src, dest, optimize, limit, cache = args
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not optimize or src.stat().st_size <= limit:
        shutil.copyfile(src, dest)
        return 0
    cached = None
    if cache is not None:
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        cached = cache / f"v1-{limit}-{digest}.png"
        if cached.is_file() and not cached.is_symlink() and cached.stat().st_size <= limit:
            try:
                with Image.open(cached) as baked:
                    if baked.format != "PNG":
                        raise ValueError("Cached file is not PNG")
                    baked.verify()
                shutil.copyfile(cached, dest)
                return 1
            except (OSError, SyntaxError, ValueError):
                pass
    with Image.open(src) as image:
        image.load()
        # Keep dimensions, transparency and the PNG path used by existing feeds.
        image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
        # Quantize once per palette, try ordinary PNG compression first.
        # The expensive optimize=True path is a fallback, not the default.
        def save_if_fits(palette, **options):
            result = io.BytesIO()
            palette.save(result, format="PNG", **options)
            if result.tell() > limit:
                return False
            dest.write_bytes(result.getbuffer())
            if cached is not None:
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
                    temp.write(result.getbuffer())
                os.replace(temp.name, cached)
            return True

        for colors in (192, 128, 96, 64, 48, 32, 24, 16, 12, 8):
            palette = image.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            if save_if_fits(palette, compress_level=3) or save_if_fits(palette, compress_level=6):
                return 0
        # Keep the original quality/size fallback for difficult images.
        method = Image.Quantize.FASTOCTREE if image.mode == "RGBA" else Image.Quantize.MEDIANCUT
        for colors in (192, 128, 96, 64, 48, 32, 24, 16, 12, 8):
            palette = image.quantize(colors=colors, method=method, dither=Image.Dither.NONE)
            if save_if_fits(palette, optimize=True):
                return 0
    raise ValueError(f"Cannot optimize {src.name} without changing the original dimensions")

def stage(source, output, budget, cache=None):
    if output.exists():
        raise ValueError("Choose a new output directory")
    tracked = subprocess.check_output(["git", "-C", str(source), "ls-files", "-z"]).decode().split("\0")
    files = []
    fixed_bytes = 0
    count = 0
    for name in tracked:
        if not name or any(p.startswith(".") for p in Path(name).parts) or name == "_config.yml":
            continue
        src = source / name
        if src.is_symlink() or not src.is_file():
            raise ValueError(f"Unexpected tracked entry: {name}")
        optimize = GENERATED.fullmatch(name) is not None
        files.append((src, output / name, optimize))
        if optimize:
            count += 1
        else:
            fixed_bytes += src.stat().st_size
    limit = per_image_limit(count, fixed_bytes, budget)
    output.mkdir()
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    print(f"Staging {len(files)} files; {count} generated images; image limit {limit:,} bytes.", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as pool:
        hits = 0
        for index, hit in enumerate(pool.map(copy_page_file, ((src, dest, opt, limit, cache) for src, dest, opt in files)), 1):
            hits += hit
            if index % 100 == 0 or index == len(files):
                print(f"Staging progress: {index}/{len(files)}; cache hits: {hits}", flush=True)
    for name in ("index.html", "news.json", "analize.html", "analize.json", "CNAME", "analize-feed.xml", "analize-story-feed.xml"):
        if not (output / name).is_file():
            raise ValueError(f"Missing required public file: {name}")
    # Do not expose held analysis bodies in the public data file. The repository
    # keeps the original records for review and does not publish a new queue.
    analyses_path = output / "analize.json"
    document = json.loads(analyses_path.read_text(encoding="utf-8"))
    rows = document.get("analize", [])
    public_rows = [row for row in rows if not (
        isinstance(row, dict) and row.get("status") == "zadrzano_za_urednika"
    )]
    if len(rows) != len(public_rows):
        document["analize"] = public_rows
        analyses_path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / ".nojekyll").touch()
    total = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    if total >= budget:
        raise ValueError(f"Staging size {total:,} is at or above {budget:,} bytes")
    print(f"Staged {len(files)} paths, including {count} generated PNGs ({hits} cache hits); {total:,} bytes.")

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=Path.cwd())
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    cli.add_argument("--cache", type=Path)
    args = cli.parse_args()
    stage(args.source.resolve(), args.output.resolve(), args.budget, args.cache.resolve() if args.cache else None)
