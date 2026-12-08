"""TRAG 24: inventory and copy generated analysis media to Cloudflare R2.

Default: read-only local inventory. Upload requires --upload and R2 credentials
in the environment. Never removes files, changes URLs, or deploys the website.
Run on a complete checkout: python scripts/migrate_media_r2.py
For upload: pip install boto3; configure R2_ACCOUNT_ID, R2_BUCKET,
R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_PUBLIC_BASE_URL.
Then: python scripts/migrate_media_r2.py --upload
"""
import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
MEDIA = re.compile(r"slike/ai-[0-9a-f]{16}(?:-story)?\.png\Z")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory():
    tracked = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z"]).decode("utf-8").split("\0")
    files = []
    for key in sorted(set(tracked)):
        if MEDIA.fullmatch(key):
            path = ROOT / key
            if path.is_symlink() or not path.is_file():
                raise RuntimeError(f"Missing or unsafe media: {key}")
            files.append((key, path, path.stat().st_size))
    return files


def public_verify(base, key, expected_size, sha):
    url = base.rstrip("/") + "/" + quote(key, safe="/") + "?verify=" + sha
    request = Request(url, headers={"Cache-Control": "no-cache", "Accept": "image/png"})
    with urlopen(request, timeout=60) as response:
        if response.status != 200 or response.headers.get_content_type() != "image/png":
            raise RuntimeError(f"Public media is not a PNG: {key}")
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.netloc != urlsplit(base).netloc:
            raise RuntimeError(f"Unexpected public redirect: {key}")
        h = hashlib.sha256()
        size = 0
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            if size > expected_size:
                raise RuntimeError(f"Public size mismatch: {key}")
            h.update(chunk)
        if size != expected_size or h.hexdigest() != sha:
            raise RuntimeError(f"Public checksum mismatch: {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upload", action="store_true", help="Copy media and verify every public object")
    args = parser.parse_args()
    files = inventory()
    print(f"Generated PNGs: {len(files)}; bytes: {sum(size for _, _, size in files):,}", flush=True)
    if not args.upload:
        print("Inventory only. No changes made.")
        return
    if not files:
        raise RuntimeError("No generated media found")
    import boto3
    from botocore.exceptions import ClientError
    names = ["R2_ACCOUNT_ID", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_BASE_URL"]
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))
    account = os.environ["R2_ACCOUNT_ID"]
    bucket = os.environ["R2_BUCKET"]
    base = os.environ["R2_PUBLIC_BASE_URL"]
    parsed = urlsplit(base)
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        raise RuntimeError("Invalid account ID")
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise RuntimeError("R2_PUBLIC_BASE_URL must be an HTTPS domain without a path")
    client = boto3.client("s3", endpoint_url=f"https://{account}.r2.cloudflarestorage.com", region_name="auto",
                          aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                          aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
    copied = 0
    for key, path, size in files:
        sha = digest(path)
        try:
            head = client.head_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            if str(exc.response.get("Error", {}).get("Code")) not in ("404", "NoSuchKey", "NotFound"):
                raise
            head = None
        if head is not None:
            if head.get("ContentLength") != size or head.get("Metadata", {}).get("sha256") != sha:
                raise RuntimeError(f"Existing object differs; refusing overwrite: {key}")
        else:
            with path.open("rb") as stream:
                client.put_object(Bucket=bucket, Key=key, Body=stream, ContentLength=size,
                                  ContentType="image/png", CacheControl="public, max-age=3600",
                                  Metadata={"sha256": sha}, IfNoneMatch="*")
            copied += 1
        public_verify(base, key, size, sha)
        print(f"Verified {key}", flush=True)
    print(f"Verified {len(files)} public objects; uploaded {copied}. Original files unchanged.")


if __name__ == "__main__":
    main()
