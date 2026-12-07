"""Stage GitHub Pages without rewriting originals, feeds, or image URLs."""
import argparse
import concurrent.futures
import io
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
    return min(MAX_IMAGE, remaining // max(image_count, 1))

def copy_page_file(args):
    src, dest, optimize, limit = args
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not optimize or src.stat().st_size <= limit:
        shutil.copyfile(src, dest)
        return
    with Image.open(src) as image:
        image.load()
        # Keep dimensions, transparency and the PNG path used by existing feeds.
        image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
        for colors in (192, 128, 96, 64, 48, 32, 24, 16, 12, 8):
            result = io.BytesIO()
            method = Image.Quantize.FASTOCTREE if image.mode == "RGBA" else Image.Quantize.MEDIANCUT
            image.quantize(colors=colors, method=method, dither=Image.Dither.NONE).save(result, format="PNG", optimize=True)
            if result.tell() <= limit:
                dest.write_bytes(result.getbuffer())
                return
    raise ValueError(f"Cannot optimize {src.name} without changing the original dimensions")

def stage(source, output, budget):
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
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for _ in pool.map(copy_page_file, ((src, dest, opt, limit) for src, dest, opt in files)):
            pass
    for name in ("index.html", "news.json", "analize.html", "analize.json", "CNAME", "analize-feed.xml", "analize-story-feed.xml"):
        if not (output / name).is_file():
            raise ValueError(f"Missing required public file: {name}")
    (output / ".nojekyll").touch()
    total = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    if total >= budget:
        raise ValueError(f"Staging size {total:,} is at or above {budget:,} bytes")
    print(f"Staged {len(files)} paths, including {count} generated PNGs; {total:,} bytes.")

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=Path.cwd())
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    args = cli.parse_args()
    stage(args.source.resolve(), args.output.resolve(), args.budget)
