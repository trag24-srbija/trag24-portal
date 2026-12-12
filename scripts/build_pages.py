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

def valid_png(path):
    try:
        with Image.open(path) as image:
            if image.format != "PNG":
                return False
            image.verify()
        return True
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False

def placeholder(src, dest, limit):
    # Keep the public URL and media type valid, even for broken source images.
    size = (1080, 1920) if src.name.endswith("-story.png") else (1200, 630)
    result = io.BytesIO()
    Image.new("RGB", size, "#101d30").save(result, format="PNG", optimize=True)
    if result.tell() > limit:
        raise ValueError("Fallback PNG would exceed the reserved image budget")
    dest.write_bytes(result.getbuffer())
    print(f"::warning::Using a neutral placeholder for image {src.name}", flush=True)
    return 0

def copy_page_file(args):
    src, dest, optimize, limit, cache = args
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not optimize:
        shutil.copyfile(src, dest)
        return 0
    if src.stat().st_size <= limit and valid_png(src):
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
    try:
        with Image.open(src) as original:
            if original.format != "PNG":
                raise ValueError("Expected generated PNG")
            original.load()
            mode = "RGBA" if "A" in original.getbands() or "transparency" in original.info else "RGB"
            image = original.convert(mode)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return placeholder(src, dest, limit)

    def save_if_fits(candidate, **options):
        result = io.BytesIO()
        candidate.save(result, format="PNG", **options)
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
    method = Image.Quantize.FASTOCTREE if image.mode == "RGBA" else Image.Quantize.MEDIANCUT
    for colors in (192, 128, 96, 64, 48, 32, 24, 16, 12, 8):
        palette = image.quantize(colors=colors, method=method, dither=Image.Dither.NONE)
        if save_if_fits(palette, optimize=True):
            return 0
    # If compression alone fails, keep the aspect ratio, URL and PNG format.
    # Never change the original or loosen the site-wide budget.
    for fraction in (0.75, 0.60, 0.50, 0.35, 0.25, 0.125):
        scaled = image.resize(tuple(max(1, round(d * fraction)) for d in image.size), Image.Resampling.LANCZOS)
        for colors in (192, 128, 64, 32, 16):
            palette = scaled.quantize(colors=colors, method=method, dither=Image.Dither.NONE)
            if save_if_fits(palette, compress_level=6):
                print(f"::warning::Reduced dimensions of {src.name} to {scaled.width}x{scaled.height} for Pages", flush=True)
                return 0
    return placeholder(src, dest, limit)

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
