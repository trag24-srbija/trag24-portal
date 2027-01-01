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
import struct
import zlib
from pathlib import Path

from PIL import Image

GENERATED = re.compile(r"slike/ai-[0-9a-f]{16}(?:-story)?\.png\Z")
DEFAULT_BUDGET = 850_000_000
MAX_IMAGE = 425_000
MIN_IMAGE = 75_000
STAGING_RESERVE = 30_000_000

def per_image_limit(image_count, fixed_bytes, budget=DEFAULT_BUDGET):
    remaining = budget - STAGING_RESERVE - fixed_bytes
    if remaining < 0:
        raise ValueError("Fixed files exceed the staging budget with reserve; archive policy needs review.")
    available = min(MAX_IMAGE, remaining // max(image_count, 1))
    # The byte limit is an upper bound per PNG, not its actual staged size.
    # At the existing quality floor, stage and measure instead of rejecting
    # based on every image taking its maximum size. Never lower the floor.
    return max(MIN_IMAGE, (available // 25_000) * 25_000)

def checked_staging_size(output, budget):
    total = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    if total >= budget:
        raise ValueError(f"Staging size {total:,} is at or above {budget:,} bytes")
    usable = budget - STAGING_RESERVE
    if total > usable:
        raise ValueError(
            f"Staging size {total:,} exceeds {usable:,} bytes after reserving "
            f"{STAGING_RESERVE:,} bytes; archive policy needs review."
        )
    return total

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

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_parts(data):
    """Return exact non-image chunks and the concatenated lossless IDAT stream."""
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature")
    offset = len(PNG_SIGNATURE)
    before, after, idat = [], [], []
    ended = False
    while offset < len(data):
        if len(data) - offset < 12:
            raise ValueError("Truncated PNG")
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + length + 12
        if end > len(data):
            raise ValueError("Truncated PNG chunk")
        payload = data[offset + 8:end - 4]
        crc = struct.unpack_from(">I", data, end - 4)[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            raise ValueError("Invalid PNG CRC")
        if kind == b"IDAT":
            if after:
                raise ValueError("Non-consecutive IDAT")
            idat.append(payload)
        else:
            (after if idat else before).append(data[offset:end])
        offset = end
        if kind == b"IEND":
            ended = True
            break
    if not ended or offset != len(data) or not idat or not before:
        raise ValueError("Incomplete PNG")
    return before, after, b"".join(idat)


def png_idat(payload):
    return (struct.pack(">I4s", len(payload), b"IDAT") + payload
            + struct.pack(">I", zlib.crc32(b"IDAT" + payload) & 0xffffffff))


def unchanged_png(original, candidate):
    """Stronger than a pixel comparison: all other chunks and filtered rows match."""
    a, b, raw = png_parts(original)
    c, d, compressed = png_parts(candidate)
    return a == c and b == d and zlib.decompress(raw) == zlib.decompress(compressed)


def lossless_png(data):
    # Do not resize, quantize, change filters or strip metadata. Recompress only
    # the already-selected stage image's IDAT stream, with identical raw rows.
    before, after, compressed = png_parts(data)
    raw = zlib.decompress(compressed)
    candidate = PNG_SIGNATURE + b"".join(before) + png_idat(zlib.compress(raw, 9)) + b"".join(after)
    if len(candidate) >= len(data):
        return data
    if not unchanged_png(data, candidate):
        raise ValueError("Lossless PNG verification failed")
    return candidate


def apply_lossless(dest, cache):
    data = dest.read_bytes()
    if cache is not None:
        cached = cache / ("v2-lossless-" + hashlib.sha256(data).hexdigest() + ".png")
        if cached.is_file() and not cached.is_symlink():
            try:
                result = cached.read_bytes()
                if len(result) <= len(data) and unchanged_png(data, result):
                    dest.write_bytes(result)
                    return len(data) - len(result), 1
            except (OSError, ValueError, zlib.error):
                pass
    try:
        result = lossless_png(data)
    except (ValueError, zlib.error):
        # An unusual or broken PNG must not be modified by this new step.
        return 0, 0
    if cache is not None:
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
            temp.write(result)
        os.replace(temp.name, cached)
    if result != data:
        dest.write_bytes(result)
    return len(data) - len(result), 0


def stage_page_file(args):
    hit = copy_page_file(args)
    _, dest, optimize, _, cache = args
    if not optimize:
        return hit, 0, 0
    saved, lossless_hit = apply_lossless(dest, cache)
    return hit, saved, lossless_hit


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

    # Bound work on large photos before quantizing. Repeated full-resolution
    # palette searches can exhaust the build deadline after a cold cache.
    # Keep the original and the public PNG URL unchanged.
    original_size = image.size
    pixel_target = min(650_000, max(240_000, 5 * limit))
    factor = min(1.0, (pixel_target / (image.width * image.height)) ** 0.5)
    for fraction in (1.0, 0.75, 0.5, 0.25, 0.125):
        scale = factor * fraction
        size = tuple(max(1, round(d * scale)) for d in original_size)
        scaled = image if size == original_size else image.resize(size, Image.Resampling.BILINEAR)
        for colors in (192, 64, 24):
            palette = scaled.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            if save_if_fits(palette, compress_level=3):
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
    if fixed_bytes + count * limit > budget - STAGING_RESERVE:
        print(
            "Conservative image estimate exceeds the staging allocation at the existing "
            "quality floor; staging will be measured against the unchanged reserve.",
            flush=True,
        )
    output.mkdir()
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    print(f"Staging {len(files)} files; {count} generated images; image limit {limit:,} bytes.", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as pool:
        hits = saved = lossless_hits = 0
        for index, (hit, savings, lossless_hit) in enumerate(pool.map(stage_page_file, ((src, dest, opt, limit, cache) for src, dest, opt in files)), 1):
            hits += hit
            saved += savings
            lossless_hits += lossless_hit
            if index % 100 == 0 or index == len(files):
                print(f"Staging progress: {index}/{len(files)}; cache hits: {hits}", flush=True)
    print(f"Lossless PNG savings: {saved:,} bytes; {lossless_hits} lossless cache hits; no changes to decoded rows or metadata.", flush=True)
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
    total = checked_staging_size(output, budget)
    # Optional reader navigation. Existing feeds, articles and publishing remain the fallback.
    try:
        from publish_analysis_archive import publish_archive
        archive = publish_archive(output, public_rows, budget - total)
        if archive:
            print(f"Analysis archive: {archive[0]} links, {archive[1]} pages.", flush=True)
    except Exception as exc:
        print(f"Optional analysis archive skipped: {type(exc).__name__}", flush=True)
    # Include even the optional archive in the actual size check. Never skip
    # files, relax compression, or spend the reserve to make a build pass.
    total = checked_staging_size(output, budget)
    print(f"Staged {len(files)} paths, including {count} generated PNGs ({hits} cache hits); {total:,} bytes.")

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--source", type=Path, default=Path.cwd())
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    cli.add_argument("--cache", type=Path)
    args = cli.parse_args()
    stage(args.source.resolve(), args.output.resolve(), args.budget, args.cache.resolve() if args.cache else None)
